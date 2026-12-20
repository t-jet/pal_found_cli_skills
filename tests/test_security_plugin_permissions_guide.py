"""Offline guide guards for the Data Connection plugin permission decision."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / ".agents/skills/pal-found-dev"
PLATFORM = ROOT / "references/security/platform.md"
BRANCHES = ROOT / "references/security/compute-branches.md"


def test_two_project_layouts_and_access_boundary() -> None:
    """Both source-supported layouts have a bounded offline choice."""
    text = PLATFORM.read_text(encoding="utf-8")
    assert "single plugin/driver Project per Organization" in text
    assert "each\ntype in its own Project" in text
    assert "equal access across those\nmanagers" in text
    assert "uploading or attaching an asset still needs authorized Foundry access" in text
    assert "compute-branches.md#plugin-and-agent-role-decision" in text


def test_plugin_and_agent_roles_and_denials() -> None:
    """Role matrix keeps plugin and agent grants separate."""
    text = BRANCHES.read_text(encoding="utf-8")
    for required in (
        "Viewer permits viewing and downloading",
        "requires Editor on the target agent",
        "Editor inherits Viewer and can delete the asset only while no agent uses it",
        "Owner inherits\nEditor",
        "If plugin Viewer or agent Editor is absent, stop",
        "If deletion is requested while assigned, stop",
        "An offline plan cannot establish actual enrollment",
    ):
        assert required in text


def test_local_links_and_distribution_limits() -> None:
    """Owned pages remain short, linked and free of skill setup directions."""
    platform = PLATFORM.read_text(encoding="utf-8")
    branches = BRANCHES.read_text(encoding="utf-8")
    assert "platform.md#procedure" in branches
    assert len(platform.splitlines()) <= 300
    assert len(branches.splitlines()) <= 300
    for text in (platform, branches):
        assert "install this skill" not in text.lower()
        assert "copy this skill" not in text.lower()
