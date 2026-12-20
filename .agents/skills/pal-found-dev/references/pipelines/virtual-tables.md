# Python transforms on virtual tables

[Pipeline guide](../pipelines.md) | [Development guide](../../SKILL.md)

## Choose compute before writing code

A virtual table points to data in a supported external source. A Python
transform can read or write it through the `transforms-tables` library. The
table data need not be copied into a Foundry dataset.

| Inputs and outputs | Compute choice |
| --- | --- |
| Virtual tables from different sources, or a mix of virtual tables and Foundry datasets | Foundry Spark. Check each source's read/write permissions. |
| Virtual tables all on one compatible source | Foundry Spark or that source's compute pushdown. |
| Iceberg-backed virtual table with a supported single-node engine | A supported single-node engine may also work; check its table contract. |

Pushdown runs the data operation in BigQuery, Databricks, or Snowflake while
Foundry orchestrates it. Every input and output must use the **same source
connection**. Confirm source identity from the supplied table metadata, not
from table names. If sources differ, choose Foundry-native Spark or split the
pipeline. `@incremental` is unsupported with pushdown. A transform using
`use_external_systems` cannot use virtual tables; use a source-based external
transform or separate the two concerns into different transforms.

## Prepare table inputs and an output

1. Use a current Python Code Repository and add `transforms-tables` through
   its prepared Libraries configuration. Confirm the library is available in
   the selected repository environment before checks.
2. Obtain each virtual table RID or Compass path, its source RID, and the
   output table's external locator. Import the output source into the Code
   Repository through its source sidebar before checks. Confirm the source
   allows the required imports, exports, queries, egress, and writes.
   Provider credentials and grants must already be configured for the chosen
   connection.
3. Pick a stable Compass output registration path. `TableOutput` needs that
   path, source RID, and external locator for a new table. Checks create the
   virtual-table registration. Once it exists, the output table RID can replace
   the creation arguments. Do not silently change the registered output
   location; create and review a new output when its destination changes.
4. Record the expected input schema, output columns, write mode, and a small
   example result. A local fake table proves the proposed transformation only;
   an actual external query needs authorized source access and observed output.

Foundry-native Spark can combine different source tables and datasets. This
example keeps the table arguments visible; replace the paths and source
locator with approved values:

```python
from transforms.api import transform
from transforms.tables import (
    SnowflakeTable,
    TableInput,
    TableOutput,
    TableTransformInput,
    TableTransformOutput,
)


@transform.spark.using(
    source_table=TableInput("/project/input_table"),
    output_table=TableOutput(
        "/project/output_table",
        "ri.magritte..source.approved",
        SnowflakeTable("DATABASE", "SCHEMA", "RESULT"),
    ),
)
def compute(
    source_table: TableTransformInput,
    output_table: TableTransformOutput,
) -> None:
    output_table.write_dataframe(source_table.dataframe())
```

## BigQuery pushdown

Use the BigQuery virtual-table source for every input and output. BigQuery
pushdown uses Ibis expressions and the single-node decorator, not Foundry
Spark DataFrame methods. The example writes a full replacement by default;
`write(table, mode="append")` appends when that result is intended.

```python
from transforms.api import transform
from transforms.tables import BigQueryTable, IbisInput, IbisOutput, TableInput, TableOutput


@transform.bigquery.using(
    source_table=TableInput("ri.tables.main.table.input"),
    output_table=TableOutput(
        "/project/bigquery_result",
        "ri.magritte..source.bigquery",
        BigQueryTable("PROJECT", "DATASET", "RESULT"),
    ),
)
def compute_bigquery(source_table: IbisInput, output_table: IbisOutput) -> None:
    output_table.write(source_table.table())
```

Check Ibis support for each expression in the prepared environment. If the
connection or required grant is missing, stop before a query and report the
missing source or permission. Do not add `@incremental` to this transform.

## Databricks pushdown

Use virtual tables registered to the same Databricks source. Select a prepared
`databricks-connect` version compatible with serverless or the selected
cluster. The Code Repository Libraries tab can supply the package; a prepared
`conda_recipe/meta.yaml` pip requirement can also pin it. Databricks Connect
exposes a PySpark-style DataFrame, though feature support follows the selected
Databricks runtime.

```python
from pyspark.sql.functions import col
from transforms.api import transform
from transforms.tables import DatabricksInput, DatabricksOutput, TableInput, TableOutput


@transform.databricks.using(
    source_table=TableInput("ri.tables.main.table.input"),
    output_table=TableOutput(
        "/project/databricks_result",
        "ri.magritte..source.databricks",
        "CATALOG.SCHEMA.RESULT",
    ),
)
def compute_databricks(
    source_table: DatabricksInput,
    output_table: DatabricksOutput,
) -> None:
    output_table.write_dataframe(source_table.dataframe().filter(col("id") > 1))
```

Serverless is the default in the documented Databricks path; select a
compatible cluster only when its ID and runtime are supplied. Foundry's small
orchestration container does not set the Databricks cluster size. Check the
connection, compute entitlement, package version, and external table grants
before claiming a run.

## Snowflake pushdown

Use the same Snowflake source for all tables. Snowpark is the default API for
the example below; a separately configured Snowpark Connect path can expose
PySpark APIs. Snowflake writes replace contents by default and accept
`mode="append"` when appending is intended.

```python
from transforms.api import transform
from transforms.tables import (
    SnowflakeInput,
    SnowflakeOutput,
    SnowflakeTable,
    TableInput,
    TableOutput,
)


@transform.snowflake.using(
    source_table=TableInput("ri.tables.main.table.input"),
    output_table=TableOutput(
        "/project/snowflake_result",
        "ri.magritte..source.snowflake",
        SnowflakeTable("DATABASE", "SCHEMA", "RESULT"),
    ),
)
def compute_snowflake(
    source_table: SnowflakeInput,
    output_table: SnowflakeOutput,
) -> None:
    output_table.write_dataframe(source_table.dataframe())
```

The configured source warehouse supplies compute unless a reviewed transform
selects another warehouse. Increasing resources on Foundry's orchestration
container does not enlarge Snowflake compute. Check warehouse usage and table
grants before execution.

## Validate and recover

For a local task, record the input and output source IDs, external locator,
decorator, library/runtime choice, write mode, expected rows, and the check
you would run. Reject mixed-source pushdown, a changed output location,
`@incremental` pushdown, and `use_external_systems` with a virtual table before
any provider call. If the source is incompatible, switch to Foundry Spark or
split the transform. If credentials, egress, package, or provider runtime are
absent, report the exact missing prerequisite and keep external execution
unobserved. A successful synthetic check is not a warehouse run.

Source provenance: Palantir Python transform documentation for
[overview](https://www.palantir.com/docs/foundry/transforms-python/tables-overview/),
[API](https://www.palantir.com/docs/foundry/transforms-python/tables-api/),
[pushdown](https://www.palantir.com/docs/foundry/transforms-python/tables-compute-pushdown/),
[BigQuery](https://www.palantir.com/docs/foundry/transforms-python/tables-bigquery/),
[Databricks](https://www.palantir.com/docs/foundry/transforms-python/tables-databricks/),
and [Snowflake](https://www.palantir.com/docs/foundry/transforms-python/tables-snowflake/).
