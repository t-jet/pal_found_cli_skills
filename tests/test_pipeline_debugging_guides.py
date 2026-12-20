"""Guard the offline preview and build diagnostic decision boundary."""

from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / ".agents/skills/pal-found-dev"
TRANSFORM = SKILL / "references/pipelines/python-transforms.md"
LOCAL = SKILL / "references/pipelines/local-development.md"


def test_preview_exception_routes_to_traceback_and_debugger() -> None:
    """A preview exception requires its source frame and input context."""
    transform = TRANSFORM.read_text(encoding="utf-8")
    local = LOCAL.read_text(encoding="utf-8")
    assert "Preview raises a Python exception" in transform
    assert "Exception type/message, source line, selected input and branch" in transform
    assert "NameError: name 'Statistics' is" in local
    assert "Inspect\nthat frame before editing code" in local


def test_build_failure_requires_job_evidence_after_preview() -> None:
    """A successful preview never replaces failed-build evidence."""
    transform = TRANSFORM.read_text(encoding="utf-8")
    local = LOCAL.read_text(encoding="utf-8")
    assert "Preview succeeds, build fails" in transform
    assert "Telemetry > Metrics" in transform
    assert "Builds > Actions > View logs" in local
    assert "Neither observation proves the other" in local


def test_missing_job_evidence_stops_diagnosis() -> None:
    """Unavailable job context must remain a pending build diagnosis."""
    transform = TRANSFORM.read_text(encoding="utf-8")
    local = LOCAL.read_text(encoding="utf-8")
    assert "leave the build diagnosis pending" in transform
    assert "request it from the owner" in local
    assert "Do not treat a successful preview" in local
