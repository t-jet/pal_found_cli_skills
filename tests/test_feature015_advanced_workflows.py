"""Synthetic, network-free checks for the T39/T41 guide examples."""

from __future__ import annotations

import re
import sys
import types
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1] / ".agents/skills/pal-found-dev/references/pipelines"


def example(
    page: str,
    function_name: str,
    monkeypatch: pytest.MonkeyPatch,
    pandas: object | None = None,
    replacements: dict[str, str] | None = None,
):
    """Load a guide function with inert decorator and optional fake pandas."""
    content = (ROOT / page).read_text(encoding="utf-8")
    blocks = re.findall(r"```python\n(.*?)\n```", content, flags=re.DOTALL)
    source = next(block for block in blocks if f"def {function_name}(" in block)
    for old, new in (replacements or {}).items():
        source = source.replace(old, new)
    api = types.ModuleType("transforms.api")

    class Binding:
        def __call__(self, func=None, **_kwargs):
            return func if func is not None else self

        def using(self, **_kwargs):
            return self

        def with_container(self, **_kwargs):
            return self

    api.transform = Binding()
    api.Input = lambda value: value
    api.Output = lambda value: value
    monkeypatch.setitem(sys.modules, "transforms", types.ModuleType("transforms"))
    monkeypatch.setitem(sys.modules, "transforms.api", api)
    if pandas is not None:
        monkeypatch.setitem(sys.modules, "pandas", pandas)
    namespace: dict[str, object] = {}
    exec(compile(source, page, "exec"), namespace)
    return namespace[function_name]


def test_spark_metadata_passes_exact_columns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Spark example sends descriptions and typeclasses for selected columns."""
    func = example("spark-output-metadata.md", "add_metadata", monkeypatch)

    class Frame:
        columns = ["record_id", "label"]

        def select(self, *_names: str):
            return self

    class Source:
        def dataframe(self):
            return Frame()

    class Result:
        observed = None

        def write_dataframe(self, frame, **kwargs):
            self.observed = (frame, kwargs)

    result = Result()
    func(Source(), result)
    frame, options = result.observed
    assert frame.columns == ["record_id", "label"]
    assert set(options["column_descriptions"]) == set(frame.columns)
    assert options["column_typeclasses"]["record_id"] == [{"name": "identifier", "kind": "semantic"}]


def test_spark_metadata_rejects_misspelled_column(monkeypatch: pytest.MonkeyPatch) -> None:
    """Explicit guide guard catches a key the underlying writer would ignore."""
    func = example("spark-output-metadata.md", "add_metadata", monkeypatch)

    class Frame:
        columns = ["record_id"]

        def select(self, *_names: str):
            return self

    class Source:
        def dataframe(self):
            return Frame()

    with pytest.raises(ValueError, match="label"):
        func(Source(), object())


@pytest.mark.parametrize("length,raises", [(800, False), (801, True)])
def test_spark_description_length(monkeypatch: pytest.MonkeyPatch, length: int, raises: bool) -> None:
    """The guide permits 800 characters and rejects 801 before write."""
    func = example(
        "spark-output-metadata.md",
        "add_metadata",
        monkeypatch,
        replacements={'"Stable record identifier"': repr("x" * length)},
    )

    class Frame:
        columns = ["record_id", "label"]

        def select(self, *_names: str):
            return self

    source = types.SimpleNamespace(dataframe=lambda: Frame())
    result = types.SimpleNamespace(write_dataframe=lambda *_args, **_kwargs: None)
    if raises:
        with pytest.raises(ValueError, match="800"):
            func(source, result)
    else:
        func(source, result)


def test_spark_typeclass_shape(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unexpected typeclass keys fail before the writer call."""
    func = example(
        "spark-output-metadata.md",
        "add_metadata",
        monkeypatch,
        replacements={'"kind": "semantic"': '"other": "semantic"'},
    )

    class Frame:
        columns = ["record_id", "label"]

        def select(self, *_names: str):
            return self

    with pytest.raises(ValueError, match="typeclass"):
        func(types.SimpleNamespace(dataframe=lambda: Frame()), object())


def test_schemaless_empty_and_oversize(monkeypatch: pytest.MonkeyPatch) -> None:
    """Empty inventory and oversize bytes stop before a table write."""
    pandas = types.ModuleType("pandas")
    pandas.read_csv = lambda *_args, **_kwargs: ["row"]
    pandas.concat = lambda frames, **_kwargs: frames
    func = example("advanced-python-transforms.md", "parse_files", monkeypatch, pandas)

    class File:
        path = "large.csv"

    class FS:
        files = []

        def ls(self, **_kwargs):
            return self.files

        def open(self, *_args):
            return types.SimpleNamespace(__enter__=lambda self: self)

    fs = FS()
    source = types.SimpleNamespace(filesystem=lambda: fs)
    with pytest.raises(ValueError, match="No CSV"):
        func(source, object())

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _limit):
            return b"x" * 8_000_001

    fs.files = [File()]
    fs.open = lambda *_args: Stream()
    with pytest.raises(ValueError, match="large.csv"):
        func(source, object())


def test_schemaless_two_files_and_malformed(monkeypatch: pytest.MonkeyPatch) -> None:
    """The guide selects two CSV files and names the malformed one."""
    pandas = types.ModuleType("pandas")
    pandas.read_csv = lambda stream, **_kwargs: stream.read().decode("utf-8")
    pandas.concat = lambda frames, **_kwargs: ",".join(frames)
    func = example("advanced-python-transforms.md", "parse_files", monkeypatch, pandas)

    class Stream:
        def __init__(self, value: bytes):
            self.value = value

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def read(self, _limit):
            return self.value

    files = [types.SimpleNamespace(path="a.csv"), types.SimpleNamespace(path="b.csv")]
    payloads = {"a.csv": b"a", "b.csv": b"b"}
    fs = types.SimpleNamespace(
        ls=lambda **_kwargs: files,
        open=lambda path, _mode: Stream(payloads[path]),
    )
    result = types.SimpleNamespace(value=None)
    result.write_table = lambda value: setattr(result, "value", value)
    func(types.SimpleNamespace(filesystem=lambda: fs), result)
    assert result.value == "a,b"

    payloads["b.csv"] = b"\xff"
    with pytest.raises(ValueError, match="b.csv"):
        func(types.SimpleNamespace(filesystem=lambda: fs), result)


def test_datafusion_example_writes_filtered_arrow(monkeypatch: pytest.MonkeyPatch) -> None:
    """The DataFusion path reads input and sends filtered table to output."""
    events: list[tuple[str, object]] = []
    module = types.ModuleType("datafusion")
    functions = types.ModuleType("datafusion.functions")

    class Expr:
        def __gt__(self, value):
            return ("gt", value)

    functions.col = lambda name: Expr()
    module.lit = lambda value: value

    class Table:
        def filter(self, expression):
            events.append(("filter", expression))
            return self

        def to_arrow_table(self):
            return ["positive-row"]

    class Context:
        def read_parquet(self, path):
            events.append(("read", path))
            return Table()

    module.SessionContext = Context
    monkeypatch.setitem(sys.modules, "datafusion", module)
    monkeypatch.setitem(sys.modules, "datafusion.functions", functions)
    func = example("advanced-python-transforms.md", "filter_rows", monkeypatch)
    result = types.SimpleNamespace(write_table=lambda value: events.append(("write", value)))
    func(types.SimpleNamespace(path=lambda: "/prepared/input"), result)
    assert events[0] == ("read", "/prepared/input")
    assert events[1] == ("filter", ("gt", 0))
    assert events[2] == ("write", ["positive-row"])


def test_datafusion_raw_parquet_uses_output_property(monkeypatch: pytest.MonkeyPatch) -> None:
    """Raw route writes Parquet below the property value, then commits that folder."""
    content = (ROOT / "advanced-python-transforms.md").read_text(encoding="utf-8")
    source = next(
        block for block in re.findall(r"```python\n(.*?)\n```", content, flags=re.DOTALL)
        if "folder = Path(result.path_for_write_table)" in block
    )
    events = []
    parquet = types.ModuleType("pyarrow.parquet")
    parquet.write_table = lambda table, path: events.append(("parquet", table, path))
    monkeypatch.setitem(sys.modules, "pyarrow", types.ModuleType("pyarrow"))
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", parquet)
    filtered = types.SimpleNamespace(to_arrow_table=lambda: ["positive-row"])
    result = types.SimpleNamespace(
        path_for_write_table="/prepared/output",
        write_table=lambda path: events.append(("write", path)),
    )
    exec(compile(source, "advanced-python-transforms.md", "exec"), {"filtered": filtered, "result": result})
    assert events[0] == ("parquet", ["positive-row"], Path("/prepared/output/part-000.parquet"))
    assert events[1] == ("write", "/prepared/output")


def test_container_example_uses_fixed_checked_command(monkeypatch: pytest.MonkeyPatch) -> None:
    """Container example invokes a fixed argv without a shell."""
    calls = []
    monkeypatch.setattr("subprocess.run", lambda *args, **kwargs: calls.append((args, kwargs)))
    pandas = types.ModuleType("pandas")
    pandas.read_csv = lambda path, **_kwargs: path
    func = example("advanced-python-transforms.md", "compute", monkeypatch, pandas)
    result = types.SimpleNamespace(write_table=lambda value: calls.append(("write", value)))
    func(result)
    assert calls[0] == (((["/opt/tools/make_csv", "/tmp/result.csv"]),), {"check": True})
    assert calls[1] == ("write", "/tmp/result.csv")
