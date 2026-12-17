from softframe.drawing import DrawingDocument, Path, DrawingCanvas, Brush, Affine2D, transform_path, to_svg

def test_eraser_removes_pixels_from_its_layer():
    doc=DrawingDocument(40,20)
    layer=doc.layers[0]
    layer.elements.append({"type":"rectangle","bounds":[0,0,40,20],"fill":[255,0,0,255]})
    layer.elements.append({"type":"erase","brush":{"size":8,"color":[0,0,0,255]},"points":[[20,0],[20,20]]})
    image=DrawingCanvas(doc).render()
    assert image.getpixel((5,10))[3]==255
    assert image.getpixel((20,10))[3]==0

def test_affine_transform_and_svg_export():
    path=Path(fill=(20,30,40,255),stroke=None).move_to(1,2).line_to(3,4).close()
    moved=transform_path(path,Affine2D.translation(10,5))
    pts=moved.points()
    assert pts[0].x==11 and pts[0].y==7
    doc=DrawingDocument(32,24); doc.layers[0].elements.append(moved.to_dict())
    svg=to_svg(doc)
    assert '<svg' in svg and 'M 11 7' in svg
