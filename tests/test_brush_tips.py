import pytest
from softframe.drawing import Brush, DrawingDocument, DrawingCanvas


def test_calligraphy_and_airbrush_tips_render_distinct_soft_shapes():
    images=[]
    for tip in ("round","calligraphy","airbrush"):
        doc=DrawingDocument(64,64)
        doc.layers[0].elements.append({"type":"stroke","brush":{
            "size":32,"color":[20,30,40,255],"tip":tip,
            "angle_degrees":45,"aspect_ratio":0.2,"hardness":0.5},
            "points":[[32,32,1]]})
        images.append(DrawingCanvas(doc,scale=2).render())
    assert images[0].tobytes()!=images[1].tobytes()
    assert images[0].tobytes()!=images[2].tobytes()
    assert images[1].tobytes()!=images[2].tobytes()


def test_brush_rejects_invalid_tip_parameters():
    with pytest.raises(ValueError): Brush(tip="unknown")
    with pytest.raises(ValueError): Brush(aspect_ratio=0.01)
    with pytest.raises(ValueError): Brush(angle_degrees=float("nan"))
    with pytest.raises(ValueError): Brush(size=float("nan"))
    with pytest.raises(ValueError): Brush(spacing=float("nan"))
