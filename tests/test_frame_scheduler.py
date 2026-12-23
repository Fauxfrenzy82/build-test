from PIL import Image
from softframe.production.scheduler import FrameScheduler


def test_scheduler_renders_and_resumes_only_missing_frames(tmp_path):
    calls = []
    def render(index):
        calls.append(index)
        return Image.new("RGBA", (16, 12), (index, 0, 0, 255))
    first = FrameScheduler(workers=2).render(5, render, tmp_path, "scene-v1")
    assert first.completed_frames == 5
    assert first.rendered_frames == 5
    second = FrameScheduler(workers=2).render(5, render, tmp_path, "scene-v1")
    assert second.reused_frames == 5
    assert second.rendered_frames == 0
    assert len(calls) == 5


def test_scheduler_invalidates_resume_when_render_key_changes(tmp_path):
    calls = []
    def render(index):
        calls.append(index)
        return Image.new("RGB", (8, 8), (index, 0, 0))
    FrameScheduler().render(3, render, tmp_path, "v1")
    result = FrameScheduler().render(3, render, tmp_path, "v2")
    assert result.rendered_frames == 3
    assert len(calls) == 6
