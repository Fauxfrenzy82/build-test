def test_five_second_quality_gate_generates_exact_frame_sequence(tmp_path):
    from softframe.demos.drawing_quality import render_quality_gate
    result=render_quality_gate(tmp_path/"quality",fps=2,duration=5,make_video=False)
    assert result["frames"]==10
    assert (tmp_path/"quality"/"frames"/"frame_000009.png").exists()
    assert (tmp_path/"quality"/"preview-contact-sheet.jpg").exists()
    from PIL import Image
    with Image.open(tmp_path/"quality"/"frames"/"frame_000000.png") as image:
        assert image.size==(640,360)
