"""Optional Model Context Protocol server for direct AI operation of Softframe.

Install with: pip install -e '.[agent]'
Run locally: python -m softframe.mcp_server
For remote access, deploy behind HTTPS and a gateway that enforces authentication.
"""
from __future__ import annotations

import os
from pathlib import Path

from .agent_bridge import SoftframeBridge


def main() -> None:
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise SystemExit("Install the optional MCP dependency: pip install -e '.[agent]'") from exc

    workspace = Path(os.environ.get("SOFTFRAME_WORKSPACE", "softframe-workspace"))
    bridge = SoftframeBridge(workspace)
    server = FastMCP("Softframe")

    @server.tool()
    def inspect_softframe() -> dict:
        """Inspect the connected Softframe engine and its available capabilities."""
        return bridge.invoke("softframe.project.inspect", {})

    @server.tool()
    def create_drawing_document(path: str, width: int, height: int, name: str = "Untitled") -> dict:
        """Create a new editable .sfd drawing document inside the Softframe workspace."""
        return bridge.invoke("softframe.document.create",
                             {"path": path, "width": width, "height": height, "name": name})

    @server.tool()
    def inspect_drawing_document(path: str) -> dict:
        """Inspect dimensions, layers and element counts in an editable drawing."""
        return bridge.invoke("softframe.document.inspect", {"path": path})

    @server.tool()
    def add_drawing_layer(path: str, name: str) -> dict:
        """Add an editable layer to an existing drawing document."""
        return bridge.invoke("softframe.document.add_layer", {"path": path, "name": name})

    @server.tool()
    def add_ellipse(path: str, layer_id: str, x: float, y: float, width: float,
                    height: float, fill: str, stroke: str = "#202030",
                    stroke_width: float = 2) -> dict:
        """Add an editable ellipse to a document layer using hex colors."""
        return bridge.invoke("softframe.document.add_ellipse", {
            "path": path, "layer_id": layer_id, "x": x, "y": y, "width": width,
            "height": height, "fill": fill, "stroke": stroke, "stroke_width": stroke_width})

    @server.tool()
    def render_drawing_png(path: str, output: str, scale: int = 2) -> dict:
        """Render an editable Softframe drawing document to a supersampled PNG."""
        return bridge.invoke("softframe.document.render_png",
                             {"path": path, "output": output, "scale": scale})

    @server.tool()
    def render_performance_demo(output: str, seconds: float = 6,
                                fps: int = 24, quality: int = 2) -> dict:
        """Render the articulated character performance demo through Softframe and FFmpeg."""
        return bridge.invoke("softframe.animation.render_performance_demo",
                             {"output": output, "seconds": seconds, "fps": fps, "quality": quality})

    server.run(transport=os.environ.get("SOFTFRAME_MCP_TRANSPORT", "stdio"))


if __name__ == "__main__":
    main()
