"""Offline structural checks for the T38 library guide."""

from pathlib import Path


ROOT = Path(__file__).parent.parent
REFERENCES = ROOT / ".agents" / "skills" / "pal-found-dev" / "references"


def test_python_library_guide_is_reachable_and_covers_consumer_recovery() -> None:
    """Keep discovery and denied-access recovery reachable from pipeline navigation."""
    guide = REFERENCES / "pipelines" / "python-libraries.md"
    navigation = (REFERENCES / "pipelines.md").read_text(encoding="utf-8")
    text = " ".join(guide.read_text(encoding="utf-8").lower().split())

    assert "pipelines/python-libraries.md" in navigation
    for requirement in (
        "backing repository",
        "denied access",
        "specific version",
        "meta.yaml",
        "checks",
        "restart code assist",
    ):
        assert requirement in text


def test_python_library_guide_bounds_publication_and_consumer_upgrade() -> None:
    """Keep tag, check and permission prerequisites explicit in sharing guide."""
    text = " ".join(
        (REFERENCES / "pipelines" / "python-libraries.md")
        .read_text(encoding="utf-8")
        .lower()
        .split()
    )
    for requirement in (
        "python library (conda)",
        "tag",
        "checks pass",
        "viewer",
        "settings > libraries",
        "does not automatically upgrade",
        "cannot assert that a package was published",
        "shared-channel path is deprecated",
    ):
        assert requirement in text
