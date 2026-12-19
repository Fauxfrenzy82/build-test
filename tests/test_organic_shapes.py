from softframe.drawing import DrawingDocument, DrawingCanvas, hair_lock_path, cloth_fold_path
from softframe.geometry import Vec2


def test_hair_lock_and_cloth_fold_produce_closed_tapered_paths():
    points=[Vec2(5,5),Vec2(15,12),Vec2(22,25),Vec2(30,35)]
    hair=hair_lock_path(points,12,0.8,(40,30,55,255),(180,140,190,255))
    fold=cloth_fold_path(points,5,(20,30,50,90))
    assert hair.commands[-1].op=="close"
    assert fold.commands[-1].op=="close"
    assert len(hair.points()) > len(points)


def test_organic_ribbon_renders_inside_supersampled_drawing_pipeline():
    doc=DrawingDocument(48,48)
    path=hair_lock_path([Vec2(5,5),Vec2(20,15),Vec2(30,40)],10,0.5,(40,20,60,255))
    doc.layers[0].elements.append(path.to_dict())
    image=DrawingCanvas(doc,scale=3).render()
    assert image.getbbox() is not None
