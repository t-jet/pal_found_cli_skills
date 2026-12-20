# Repository authoring and review

[Pipeline guide](../pipelines.md) | [Development guide](../../SKILL.md)

## Concept and lifecycle

Code Repositories holds source and its Git history. A transform definition
declares data dependencies; pipeline registration makes it discoverable to
Foundry. A commit records code. Checks, a reviewed merge, artifact publication
and an output build are separate steps with different evidence.

| Repository area | Use it to establish |
| --- | --- |
| Code | File/package location, source changes and selected branch. |
| Branches | Base and working branches; identify the intended merge target. |
| Tags | Named code revisions used by the repository's release convention. |
| Pull Requests | Proposed comparison, reviewer discussion and merge decision. |
| Checks | Build/test/check results for the relevant commit. |
| Settings | Applicable branch protections, repository configuration and artifacts. |

## Prerequisites

Obtain a repository, intended base/target branch, authorized input datasets and
output location, schema examples, prepared Python environment and permission
to edit that repository and create/update its output. Branch protection and
review policy may restrict merge or release to designated identities.
Local fixtures and source editing need only prepared tools. Repository UI,
tenant preview, checks, merge, publication and builds need enrollment access.
Administrator-controlled configuration must be confirmed by its owner.

## Procedure

1. Open Code and verify the displayed branch. Open Branches to create or select
   a working branch based on the intended target; record its exact name.
2. Identify the Python package and registration entry point from the existing
   template. Keep transform modules, shared business logic and tests separate.
3. Add declared inputs/outputs and the transform implementation. Register its
   module through `Pipeline.discover_transforms` or explicit `add_transforms`.
   Discovery imports modules, so keep external calls and other side effects
   inside the compute function rather than at module import time.
4. Preview the selected transform on the intended branch/context. Inspect
   schema and sample results; record limits and resolved inputs. Continue with
   [tests and expectations](testing.md) before production release.
5. Commit the change. In Checks, inspect results for that exact commit rather
   than an older successful revision. Resolve failed checks before proposing
   release.
6. Open a pull request against the intended target. Review code, dataset
   contracts, tests, security effects and migration/recompute needs. Apply
   branch protections from Settings and obtain required approvals.
7. Merge only the reviewed revision. Follow the repository's artifact/tag
   convention and [production release](releases.md), then inspect output builds.

## Custom CI jobs

Foundry manages the default jobs in `ci.yml`. For an additional job, put
`ci.additions.yml` at the repository root; upgrades can overwrite `ci.yml`.
Custom CI jobs are beta. Confirm the feature is available in the selected
repository before planning a check. A custom job has `steps` containing shell
commands and may set `runs-at: START` or `END`, a timeout and job-specific
`env`. Top-level `env` applies to every job. Use new job and variable names;
collisions with `ci.yml` make checks fail. Each step runs in a separate Bash
process, so an exported variable does not carry into the next step. A failing
step stops that job. A failing `START` job prevents later default jobs from
running. See the [Custom CI file reference](https://www.palantir.com/docs/foundry/code-repositories/custom-ci#file-reference).

For a job that needs a Data Connection source, have its owner confirm import
and export settings, egress policy and permissions before enabling it. The
source needs an API name, must be imported into the repository and must appear
under top-level `sources` in `ci.additions.yml`; importing alone does not grant
job access. Import requires `Editor` permission on the source. Declared source
secrets become environment variables named `<source API name>_<secret name>`.
Check for presence without printing values or committing them. Source secrets
take precedence over an `env` variable with the same name; keep source/secret
name pairs unique. Jobs can send repository data externally, and checks do not
validate its markings. Require the source owner to review egress and export
policy before running the job. See [source setup and access](https://www.palantir.com/docs/foundry/code-repositories/custom-ci#use-sources-in-jobs).

With a prepared, authorized source named `MySource` and secret `password`, a
bounded example is:

```yaml
sources:
  - MySource
jobs:
  verify-source-access:
    runs-at: START
    timeout: 5 minutes
    steps:
      - test -n "$MySource_password"
```

Commit the file on the selected branch and inspect each job's status and logs
in Checks for that exact commit. An empty secret check, missing source API
name, absent import or denied source permission is a stop: ask the source
owner to correct the prerequisite, then run a fresh check. Do not copy a
secret into `env` or logs to bypass the denial. Custom jobs in a Marketplace
product are not guaranteed to run after product deployment.

## Repository FAQ recovery

Use the [Code Repositories FAQ](https://www.palantir.com/docs/foundry/code-repositories/faq)
to classify a failure before changing the repository:

| Symptom | Evidence and bounded next step |
| --- | --- |
| Preview passes, full build fails | Read the failed build error and its `Caused by` lines. Preview uses a subset of data, so inspect full-build values and code paths absent from the sample. If the branch needs an upgrade, use the repository Upgrade action and review its PR before merging. |
| Workbook code fails in a repository | Compare transform decorator and return/write behavior, declared inputs, DataFrame names, library availability and input branches. Keep the two execution contexts distinct. |
| Checks fail to obtain a formerly available Conda package | Record the exact `PackageNotFoundError` or `MD5MismatchError` and commit. If failure persists, follow the FAQ's repository cache steps with an authorized maintainer; contact Palantir Support if those steps fail. Do not change package version blindly. |
| Deleted code needs recovery | Inspect the repository branch history. If the transform was built into a dataset, Dataset Preview Compare may expose its earlier code. Restore the selected revision through normal review. |
| Repository needs duplication | No built-in duplicate action exists. An authorized clone and push to a new repository also requires adding input references to the new project. |

CI checks fix input/output declarations at each commit; a transform cannot
dynamically choose those declarations at build start. A passing check, preview
and full output build remain separate evidence. Record the branch, commit,
check result and build ID that support the requested outcome.

## Worked example

Illustrative package layout:

```text
myproject/
  pipeline.py
  datasets/
    __init__.py
    orders.py
  rules.py
tests/
  test_orders.py
```

`orders.py` defines the transform. `rules.py` holds the tested business
function. A registration file for module-level transform discovery is:

```python
from transforms.api import Pipeline
import myproject.datasets

my_pipeline = Pipeline()
my_pipeline.discover_transforms(myproject.datasets)
```

`myproject` is an illustrative package name. Preserve the entry-point naming
and configuration supplied by the repository template. Adapt the
[complete transform example](python-transforms.md) to those package paths.
For a working branch `feature/order-quality` based on the actual production
target, record the commit, passing checks, reviewed pull request, merged
revision and resulting output build ID. Do not assume `master` is the target.

## Expected result and checks

The transform is discoverable with the intended dependencies, tests cover its
business rules, and checks reference the proposed revision. Merge evidence
identifies the reviewed target. Delivery evidence additionally identifies the
produced output, branch, committed data and successful build. A tag or merge
alone does not prove fresh production data.

## Failures and recovery

If a transform is missing, check package/module registration, imports and
duplicate output declarations. If discovery causes a network call or writes a
resource, move that effect out of module import. A protected branch rejection
requires the configured review/check process, not a force push. A successful
preview with a failed check blocks release until the underlying failure is
understood. If merge succeeds but output remains stale, investigate release
selection and the output build using [production operations](../operations.md).

Optional sources: [repository navigation](https://www.palantir.com/docs/foundry/code-repositories/navigation),
[pipeline registration](https://www.palantir.com/docs/foundry/transforms-python/pipelines),
[branch settings](https://www.palantir.com/docs/foundry/code-repositories/branch-settings),
[transform preview](https://www.palantir.com/docs/foundry/code-repositories/preview-transforms).
