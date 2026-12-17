from softframe.drawing import DrawingDocument, DrawingCanvas

def test_linear_gradient_runs_along_configured_axis():
    doc=DrawingDocument(32,16)
    doc.layers[0].elements.append({"type":"linear_gradient","bounds":[0,0,32,16],
        "start":[0,0],"end":[32,0],"color_start":[0,0,0,255],"color_end":[255,255,255,255]})
    image=DrawingCanvas(doc).render()
    assert image.getpixel((1,8))[0]<image.getpixel((30,8))[0]
    assert image.getpixel((16,2))[0]==image.getpixel((16,13))[0]

def test_radial_gradient_has_center_and_edge_colours():
    doc=DrawingDocument(40,40)
    doc.layers[0].elements.append({"type":"radial_gradient","bounds":[0,0,40,40],
        "color_inner":[255,255,255,255],"color_outer":[0,0,0,255]})
    image=DrawingCanvas(doc).render()
    assert image.getpixel((20,20))[0]>image.getpixel((0,0))[0]

def test_gradient_outside_canvas_is_clipped():
    doc=DrawingDocument(20,20)
    doc.layers[0].elements.append({"type":"linear_gradient","bounds":[-10,-10,30,30],
        "start":[-10,-10],"end":[20,20],"color_start":[0,0,0,255],"color_end":[255,0,0,255]})
    assert DrawingCanvas(doc).render().size==(20,20)
