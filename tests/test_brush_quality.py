from softframe.drawing import DrawingDocument, DrawingCanvas, Brush

def render_sample(hardness):
    doc=DrawingDocument(48,24)
    doc.layers[0].elements.append({"type":"stroke","brush":{"size":16,"hardness":hardness,"color":[0,0,0,255]},"points":[[4,12],[44,12]]})
    return DrawingCanvas(doc,scale=2).render()

def test_brush_hardness_changes_edge_profile():
    hard=render_sample(1.0); soft=render_sample(0.0)
    assert hard.getpixel((48,12))[3] > soft.getpixel((48,12))[3]
    assert hard.getpixel((48,12))[3]==255

def test_layer_opacity_applied_once_to_brush_stroke():
    doc=DrawingDocument(40,20)
    doc.layers[0].opacity=.5
    doc.layers[0].elements.append({"type":"stroke","brush":{"size":8,"color":[20,30,40,255]},"points":[[2,10],[38,10]]})
    pixel=DrawingCanvas(doc).render().getpixel((20,10))
    assert 120 <= pixel[3] <= 135
