import pytest
from softframe.drawing import import_svg, DrawingCanvas

def test_svg_import_preserves_editable_paths_shapes_and_viewbox_transform():
    source="""<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100" viewBox="0 0 100 100">
      <g transform="translate(5,0)">
        <rect x="10" y="10" width="20" height="20" fill="#ff0000"/>
        <path d="M 10 60 C 15 40 25 40 30 60" fill="none" stroke="#ffffff" stroke-width="2"/>
        <circle cx="60" cy="25" r="8" fill="rgb(0,0,255)"/>
      </g>
    </svg>"""
    doc=import_svg(source,name="imported")
    assert doc.width==200 and doc.height==100
    assert doc.name=="imported"
    assert len(doc.layers[0].elements)==3
    image=DrawingCanvas(doc).render()
    assert image.getpixel((35,15))[:3]==(255,0,0)
    assert image.getpixel((130,25))[2]>0

def test_svg_path_import_supports_relative_quadratic_and_smooth_curves():
    source='<svg width="100" height="100"><path d="M10 10 q 10 20 20 0 t 20 0 l 5 5 z" fill="#00ff00"/></svg>'
    doc=import_svg(source)
    path=doc.layers[0].elements[0]
    assert any(c["op"]=="cubic" for c in path["commands"])
    assert any(c["op"]=="close" for c in path["commands"])

def test_svg_import_rejects_unsupported_arc_commands_explicitly():
    with pytest.raises(ValueError,match="unsupported SVG path command"):
        import_svg('<svg width="20" height="20"><path d="M0 0 A10 10 0 0 1 20 20"/></svg>')

def test_svg_import_supports_target_size_and_transform():
    doc=import_svg('<svg width="20" height="20"><rect x="1" y="1" width="4" height="4" transform="translate(5,0)" fill="white"/></svg>',target_size=(40,40))
    image=DrawingCanvas(doc).render()
    assert image.getpixel((12,4))[3]>0
