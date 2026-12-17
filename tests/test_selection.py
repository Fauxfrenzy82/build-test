from softframe.drawing import SelectionMask
from PIL import Image

def test_selection_add_subtract_intersect_and_xor():
    a=SelectionMask.rectangle(32,32,(2,2,12,12))
    b=SelectionMask.rectangle(32,32,(8,8,12,12))
    assert a.combine(b,"add").contains(18,18)
    assert not a.combine(b,"intersect").contains(4,4)
    assert a.combine(b,"intersect").contains(9,9)
    assert not a.combine(b,"subtract").contains(9,9)
    assert a.combine(b,"xor").contains(4,4)

def test_selection_feather_and_alpha_application():
    selection=SelectionMask.ellipse(40,40,(5,5,30,30)).feather(2)
    image=Image.new("RGBA",(40,40),(255,0,0,255))
    result=selection.apply_alpha(image)
    assert result.getpixel((20,20))[3]==255
    assert result.getpixel((0,0))[3]<255
    assert result.getpixel((0,0))[3]>=0

def test_selection_rejects_dimension_mismatch_and_invalid_polygon():
    import pytest
    with pytest.raises(ValueError): SelectionMask.polygon(10,10,[(1,1),(2,2)])
    with pytest.raises(ValueError): SelectionMask.empty(10,10).combine(SelectionMask.empty(11,10),"add")

def test_stroke_builder_stabilization_reduces_pointer_noise():
    from softframe.drawing import Brush, StrokeBuilder
    raw=StrokeBuilder(Brush(size=3),stabilization=0)
    stable=StrokeBuilder(Brush(size=3),stabilization=.8)
    for point in [(0,0),(10,8),(20,-8),(30,8),(40,0)]:
        raw.add(*point); stable.add(*point)
    assert max(abs(p.y) for p in stable.points)<max(abs(p.y) for p in raw.points)
