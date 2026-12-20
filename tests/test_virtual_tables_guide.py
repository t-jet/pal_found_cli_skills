"""Local syntax and fake-client checks for the T40 virtual-table examples."""

from __future__ import annotations

import ast
import re
from pathlib import Path


GUIDE = (
    Path(__file__).resolve().parents[1]
    / ".agents/skills/pal-found-dev/references/pipelines/virtual-tables.md"
)


def _python_examples() -> list[str]:
    text = GUIDE.read_text(encoding="utf-8")
    return re.findall(r"```python\n(.*?)\n```", text, flags=re.DOTALL)


def test_all_four_examples_parse_and_use_distinct_engines() -> None:
    """Examples use valid Python and bind each engine to its own API."""
    examples = _python_examples()
    assert len(examples) == 4
    expected_decorators = ("spark", "bigquery", "databricks", "snowflake")
    expected_types = (
        ("TableTransformInput", "TableTransformOutput"),
        ("IbisInput", "IbisOutput"),
        ("DatabricksInput", "DatabricksOutput"),
        ("SnowflakeInput", "SnowflakeOutput"),
    )
    for example, engine, types in zip(examples, expected_decorators, expected_types):
        tree = ast.parse(example)
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
        assert len(functions) == 1
        function = functions[0]
        assert len(function.decorator_list) == 1
        decorator = function.decorator_list[0]
        assert isinstance(decorator, ast.Call)
        assert isinstance(decorator.func, ast.Attribute)
        assert decorator.func.attr == "using"
        assert isinstance(decorator.func.value, ast.Attribute)
        assert decorator.func.value.attr == engine
        annotations = [ast.unparse(arg.annotation) for arg in function.args.args]
        assert annotations == list(types)


def test_table_bindings_and_operations_are_engine_specific() -> None:
    """Output creation and write methods match documented provider APIs."""
    trees = [ast.parse(example) for example in _python_examples()]
    source = [ast.unparse(tree) for tree in trees]
    assert "SnowflakeTable('DATABASE', 'SCHEMA', 'RESULT')" in source[0]
    assert "BigQueryTable('PROJECT', 'DATASET', 'RESULT')" in source[1]
    assert "output_table.write(source_table.table())" in source[1]
    assert "output_table.write_dataframe(source_table.dataframe().filter(col('id') > 1))" in source[2]
    assert "SnowflakeTable('DATABASE', 'SCHEMA', 'RESULT')" in source[3]
    assert "output_table.write_dataframe(source_table.dataframe())" in source[3]
    for rendered in source:
        assert "TableInput(" in rendered
        assert "TableOutput(" in rendered


def test_guide_rejects_unsupported_pushdown_shapes() -> None:
    """Reader sees explicit stops before an external call is attempted."""
    text = GUIDE.read_text(encoding="utf-8")
    assert "same source\nconnection" in text
    assert "@incremental" in text
    assert "use_external_systems" in text
    assert "changed output location" in text
    assert "external execution\nunobserved" in text
