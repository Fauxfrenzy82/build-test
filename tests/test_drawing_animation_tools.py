import pytest
from softframe.drawing import DrawingDocument, DrawingCanvas, Path, Palette
from softframe.animation import CelExposure, ExposureTrack, ExposureSheet

def test_flood_fill_respects_closed_line_art():
    doc=DrawingDocument(24,24)
    outline=Path(stroke=(0,0,0,255),stroke_width=2).move_to(3,3).line_to(20,3).line_to(20,20).line_to(3,20).close()
    doc.layers[0].elements.append(outline.to_dict())
    doc.layers[0].elements.append({"type":"fill","point":[10,10],"color":[255,0,0,255],"tolerance":0})
    image=DrawingCanvas(doc).render()
    assert image.getpixel((10,10))==(255,0,0,255)
    assert image.getpixel((1,1))[3]==0

def test_palette_named_swatches_and_roundtrip():
    palette=Palette("Anime skin")
    swatch=palette.add("base",(230,180,150,255),"skin")
    clone=Palette.from_dict(palette.to_dict())
    assert clone.get(swatch.id).color==(230,180,150,255)
    with pytest.raises(ValueError): clone.add("base",(1,2,3,255),"skin")

def test_exposure_sheet_holds_drawing_and_leaves_gaps_blank():
    sheet=ExposureSheet(24,12,[ExposureTrack("line-art",[
        CelExposure(0,3,"cel-a"),CelExposure(5,4,"cel-b")])])
    assert sheet.sample(1)["line-art"].drawing_document_id=="cel-a"
    assert sheet.sample(4)["line-art"] is None
    assert sheet.sample(7)["line-art"].drawing_document_id=="cel-b"

def test_exposure_sheet_rejects_overlapping_cels():
    with pytest.raises(ValueError):
        ExposureTrack("bad",[CelExposure(0,5,"a"),CelExposure(4,2,"b")])
