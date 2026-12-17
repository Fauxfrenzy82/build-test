import json

from PIL import Image

from softframe.drawing import DrawingDocument
from softframe.animation import (
    CelExposure, ExposureTrack, ExposureSheet, render_exposure_sequence,
)


def _solid_doc(size, color, bounds=(0, 0, 8, 8)):
    doc = DrawingDocument(*size)
    doc.layers[0].elements.append({
        "type": "rectangle", "bounds": list(bounds), "fill": list(color),
    })
    return doc


def test_exposure_renderer_builds_finished_frames_and_holds_cels(tmp_path):
    red = _solid_doc((16, 16), (255, 0, 0, 255))
    blue = _solid_doc((16, 16), (0, 0, 255, 255), (4, 4, 8, 8))
    sheet = ExposureSheet(12, 4, [
        ExposureTrack("character", [
            CelExposure(0, 2, "red"),
            CelExposure(2, 2, "blue"),
        ])
    ])

    result = render_exposure_sequence(sheet, {"red": red, "blue": blue}, tmp_path / "shot")

    assert result["frames"] == 4
    assert result["video"] is None
    first = Image.open(tmp_path / "shot/frames/frame_000000.png").convert("RGBA")
    held = Image.open(tmp_path / "shot/frames/frame_000001.png").convert("RGBA")
    changed = Image.open(tmp_path / "shot/frames/frame_000002.png").convert("RGBA")
    assert first.getpixel((2, 2)) == (255, 0, 0, 255)
    assert list(first.getdata()) == list(held.getdata())
    assert changed.getpixel((2, 2))[3] == 0
    assert changed.getpixel((6, 6)) == (0, 0, 255, 255)
    manifest = json.loads((tmp_path / "shot/manifest.json").read_text())
    assert manifest["kind"] == "hand-drawn-anime-frame-sequence"
    assert manifest["inbetween_generation"] == "none"
    assert manifest["video_exported"] is False


def test_exposure_tracks_composite_back_to_front_and_gaps_are_transparent(tmp_path):
    back = _solid_doc((16, 16), (255, 0, 0, 255))
    front = _solid_doc((16, 16), (0, 0, 255, 128))
    sheet = ExposureSheet(24, 3, [
        ExposureTrack("background", [CelExposure(0, 3, "back")]),
        ExposureTrack("foreground", [CelExposure(1, 1, "front")]),
    ])
    render_exposure_sequence(sheet, {"back": back, "front": front}, tmp_path / "shot")
    before = Image.open(tmp_path / "shot/frames/frame_000000.png").convert("RGBA")
    overlap = Image.open(tmp_path / "shot/frames/frame_000001.png").convert("RGBA")
    after = Image.open(tmp_path / "shot/frames/frame_000002.png").convert("RGBA")
    assert before.getpixel((6, 6)) == (255, 0, 0, 255)
    assert overlap.getpixel((6, 6)) == (127, 0, 128, 255)
    assert after.getpixel((6, 6)) == (255, 0, 0, 255)


def test_exposure_renderer_rejects_missing_or_mismatched_cels(tmp_path):
    sheet = ExposureSheet(24, 2, [
        ExposureTrack("art", [CelExposure(0, 2, "missing")])
    ])
    import pytest
    with pytest.raises(ValueError, match="missing drawings"):
        render_exposure_sequence(sheet, {}, tmp_path / "missing")

    sheet = ExposureSheet(24, 2, [
        ExposureTrack("art", [CelExposure(0, 1, "a"), CelExposure(1, 1, "b")])
    ])
    with pytest.raises(ValueError, match="same canvas dimensions"):
        render_exposure_sequence(
            sheet,
            {"a": _solid_doc((16, 16), (1, 2, 3, 255)),
             "b": _solid_doc((8, 8), (1, 2, 3, 255))},
            tmp_path / "mismatch",
        )


def test_exposure_renderer_removes_stale_frames(tmp_path):
    output = tmp_path / "shot"
    (output / "frames").mkdir(parents=True)
    (output / "frames/frame_000099.png").write_bytes(b"stale")
    sheet = ExposureSheet(24, 1, [
        ExposureTrack("art", [CelExposure(0, 1, "a")])
    ])
    render_exposure_sequence(sheet, {"a": _solid_doc((8, 8), (1, 2, 3, 255))}, output)
    assert not (output / "frames/frame_000099.png").exists()
    assert (output / "frames/frame_000000.png").exists()
