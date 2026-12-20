"""Focused offline guards for repository CI and FAQ guidance."""

from pathlib import Path


GUIDE = (
    Path(__file__).resolve().parents[1]
    / ".agents/skills/pal-found-dev/references/pipelines/repositories.md"
)


def test_custom_ci_uses_additions_file_and_stops_on_denied_source() -> None:
    text = GUIDE.read_text(encoding="utf-8")
    section = text.split("## Custom CI jobs", 1)[1].split("## Repository FAQ recovery", 1)[0]
    assert "`ci.additions.yml`" in section
    assert "`ci.yml`" in section
    assert "`runs-at: START`" in section
    assert "top-level `sources`" in section
    assert "`Editor` permission" in section
    assert "test -n \"$MySource_password\"" in section
    assert "echo \"$MySource_password\"" not in section
    assert "denied source permission is a stop" in section
    assert "checks do not\nvalidate its markings" in section


def test_faq_separates_check_preview_and_full_build_evidence() -> None:
    text = GUIDE.read_text(encoding="utf-8")
    section = text.split("## Repository FAQ recovery", 1)[1].split("## Worked example", 1)[0]
    for problem in (
        "Preview passes, full build fails",
        "Workbook code fails in a repository",
        "formerly available Conda package",
        "Deleted code needs recovery",
        "Repository needs duplication",
    ):
        assert problem in section
    assert "`Caused by`" in section
    assert "check result and build ID" in section
    assert "cannot\ndynamically choose" in section
