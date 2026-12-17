import pytest
from softframe.drawing import (
    DrawingDocument, DrawingLayer, DrawingCanvas, Brush,
    RasterTileLayer, DrawingPackage
)

def test_brush_pressure_response_curves_and_minimum_size():
    brush=Brush(size=20,min_size_ratio=.2,pressure_curve="smooth")
    assert brush.size_at(0)==4
    assert brush.size_at(1)==20
    assert brush.size_at(.5)==pytest.approx(12)
    assert Brush(pressure_opacity=True).opacity_at(0)==0

def test_brush_respects_rgba_alpha_channel():
    doc=DrawingDocument(40,20)
    doc.layers[0].elements.append({"type":"stroke","brush":{"size":8,"color":[20,30,40,128]},"points":[[2,10],[38,10]]})
    alpha=DrawingCanvas(doc,scale=2).render().getpixel((40,20))[3]
    assert 120<=alpha<=136

def test_eraser_uses_pressure_and_soft_edge():
    doc=DrawingDocument(64,32)
    doc.layers[0].elements.append({"type":"rectangle","bounds":[0,0,64,32],"fill":[255,0,0,255]})
    doc.layers[0].elements.append({"type":"erase","brush":{"size":16,"hardness":0,"pressure_opacity":True},"points":[[32,2,0],[32,30,1]]})
    image=DrawingCanvas(doc,scale=2).render()
    assert image.getpixel((64,32))[3]<255
    assert image.getpixel((4,32))[3]==255

def test_locked_layer_rejects_mutations_but_remains_renderable():
    doc=DrawingDocument(20,20)
    layer=doc.layers[0]; layer.locked=True
    with pytest.raises(PermissionError): doc.add_element(layer.id,{"type":"rectangle","bounds":[0,0,4,4],"fill":[255,0,0,255]})
    with pytest.raises(PermissionError): doc.remove_element(layer.id,0)
    layer.locked=False
    doc.add_element(layer.id,{"type":"rectangle","bounds":[0,0,4,4],"fill":[255,0,0,255]})
    layer.locked=True
    assert DrawingCanvas(doc).render().getpixel((1,1))[3]==255

def test_clipped_layer_uses_alpha_of_immediately_underlying_base():
    doc=DrawingDocument(32,32)
    base=doc.layers[0]
    base.elements.append({"type":"rectangle","bounds":[8,8,8,8],"fill":[255,0,0,255]})
    clipped=doc.add_layer("Highlights",clip_to_below=True)
    clipped.elements.append({"type":"rectangle","bounds":[0,0,32,32],"fill":[0,0,255,255]})
    image=DrawingCanvas(doc).render()
    assert image.getpixel((10,10))==(0,0,255,255)
    assert image.getpixel((2,2))[3]==0

def test_sparse_raster_tiles_paint_across_tile_boundaries():
    doc=DrawingDocument(512,128)
    layer=doc.layers[0]
    raster=RasterTileLayer(512,128,drawing_layer_id=layer.id)
    raster.stroke([(250,64,1),(262,64,1)],Brush(size=10,color=(0,255,0,255)))
    assert raster.allocated_tile_count==2
    image=DrawingCanvas(doc,raster_layers=[raster]).render()
    assert image.getpixel((255,64))[3]>0
    assert image.getpixel((256,64))[3]>0

def test_raster_eraser_reclaims_empty_sparse_tiles():
    raster=RasterTileLayer(512,128)
    brush=Brush(size=18,color=(255,0,0,255),spacing=.1)
    raster.stroke([(250,64,1),(266,64,1)],brush)
    assert raster.allocated_tile_count==2
    raster.stroke([(250,64,1),(266,64,1)],brush,erase=True)
    assert raster.allocated_tile_count==0

def test_drawing_package_round_trip_preserves_document_and_tiles(tmp_path):
    doc=DrawingDocument(300,180,"scene")
    layer=doc.layers[0]
    layer.elements.append({"type":"rectangle","bounds":[1,1,10,10],"fill":[1,2,3,255]})
    raster=RasterTileLayer(300,180,name="Paint",drawing_layer_id=layer.id)
    raster.stroke([(270,80,1)],Brush(size=16,color=(20,40,60,255)))
    path=tmp_path/"scene.sfpkg"
    DrawingPackage.save(doc,[raster],path)
    loaded,rasters=DrawingPackage.load(path)
    assert loaded.name=="scene"
    assert rasters[0].allocated_tile_count==1
    assert DrawingCanvas(loaded,raster_layers=rasters).render().getpixel((270,80))[3]>0

def test_canvas_rejects_unbound_raster_layers():
    doc=DrawingDocument(32,32)
    raster=RasterTileLayer(32,32)
    with pytest.raises(ValueError): DrawingCanvas(doc,raster_layers=[raster])

def test_raster_strokes_do_not_accumulate_opacity_within_one_stroke():
    from softframe.drawing import RasterTileLayer, Brush
    raster=RasterTileLayer(80,40)
    raster.stroke([(5,20,1),(75,20,1)],Brush(size=12,color=(255,0,0,128)))
    pixel=raster.render().getpixel((40,20))
    assert 120<=pixel[3]<=136

def test_raster_paint_respects_selection_mask():
    from softframe.drawing import RasterTileLayer, Brush, SelectionMask
    raster=RasterTileLayer(64,32)
    selection=SelectionMask.rectangle(64,32,(20,0,20,32))
    raster.stroke([(2,16,1),(60,16,1)],Brush(size=8,color=(0,255,0,255)),selection=selection)
    image=raster.render()
    assert image.getpixel((30,16))[3]>0
    assert image.getpixel((5,16))[3]==0
    assert image.getpixel((58,16))[3]==0
