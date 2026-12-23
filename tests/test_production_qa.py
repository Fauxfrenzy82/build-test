from softframe.production.project import ProductionProject, Scene, Shot
from softframe.production.qa import inspect_project


def test_project_qa_flags_camera_keyframes_outside_shot():
    shot = Shot("bad camera", 0, 3, camera={"zoom": 1, "keyframes": [
        {"frame": 4, "zoom": 1.2}
    ]})
    report = inspect_project(ProductionProject("QA", scenes=[Scene("Scene", [shot])]))
    assert not report.passed
    assert report.errors[0].code == "camera-keyframe-invalid"


def test_project_qa_reports_gaps_without_blocking_render():
    first = Shot("A", 0, 3)
    second = Shot("B", 5, 2)
    report = inspect_project(ProductionProject("QA", scenes=[Scene("Scene", [first, second])]))
    assert report.passed
    assert any(issue.code == "shot-gap" for issue in report.warnings)


def test_project_qa_detects_missing_assets_when_requested(tmp_path):
    shot = Shot("BG", 0, 2, background_path=str(tmp_path / "missing.png"))
    report = inspect_project(ProductionProject("QA", scenes=[Scene("Scene", [shot])]),
                             verify_assets=True)
    assert not report.passed
    assert report.errors[0].code == "background-missing"
