from softframe.drawing import DrawingDocument, Path, cleanup_path, cleanup_document
from softframe.geometry import Vec2

def test_cleanup_simplifies_nearly_straight_line():
    path=Path().move_to(0,0).line_to(5,.1).line_to(10,0)
    clean=cleanup_path(path,tolerance=.5)
    assert len(clean.points())==2

def test_cleanup_preserves_closed_path_and_style():
    path=Path(fill=(1,2,3,255),stroke=(0,0,0,255)).move_to(0,0).line_to(10,0).line_to(10,10).line_to(0,10).close()
    clean=cleanup_path(path,tolerance=.1)
    assert any(c.op=="close" for c in clean.commands)
    assert clean.fill==(1,2,3,255)

def test_cleanup_document_removes_micro_strokes_and_reports():
    doc=DrawingDocument(20,20)
    doc.layers[0].elements.extend([
      {"type":"stroke","points":[[1,1],[1.1,1.1]],"brush":{"size":2}},
      {"type":"stroke","points":[[1,1],[10,1]],"brush":{"size":2}}
    ])
    report=cleanup_document(doc,tolerance=.25,min_stroke_length=.75)
    assert report["micro_strokes_removed"]==1
    assert len(doc.layers[0].elements)==1
