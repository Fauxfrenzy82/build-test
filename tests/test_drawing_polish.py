from PIL import Image
from softframe.drawing import DrawingDocument, DrawingCanvas, Brush, RasterTileLayer
from softframe.animation import CelExposure, ExposureTrack, ExposureSheet, render_exposure_sequence


def test_vector_stroke_smoothing_is_opt_in_and_deterministic():
    doc = DrawingDocument(64, 48)
    points = [[5, 40, 0.3], [24, 4, 0.8], [58, 40, 0.4]]
    doc.layers[0].elements.append({
        "type": "stroke", "brush": {"size": 5, "color": [20, 30, 40, 255]},
        "points": points, "smoothing": 0.85,
    })
    a = DrawingCanvas(doc, scale=2).render()
    b = DrawingCanvas(doc, scale=2).render()
    assert a.tobytes() == b.tobytes()
    assert a.getbbox() is not None


def test_tiled_brush_supports_calligraphy_and_airbrush_tips():
    layer = RasterTileLayer(128, 64, tile_size=32)
    layer.stroke([(8, 20, 1), (110, 20, 1)],
                 Brush(size=18, tip="calligraphy", angle_degrees=35, aspect_ratio=0.2))
    assert layer.allocated_tile_count > 0
    calligraphy = layer.render()
    air = RasterTileLayer(128, 64, tile_size=32)
    air.stroke([(8, 42, 1), (110, 42, 1)], Brush(size=18, tip="airbrush", hardness=0.2))
    air_image = air.render()
    assert calligraphy.getbbox() is not None and air_image.getbbox() is not None
    assert calligraphy.tobytes() != air_image.tobytes()


def test_exposure_renderer_quality_scale_preserves_output_dimensions(tmp_path):
    doc = DrawingDocument(32, 24)
    doc.layers[0].elements.append({
        "type": "path", "commands": [
            {"op": "move", "points": [[3.2, 3.4]]},
            {"op": "cubic", "points": [[10.1, 1.0], [21.4, 20.8], [29.2, 5.1]]},
        ], "stroke": [30, 40, 60, 255], "stroke_width": 1.1, "fill": None,
    })
    sheet = ExposureSheet(12, 2, [ExposureTrack("ink", [
        CelExposure(0, 2, "drawing")
    ])])
    result = render_exposure_sequence(sheet, {"drawing": doc}, tmp_path / "hq", quality_scale=3)
    frame = Image.open(tmp_path / "hq" / "frames" / "frame_000000.png")
    assert frame.size == (32, 24)
    assert result["width"] == 32 and result["height"] == 24
    assert Image.open(tmp_path / "hq" / "frames" / "frame_000001.png").tobytes() == frame.tobytes()
