# Spark output column metadata

[Pipeline guide](../pipelines.md) | [Python transforms](python-transforms.md)

## Scope and prerequisites

This procedure applies to Python **Spark** Code Repository transforms that call `TransformOutput.write_dataframe`. It does not describe the single-node `write_table` API. Supply a prepared Spark transforms runtime, input/output identifiers, a DataFrame schema, output write permission and an authorized build if published metadata must be observed. Local fixtures can verify the metadata mapping without a tenant build.

## Write descriptions and typeclasses

Pass `column_descriptions` to `write_dataframe` as a dictionary of output column names to text. Each description is at most 800 characters. The writer intersects description keys with actual DataFrame columns; a key for an absent column is ignored. Check the intersection explicitly in a local fixture so a spelling mistake is visible before a build.

`column_typeclasses` maps each column name to a list of dictionaries. Each dictionary has only string keys `name` and `kind`, with values no longer than 100 characters. Keep this shape distinct from column descriptions.

```python
from transforms.api import Input, Output, transform


@transform(source=Input("/EXAMPLE/source"), result=Output("/EXAMPLE/result"))
def add_metadata(source, result):
    frame = source.dataframe().select("record_id", "label")
    descriptions = {
        "record_id": "Stable record identifier",
        "label": "Display label",
    }
    typeclasses = {
        "record_id": [{"name": "identifier", "kind": "semantic"}],
    }
    missing = set(descriptions) - set(frame.columns)
    if missing:
        raise ValueError(f"Description keys absent from output: {sorted(missing)}")
    if any(len(text) > 800 for text in descriptions.values()):
        raise ValueError("Column description exceeds 800 characters")
    for entries in typeclasses.values():
        for entry in entries:
            if set(entry) != {"name", "kind"} or any(
                not isinstance(entry[key], str) or len(entry[key]) > 100
                for key in ("name", "kind")
            ):
                raise ValueError("Invalid column typeclass")
    result.write_dataframe(
        frame,
        column_descriptions=descriptions,
        column_typeclasses=typeclasses,
    )
```

The explicit `missing` check is an authoring safeguard. The underlying writer ignores absent description keys. If omission is intentional, remove that check and record which keys will have no published description. Preserve the actual output column names and typeclass values from the approved schema; example names are placeholders.

## Check and recover

1. In a local fixture, compare description keys with the DataFrame columns. Check one absent key, an 800-character description and a value over 800 characters separately. The documented length limit makes the last value invalid; do not infer a particular exception type without the prepared runtime.
2. Verify each typeclass entry contains only `name` and `kind`, both strings of at most 100 characters. Correct an invalid entry before a build.
3. Run the transform with an authorized input and inspect the output schema and column metadata after the build. A local fixture proves argument selection and boundary handling, not published dataset metadata.
4. If metadata is absent, verify output column spelling, selected branch/build and output permission. If the build failed, inspect the build error before retrying; do not treat a local mock call as a published change.

## Source

[Spark output column metadata](https://www.palantir.com/docs/foundry/transforms-python-spark/output-column-metadata/). The requested `transforms-python/output-column-metadata/` URL redirects to this Spark page; record both URLs when checking source provenance.
