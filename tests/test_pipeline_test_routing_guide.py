"""Checks for source-bound offline repository test routing guidance."""

from pathlib import Path


GUIDE = (
    Path(__file__).resolve().parents[1]
    / ".agents/skills/pal-found-dev/references/pipelines/testing.md"
)


def test_java_batch_route_has_setup_and_result_boundary() -> None:
    """Java tests need the documented Gradle setup and CI result check."""
    text = GUIDE.read_text(encoding="utf-8")
    for required in (
        "com.palantir.transforms.lang.java-defaults",
        "src/test/java",
        "JUnit5 `SparkSessionExtension`",
        "batch pipelines only",
        "Streaming pipelines",
        "configured test task",
        "failing class",
    ):
        assert required in text


def test_python_route_keeps_existing_and_uses_expected_output() -> None:
    """Python fixture advice supplements the existing batch pytest route."""
    text = GUIDE.read_text(encoding="utf-8")
    for required in (
        "com.palantir.transforms.lang.pytest-defaults",
        ".maestro/bin/pytest",
        "src/test/resources",
        "expected output fixture",
        "does not support streaming pipelines",
    ):
        assert required in text


def test_existing_local_guide_links_resolve() -> None:
    """Worked example links remain usable from the standalone skill."""
    import re

    text = GUIDE.read_text(encoding="utf-8")
    for target in re.findall(r"\]\((\.\./[^)#]+)\)", text):
        assert (GUIDE.parent / target).resolve().is_file(), target


def test_leaf_length_and_distribution_boundary() -> None:
    """Keep the guide concise and free of skill installation directions."""
    text = GUIDE.read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 300
    assert "copy this skill" not in text.lower()
    assert "install the skill" not in text.lower()
    assert "pip install pal-found-dev" not in text.lower()
