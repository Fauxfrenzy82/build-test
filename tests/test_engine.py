from pathlib import Path
from softframe.scene import render_frame, W, H
from softframe.render import render


def test_frame_dimensions_and_rgb():
    im=render_frame(0,24)
    assert im.size==(W,H)
    assert im.mode=='RGB'


def test_frame_motion_changes_pixels():
    a=render_frame(0,24)
    b=render_frame(40,24)
    assert a.tobytes()!=b.tobytes()


def test_short_sequence(tmp_path: Path):
    result=render(tmp_path,duration=0.5,fps=4,make_video=False)
    assert result['frames']==2
    assert (tmp_path/'frames'/'frame_000001.png').exists()
    assert (tmp_path/'manifest.json').exists()
