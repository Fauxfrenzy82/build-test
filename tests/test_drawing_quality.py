import pytest
from PIL import Image
from softframe.drawing import DrawingDocument, render_document, smooth_stroke_points, image_quality_metrics


def test_supersampled_render_keeps_document_size_and_adds_partial_edge_alpha():
    doc = DrawingDocument(48, 32)
    doc.layers[0].elements.append({
        "type": "path", "commands": [
            {"op": "move", "points": [[5.2, 5.3]]},
            {"op": "line", "points": [[38.7, 25.4]]},
        ], "stroke": [20, 30, 40, 255], "stroke_width": 2.0, "fill": None,
    })
    image = render_document(doc, scale=4)
    assert image.size == (48, 32) and image.mode == "RGBA"
    assert any(0 < a < 255 for a in image.getchannel("A").getdata())


def test_supersampled_render_supports_output_size_and_background():
    image = render_document(DrawingDocument(20, 10), scale=2,
                            output_size=(40, 20), background=(1, 2, 3, 255))
    assert image.size == (40, 20)
    assert image.getpixel((0, 0)) == (1, 2, 3, 255)


def test_smooth_stroke_preserves_endpoints_and_interpolates_pressure():
    source = [(0, 0, 0.2), (10, 10, 0.6), (20, 0, 1.0)]
    result = smooth_stroke_points(source, samples_per_segment=4)
    assert len(result) == 9
    assert result[0] == source[0] and result[-1] == source[-1]
    assert result[4][2] == pytest.approx(0.6)
    assert result[2][1] != pytest.approx(5.0)


def test_smooth_stroke_validates_inputs_and_handles_empty_data():
    assert smooth_stroke_points([]) == []
    with pytest.raises(ValueError): smooth_stroke_points([(0, 0)], samples_per_segment=0)
    with pytest.raises(ValueError): smooth_stroke_points([(0, 0)], tension=1.5)
    with pytest.raises(ValueError): smooth_stroke_points([(float("nan"), 1)])


def test_image_quality_metrics_reports_transparency_and_bounds():
    image = Image.new("RGBA", (10, 8), (0, 0, 0, 0))
    image.putpixel((2, 3), (255, 0, 0, 255))
    image.putpixel((3, 3), (255, 0, 0, 100))
    metrics = image_quality_metrics(image)
    assert metrics["alpha_bounds"] == [2, 3, 4, 4]
    assert metrics["opaque_pixels"] == 1
    assert metrics["partial_alpha_pixels"] == 1
