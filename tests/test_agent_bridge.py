from __future__ import annotations

import json
from pathlib import Path

import pytest

from softframe.agent_bridge import SoftframeBridge, TOOLS


def test_tool_catalog_is_explicit_and_does_not_offer_arbitrary_execution(tmp_path):
    bridge = SoftframeBridge(tmp_path)
    result = bridge.invoke("softframe.project.inspect")
    assert result["name"] == "Softframe"
    assert "bounded_document_editing" in result["capabilities"]
    assert all("shell" not in tool["name"] and "python" not in tool["name"] for tool in TOOLS)


def test_agent_can_create_edit_inspect_and_render_a_real_document(tmp_path):
    bridge = SoftframeBridge(tmp_path)
    created = bridge.invoke("softframe.document.create", {
        "path": "shots/character.sfd", "name": "Character study", "width": 320, "height": 240,
    })
    assert created["path"] == "shots/character.sfd"
    info = bridge.invoke("softframe.document.inspect", {"path": "shots/character.sfd"})
    layer_id = info["layers"][0]["id"]
    bridge.invoke("softframe.document.add_ellipse", {
        "path": "shots/character.sfd", "layer_id": layer_id,
        "x": 80, "y": 30, "width": 100, "height": 120, "fill": "#E6A080",
    })
    edited = bridge.invoke("softframe.document.inspect", {"path": "shots/character.sfd"})
    assert edited["layers"][0]["elements"] == 1
    output = bridge.invoke("softframe.document.render_png", {
        "path": "shots/character.sfd", "output": "renders/character.png", "scale": 2,
    })
    assert output["width"] == 320 and output["height"] == 240
    assert (tmp_path / "renders/character.png").is_file()


def test_bridge_rejects_workspace_escape_and_overwrite(tmp_path):
    bridge = SoftframeBridge(tmp_path)
    with pytest.raises(PermissionError):
        bridge.invoke("softframe.document.create", {
            "path": "../outside.sfd", "width": 10, "height": 10,
        })
    bridge.invoke("softframe.document.create", {"path": "a.sfd", "width": 10, "height": 10})
    with pytest.raises(FileExistsError):
        bridge.invoke("softframe.document.create", {"path": "a.sfd", "width": 10, "height": 10})


def test_bridge_rejects_bad_colors_and_dimensions(tmp_path):
    bridge = SoftframeBridge(tmp_path)
    doc = bridge.invoke("softframe.document.create", {"path": "a.sfd", "width": 20, "height": 20})
    layer_id = doc["document"]["layers"][0]["id"]
    with pytest.raises(ValueError):
        bridge.invoke("softframe.document.add_ellipse", {
            "path": "a.sfd", "layer_id": layer_id, "x": 1, "y": 1,
            "width": -2, "height": 4, "fill": "red",
        })
    with pytest.raises(ValueError):
        bridge.invoke("softframe.document.create", {
            "path": "huge.sfd", "width": 4096, "height": 4096,
        })


def test_unknown_tool_is_not_executable(tmp_path):
    bridge = SoftframeBridge(tmp_path)
    with pytest.raises(KeyError):
        bridge.invoke("python.exec", {"code": "print('unsafe')"})


def test_bridge_rejects_extra_and_wrongly_typed_arguments(tmp_path):
    bridge = SoftframeBridge(tmp_path)
    with pytest.raises(ValueError, match="unsupported arguments"):
        bridge.invoke("softframe.project.inspect", {"shell": "whoami"})
    with pytest.raises(ValueError, match="integer"):
        bridge.invoke("softframe.document.create", {"path": "bad.sfd", "width": 20.5, "height": 20})
