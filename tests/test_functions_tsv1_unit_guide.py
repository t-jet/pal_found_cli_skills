"""Guard the source-bound TypeScript v1 Functions unit-test example."""

from pathlib import Path
import re


GUIDE = (
    Path(__file__).resolve().parents[1]
    / ".agents/skills/pal-found-dev/references/ontology/functions.md"
)


def test_tsv1_jest_example_matches_worked_method() -> None:
    """The published test must exercise the published v1 class method."""
    guide = GUIDE.read_text(encoding="utf-8")
    source = re.search(
        r"TypeScript v1, `functions-typescript/src/index.ts`:\s*```typescript\n(.*?)```",
        guide,
        re.S,
    )
    test = re.search(
        r"For the `Arithmetic.add` method above.*?```typescript\n(.*?)```",
        guide,
        re.S,
    )
    assert source is not None and test is not None
    assert 'export class Arithmetic' in source.group(1)
    assert 'public add(a: Integer, b: Integer): Integer { return a + b; }' in source.group(1)
    assert 'import { Arithmetic } from "..";' in test.group(1)
    assert 'expect(arithmetic.add(2, 3)).toEqual(5)' in test.group(1)


def test_tsv1_test_result_and_runtime_boundaries() -> None:
    """Guide keeps test, commit check, runtime, and publication states separate."""
    guide = GUIDE.read_text(encoding="utf-8")
    assert "functions-typescript/src/__tests__/index.ts" in guide
    assert "Committing also runs tests in **Checks**" in guide
    assert "If Jest is unavailable locally" in guide
    assert "A passing test does not publish or invoke a Function" in guide
    assert "https://www.palantir.com/docs/foundry/functions/unit-test-getting-started" in guide
