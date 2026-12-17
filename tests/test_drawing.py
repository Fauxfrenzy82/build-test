import json
from PIL import ImageChops
from softframe.drawing import DrawingDocument, DrawingLayer, Path, Brush, DrawingCanvas
from softframe.drawing.history import DocumentHistory
from softframe.drawing.strokes import StrokeBuilder
from softframe.geometry import Vec2

def test_document_round_trip_and_layer_order(tmp_path):
    doc=DrawingDocument(120,80,"character")
    first=doc.layers[0]; second=doc.add_layer("Ink")
    doc.move_layer(first.id,1)
    path=Path(fill=(255,0,0,255),stroke=None).move_to(5,5).line_to(40,5).line_to(20,35).close()
    second.elements.append(path.to_dict())
    file=tmp_path/"test.sfd"; doc.save(file)
    loaded=DrawingDocument.load(file)
    assert loaded.name=="character" and loaded.layers[1].name=="Ink"
    assert loaded.layers[1].elements[0]["type"]=="path"

def test_vector_path_renders_and_supersamples():
    doc=DrawingDocument(32,32)
    doc.layers[0].elements.append(Path(fill=(255,0,0,255),stroke=None).move_to(2,2).line_to(20,2).line_to(10,20).close().to_dict())
    image=DrawingCanvas(doc,scale=2).render()
    assert image.size==(64,64)
    assert image.getbbox() is not None

def test_hidden_layer_is_not_rendered():
    doc=DrawingDocument(20,20)
    doc.layers[0].visible=False
    doc.layers[0].elements.append({"type":"rectangle","bounds":[1,1,10,10],"fill":[255,0,0,255]})
    assert DrawingCanvas(doc).render().getbbox() is None

def test_history_undo_redo():
    doc=DrawingDocument(20,20); history=DocumentHistory(doc)
    doc.add_layer("Line art"); history.checkpoint()
    assert history.can_undo
    history.undo(); assert len(doc.layers)==1
    history.redo(); assert len(doc.layers)==2

def test_pressure_stroke_and_mirror():
    builder=StrokeBuilder(Brush(size=4),mirror_x=50)
    builder.add(10,10,.3); builder.add(30,10,1.0)
    items=builder.elements()
    assert len(items)==2
    assert items[0]["points"][-1][2]==1.0
    assert items[1]["points"][-1][0]==70.0

def test_blend_and_opacity_validation():
    try: DrawingLayer("bad",opacity=1.5)
    except ValueError: pass
    else: raise AssertionError("invalid opacity accepted")
