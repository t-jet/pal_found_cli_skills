# Advanced Python transforms

[Pipeline guide](../pipelines.md) | [Python transforms](python-transforms.md)

## Choose a compute path

Use a single-node transform when the input and result fit its assigned memory. Confirm the prepared `transforms` version, input schema, output path, package availability and permissions before running. A local fixture can check decisions and data handling. GPU execution, container upload and a Foundry build require an enabled enrollment and separate observation.

| Need | Choose | Stop or recover |
| --- | --- | --- |
| SQL over raw Parquet without DataFrame conversion | DataFusion on a schema-bearing input | Missing package or non-Parquet raw output: provision dependency or use a supported table writer. |
| pandas-like work on an available NVIDIA GPU | cuDF | No GPU or project resource queue: use a CPU implementation sized for memory. |
| Polars lazy GPU collection | `cudf-polars` with `pl.GPUEngine()` | Unsupported operation or result too large for GPU/system memory: use CPU or redesign. GPU collection materializes the result; `sink_parquet()` is unsupported in this mode. |
| Nonstandard executable or dependencies | Container-bound single-node transform | Missing image tag, Artifacts repository access or feature enablement: stop before a build. |
| Dataset files without a schema | `input.filesystem()` | Empty or malformed files: define a documented empty-result or reject with the file path. Do not call schema-only `path()`, `pandas()`, `polars()` or `arrow()` on that input. |

## DataFusion and GPU

`input.path()` downloads schema-bearing dataset files on demand. For raw-file output, place **only Parquet** files under `output.path_for_write_table`, then pass that folder to `output.write_table`. An Arrow table returned by DataFusion may instead go directly to `write_table`. Do not pass an arbitrary scratch folder or CSV to the raw-file writer.

```python
from transforms.api import Input, Output, transform


@transform.using(source=Input("/EXAMPLE/source"), result=Output("/EXAMPLE/result"))
def filter_rows(source, result):
    import datafusion  # prepared runtime dependency
    from datafusion import lit
    from datafusion.functions import col

    ctx = datafusion.SessionContext()
    table = ctx.read_parquet(source.path())
    filtered = table.filter(col("amount") > lit(0))
    result.write_table(filtered.to_arrow_table())
```

Replace example paths with authorized datasets. Check output schema and a bounded positive-row fixture before a build. DataFusion syntax and available methods depend on the prepared package version; validate the chosen expression against that version.

For the raw Parquet route, use the output object's `path_for_write_table` **property**, not a method. The property is the designated folder value. Write Parquet there and pass that folder value to `write_table`. In the same transform, replace the final Arrow-table write above with:

```python
from pathlib import Path
import pyarrow.parquet as pq

folder = Path(result.path_for_write_table)
pq.write_table(filtered.to_arrow_table(), folder / "part-000.parquet")
result.write_table(result.path_for_write_table)
```

Here `result` is the output parameter bound by `Output(...)`; changing its local name does not change the property. The prepared runtime supplies the folder. Check the Parquet schema and bounded rows before a build, and confirm the authorized build actually writes the output. A scratch folder or CSV cannot substitute for this raw-file route.

For cuDF, request a supported GPU with `@transform.using(...).with_resources(gpu_type="NVIDIA_T4", memory_gb=32)`, declare the matching `cudf` dependency in the prepared runtime and import it inside the compute function. Convert a bounded pandas input with `cudf.from_pandas(...)`, then convert the result to a supported table format for `write_table`. For Polars GPU, declare `cudf-polars` in `conda_recipe/meta.yaml` run requirements and collect a bounded lazy query with `pl.GPUEngine()`. Confirm the enrollment has the GPU and its queue before selecting either path. CPU fallback must use a separate tested route; dropping the resource request alone does not make cuDF run on CPU.

## Bring a container

First confirm containerized workflows are enabled. Build a versioned image that meets Foundry image requirements, publish it to an authorized Artifacts repository, and add that repository as a Code Repository backing repository. A local Dockerfile is preparation evidence; it does not prove image publication.

```python
import subprocess
import pandas as pd
from transforms.api import Output, transform


@transform.using(result=Output("/EXAMPLE/result")).with_container(
    container_image="approved-image", container_tag="1.0.0"
)
def compute(result):
    # Approved image contains /opt/tools/make_csv; reject a failed command.
    subprocess.run(["/opt/tools/make_csv", "/tmp/result.csv"], check=True)
    result.write_table(pd.read_csv("/tmp/result.csv", dtype=str))
```

`with_container` accepts `container_image`, `container_tag` and optional `container_shell_command`. If any is set, both image and tag are required. The default command starts the Python environment and transform function. A custom shell command replaces that startup; make it explicitly invoke the transform if that is intended. Preview is unsupported for container-bound workflows. Validate image identity, backing access and command outcome through an authorized build, then inspect output or build failure. Never treat a local mock as a successful upload or build.

## Process schemaless files

Use `input.filesystem().ls()` and `filesystem.open(file.path, "rb")`. The example checks the empty case and reports malformed CSV with its path. It writes one bounded table; adapt the output schema and error policy before use.

```python
import io
import pandas as pd
from transforms.api import Input, Output, transform


@transform.using(source=Input("/EXAMPLE/files"), result=Output("/EXAMPLE/table"))
def parse_files(source, result):
    fs = source.filesystem()
    files = list(fs.ls(glob="**/*.csv"))
    if not files:
        raise ValueError("No CSV files in input dataset")
    frames = []
    for file in files:
        try:
            with fs.open(file.path, "rb") as stream:
                payload = stream.read(8_000_001)
            if len(payload) > 8_000_000:
                raise ValueError(f"CSV exceeds local limit: {file.path}")
            frames.append(pd.read_csv(io.BytesIO(payload), dtype=str))
        except Exception as exc:
            raise ValueError(f"Invalid CSV: {file.path}") from exc
    result.write_table(pd.concat(frames, ignore_index=True))
```

Prepare pandas and the chosen output table support. A synthetic filesystem fixture should cover two files, no files and malformed bytes. Inspect selected paths, row count and output columns; do not claim tenant output until an authorized build/readback.

## Sources

- [Advanced single-node compute options](https://www.palantir.com/docs/foundry/transforms-python/advanced-compute/)
- [Bring your own container workflows](https://www.palantir.com/docs/foundry/transforms-python/bring-container/)
- [File processing workflows](https://www.palantir.com/docs/foundry/transforms-python/file-processing/)
