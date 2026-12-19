"""Safe, explicit tool surface for an AI agent operating Softframe.

The bridge deliberately exposes bounded production operations rather than arbitrary
Python or shell execution. Projects and rendered artifacts stay inside a workspace.
"""
from __future__ import annotations

import hmac
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .drawing.document import DrawingDocument, DrawingLayer
from .drawing.quality import render_document


TOOLS: list[dict[str, Any]] = [
    {"name": "softframe.project.inspect", "description": "Inspect Softframe engine version and available production capabilities.", "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
    {"name": "softframe.document.create", "description": "Create an editable Softframe drawing document in the workspace.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "name": {"type": "string"}, "width": {"type": "integer", "minimum": 1, "maximum": 4096}, "height": {"type": "integer", "minimum": 1, "maximum": 4096}}, "required": ["path", "width", "height"], "additionalProperties": False}},
    {"name": "softframe.document.inspect", "description": "Inspect a drawing document, its layers and element counts.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False}},
    {"name": "softframe.document.add_layer", "description": "Add a named editable layer to a drawing document.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "name": {"type": "string"}}, "required": ["path", "name"], "additionalProperties": False}},
    {"name": "softframe.document.add_ellipse", "description": "Add an editable ellipse to a drawing layer. Colors are #RRGGBB or #RRGGBBAA.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "layer_id": {"type": "string"}, "x": {"type": "number"}, "y": {"type": "number"}, "width": {"type": "number", "exclusiveMinimum": 0}, "height": {"type": "number", "exclusiveMinimum": 0}, "fill": {"type": "string"}, "stroke": {"type": "string"}, "stroke_width": {"type": "number", "minimum": 0}}, "required": ["path", "layer_id", "x", "y", "width", "height", "fill"], "additionalProperties": False}},
    {"name": "softframe.document.render_png", "description": "Render an editable drawing document to a PNG preview.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "output": {"type": "string"}, "scale": {"type": "integer", "minimum": 1, "maximum": 4}}, "required": ["path", "output"], "additionalProperties": False}},
    {"name": "softframe.animation.render_performance_demo", "description": "Render the built-in articulated performance demonstration through Softframe and FFmpeg.", "inputSchema": {"type": "object", "properties": {"output": {"type": "string"}, "seconds": {"type": "number", "minimum": 1, "maximum": 15}, "fps": {"type": "integer", "minimum": 12, "maximum": 30}, "quality": {"type": "integer", "minimum": 1, "maximum": 3}}, "required": ["output"], "additionalProperties": False}},
]


class SoftframeBridge:
    """Dispatch validated agent tool calls against one confined workspace."""

    def __init__(self, workspace: str | Path, token: str | None = None):
        self.workspace = Path(workspace).expanduser().resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.token = token

    def _path(self, value: str) -> Path:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("path must be a non-empty workspace-relative string")
        candidate = (self.workspace / value).resolve()
        if candidate != self.workspace and self.workspace not in candidate.parents:
            raise PermissionError("path escapes the Softframe workspace")
        return candidate

    @staticmethod
    def _color(value: str) -> list[int]:
        if not isinstance(value, str) or not value.startswith("#") or len(value) not in (7, 9):
            raise ValueError("color must be #RRGGBB or #RRGGBBAA")
        try:
            parts = [int(value[i:i + 2], 16) for i in range(1, len(value), 2)]
        except ValueError as exc:
            raise ValueError("invalid hexadecimal color") from exc
        return parts if len(parts) == 4 else parts + [255]

    def inspect(self) -> dict[str, Any]:
        from . import __version__
        return {
            "name": "Softframe",
            "version": __version__,
            "workspace": str(self.workspace),
            "capabilities": [
                "editable_layered_drawing_documents", "bounded_document_editing",
                "supersampled_png_rendering", "articulated_character_rendering",
                "deterministic_animation", "shot_and_project_rendering",
                "verified_ffmpeg_video_export",
            ],
            "agent_tools": [tool["name"] for tool in TOOLS],
            "execution_policy": "allowlisted tools only; no arbitrary shell or Python execution",
        }

    def invoke(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        args = arguments or {}
        if not isinstance(args, dict):
            raise ValueError("tool arguments must be an object")
        schema = next((tool["inputSchema"] for tool in TOOLS if tool["name"] == name), None)
        if schema is None:
            raise KeyError(f"unknown Softframe tool: {name}")
        unknown = set(args) - set(schema.get("properties", {}))
        missing = set(schema.get("required", [])) - set(args)
        if unknown:
            raise ValueError("unsupported arguments: " + ", ".join(sorted(unknown)))
        if missing:
            raise ValueError("missing arguments: " + ", ".join(sorted(missing)))
        for key, value in args.items():
            rule = schema["properties"][key]
            expected = rule.get("type")
            if expected == "integer" and (isinstance(value, bool) or not isinstance(value, int)):
                raise ValueError(key + " must be an integer")
            if expected == "number" and (isinstance(value, bool) or not isinstance(value, (int, float))):
                raise ValueError(key + " must be a number")
            if expected == "string" and not isinstance(value, str):
                raise ValueError(key + " must be a string")
            if expected in ("integer", "number"):
                if "minimum" in rule and value < rule["minimum"] or "maximum" in rule and value > rule["maximum"] or "exclusiveMinimum" in rule and value <= rule["exclusiveMinimum"]:
                    raise ValueError(key + " is outside the supported range")
        if name == "softframe.project.inspect":
            if args:
                raise ValueError("this tool accepts no arguments")
            return self.inspect()

        if name == "softframe.document.create":
            target = self._path(args["path"])
            if target.suffix.lower() != ".sfd":
                raise ValueError("drawing documents must use the .sfd extension")
            if target.exists():
                raise FileExistsError("refusing to overwrite an existing document")
            width, height = int(args["width"]), int(args["height"])
            if not (1 <= width <= 4096 and 1 <= height <= 4096) or width * height > 16_000_000:
                raise ValueError("canvas dimensions exceed the safe limit")
            doc = DrawingDocument(width, height, str(args.get("name") or "Untitled"))
            doc.save(target)
            return {"path": str(target.relative_to(self.workspace)), "document": doc.to_dict()}

        if name == "softframe.document.inspect":
            target = self._path(args["path"])
            doc = DrawingDocument.load(target)
            return {"path": str(target.relative_to(self.workspace)), "name": doc.name,
                    "width": doc.width, "height": doc.height,
                    "layers": [{"id": layer.id, "name": layer.name, "visible": layer.visible,
                                "locked": layer.locked, "elements": len(layer.elements)}
                               for layer in doc.layers]}

        if name == "softframe.document.add_layer":
            target = self._path(args["path"])
            doc = DrawingDocument.load(target)
            layer = doc.add_layer(str(args["name"]))
            doc.save(target)
            return {"layer_id": layer.id, "name": layer.name, "layer_count": len(doc.layers)}

        if name == "softframe.document.add_ellipse":
            target = self._path(args["path"])
            doc = DrawingDocument.load(target)
            layer = doc.get_layer(args["layer_id"])
            element = {"type": "ellipse",
                       "bounds": [float(args["x"]), float(args["y"]),
                                  float(args["width"]), float(args["height"])],
                       "fill": self._color(args["fill"]),
                       "stroke": self._color(args["stroke"]) if args.get("stroke") else None,
                       "stroke_width": float(args.get("stroke_width", 0))}
            if element["bounds"][2] <= 0 or element["bounds"][3] <= 0:
                raise ValueError("ellipse dimensions must be positive")
            layer.add_element(element)
            doc.save(target)
            return {"layer_id": layer.id, "element_index": len(layer.elements) - 1}

        if name == "softframe.document.render_png":
            source, output = self._path(args["path"]), self._path(args["output"])
            doc = DrawingDocument.load(source)
            scale = int(args.get("scale", 2))
            if not 1 <= scale <= 4:
                raise ValueError("scale must be between 1 and 4")
            output.parent.mkdir(parents=True, exist_ok=True)
            image = render_document(doc, scale=scale)
            image.save(output, format="PNG")
            return {"output": str(output.relative_to(self.workspace)),
                    "width": image.width, "height": image.height, "bytes": output.stat().st_size}

        if name == "softframe.animation.render_performance_demo":
            output = self._path(args["output"])
            seconds, fps, quality = float(args.get("seconds", 6)), int(args.get("fps", 24)), int(args.get("quality", 2))
            if not (1 <= seconds <= 15 and 12 <= fps <= 30 and 1 <= quality <= 3):
                raise ValueError("demo render parameters exceed the safe limits")
            from importlib.util import spec_from_file_location, module_from_spec
            script = Path(__file__).resolve().parents[1] / "examples" / "create_performance_demo.py"
            spec = spec_from_file_location("_softframe_performance_demo", script)
            if spec is None or spec.loader is None:
                raise RuntimeError("performance demo module could not be loaded")
            module = module_from_spec(spec)
            spec.loader.exec_module(module)
            manifest = module.render(output, seconds, fps, quality)
            video = output / "softframe_performance.mp4"
            if not video.is_file() or video.stat().st_size == 0:
                raise RuntimeError("Softframe did not produce a non-empty MP4")
            return {"manifest": manifest, "video": str(video.relative_to(self.workspace)),
                    "bytes": video.stat().st_size}

        raise KeyError(f"unknown Softframe tool: {name}")


class _Handler(BaseHTTPRequestHandler):
    bridge: SoftframeBridge

    def _authorized(self) -> bool:
        expected = self.bridge.token
        if expected is None:
            return True
        supplied = self.headers.get("Authorization", "")
        return hmac.compare_digest(supplied, "Bearer " + expected)

    def _send(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
        elif self.path == "/health":
            self._send(200, {"status": "ok", "service": "softframe-agent-bridge"})
        elif self.path == "/v1/tools":
            self._send(200, {"tools": TOOLS})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self) -> None:
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        if self.path != "/v1/invoke":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 1_000_000:
                raise ValueError("request body must be between 1 byte and 1 MB")
            request = json.loads(self.rfile.read(length))
            result = self.bridge.invoke(request["name"], request.get("arguments", {}))
            self._send(200, {"result": result})
        except KeyError as exc:
            self._send(400, {"error": f"missing field: {exc}"})
        except (ValueError, PermissionError, FileNotFoundError, FileExistsError) as exc:
            self._send(400, {"error": str(exc)})
        except Exception as exc:
            self._send(500, {"error": f"{type(exc).__name__}: {exc}"})

    def log_message(self, fmt: str, *args: Any) -> None:
        if os.environ.get("SOFTFRAME_BRIDGE_ACCESS_LOG") == "1":
            super().log_message(fmt, *args)


def serve(host: str = "127.0.0.1", port: int = 8765,
          workspace: str | Path = "softframe-workspace", token: str | None = None) -> None:
    if host not in ("127.0.0.1", "localhost", "::1") and not token:
        raise ValueError("a bearer token is mandatory when binding beyond localhost")
    bridge = SoftframeBridge(workspace, token)
    handler = type("SoftframeHandler", (_Handler,), {"bridge": bridge})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    try:
        server.serve_forever()
    finally:
        server.server_close()


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="Expose bounded Softframe tools to an AI client")
    parser.add_argument("--host", default=os.environ.get("SOFTFRAME_BRIDGE_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("SOFTFRAME_BRIDGE_PORT", "8765")))
    parser.add_argument("--workspace", default=os.environ.get("SOFTFRAME_WORKSPACE", "softframe-workspace"))
    parser.add_argument("--token", default=os.environ.get("SOFTFRAME_BRIDGE_TOKEN"))
    args = parser.parse_args()
    serve(args.host, args.port, args.workspace, args.token)
