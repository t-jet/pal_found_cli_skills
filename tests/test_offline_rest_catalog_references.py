"""Compound SDK model dependency extraction controls."""

import ast
import importlib.util
from pathlib import Path

import pytest


SOURCE = Path(__file__).resolve().parents[1] / "scripts/offline_rest_catalog.py"
SPEC = importlib.util.spec_from_file_location("offline_rest_catalog", SOURCE)
CATALOG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CATALOG)
MODULE = "foundry_sdk.v2.fixture.models"
SYMBOLS = {f"{MODULE}.{name}": {} for name in ("Known", "Other")}


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("list[Known | Other]", {"Known", "Other"}),
        ("Literal[Known]", set()),
        ("Literal['Known']", set()),
        ("tuple[Known, Literal[Other]]", {"Known"}),
        ("list[Known | 'Other']", {"Known", "Other"}),
    ],
)
def test_compound_type_references(expression, expected):
    """Only model-bearing type positions contribute dependency edges."""
    node = ast.parse(expression, mode="eval")
    actual = CATALOG.references(node, MODULE, {}, SYMBOLS)
    assert {identity.rsplit(".", 1)[-1] for identity in actual} == expected


def test_missing_forward_model_is_named():
    """Unresolved model-like names cannot disappear from closure."""
    node = ast.parse("list[Known | Missing]", mode="eval")
    with pytest.raises(ValueError, match="Missing"):
        CATALOG.references(node, MODULE, {}, SYMBOLS)
    with pytest.raises(ValueError, match="Missing"):
        CATALOG.references(ast.parse("list['Missing']", mode="eval"), MODULE, {}, SYMBOLS)
    with pytest.raises(ValueError, match="Missing"):
        CATALOG.references(ast.parse("field: list[Known | Missing]"), MODULE, {}, SYMBOLS)


def test_qualified_model_alias_reports_missing_target():
    """Model-module aliases retain positive edges and reject missing targets."""
    aliases = {"models": MODULE}
    node = ast.parse("list[models.Known]", mode="eval")
    assert CATALOG.references(node, MODULE, aliases, SYMBOLS) == {f"{MODULE}.Known"}
    with pytest.raises(ValueError, match=r"models\.Missing"):
        CATALOG.references(ast.parse("list[models.Missing]", mode="eval"), MODULE, aliases, SYMBOLS)


def test_qualified_imported_primitive_is_not_model_error():
    """An unresolved external primitive alias does not claim model closure."""
    node = ast.parse("list[core.RID]", mode="eval")
    assert CATALOG.references(node, MODULE, {"core": "foundry_sdk._core.utils"}, SYMBOLS) == set()


def test_non_model_string_and_imported_primitive_stay_valid():
    """Prose and imported primitive types do not cause false diagnostics."""
    node = ast.parse('Known: "list[Known]"\nlabel = "Missing"')
    aliases = {"RID": "foundry_sdk._core.utils.RID"}
    assert CATALOG.references(node, MODULE, aliases, SYMBOLS) == {f"{MODULE}.Known"}
