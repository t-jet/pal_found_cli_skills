# Discover, use and share Python libraries

[Pipeline guide](../pipelines.md) | [Development guide](../../SKILL.md)

## Concept and lifecycle

Code Repositories can use public Python packages and libraries published in
Foundry. A consuming repository selects a library version and records the
dependency in its environment. A shared library is a separate Python Library
(Conda) repository. Its package becomes available to consumers after a tagged
version passes repository checks. Publishing that Foundry package is distinct
from publishing this local skill bundle.

The older shared-channel path is deprecated and may be unavailable. Use the
Python Library (Conda) repository flow for new shared code.

## Prerequisites

Identify the consuming Code Repository, branch, required package and version,
and the user or service identity that can read its backing Artifacts repository.
For sharing, provide a Python Library (Conda) repository, proposed package name,
source commit, release tag and consumer identities. Repository checks, tags,
package publication and permission changes require an authorized Foundry
environment. An offline plan can identify these inputs and expected results;
it cannot assert that a package was published.

## Discover and use a library

1. In the consuming Code Repository, open the Libraries/package tab and search
   for the package. Inspect its available version and backing repository.
2. Select **Add Library** for the recommended version. If a specific version is
   required, use the library settings to select it. Record the chosen version
   and why it is needed. A pin can prevent later updates.
3. If Foundry asks to add an Artifacts repository, inspect the proposed
   dependency and Project reference. Confirm only when the repository and
   access are appropriate. If the dialog reports denied access, ask the
   repository owner for access; do not claim the dependency is usable.
4. Inspect the resulting `conda_recipe/meta.yaml` change and the repository
   checks. Use the library search interface for normal edits; direct
   `meta.yaml` changes are error prone. A pinned version appears in
   `meta.yaml`, but Task Runner does not install it. Verify checks and restart
   Code Assist before relying on the selected version.
5. Commit and review the dependency change on the intended branch. Library
   changes appear in `meta.yaml` during pull request review. Confirm the
   selected version imports in the prepared repository environment. Keep the
   local import result distinct from a Foundry check result.

If the library cannot be found, confirm its package name, published tag,
consumer repository reference and Viewer permission. If the requested version
is missing, inspect the producer's tag and check status before choosing another
version. A consuming repository does not automatically upgrade when a new
library version is published.

## Share a library between repositories

1. Create a repository from the **Python Library (Conda)** template. Its
   initial name becomes the library name. If renaming is needed, edit
   `condaPackageName` in the hidden `gradle.properties` file and verify the
   normalized package name. It accepts lowercase ASCII letters, numbers and
   hyphens; other character runs become hyphens.
2. Put importable code in a package directory containing `__init__.py`.
   Add modules under that directory, then run the prepared repository tests.
3. Review the exact source commit and create a release tag in **Branches >
   Tags**. Tag names follow SLS versioning. The default publication path
   publishes tagged commits after checks pass; changing that behavior needs
   an explicit `build.gradle` change and separate review.
4. Inspect the tag in **Tags** and the run in **Checks**. A failed or pending
   check means the version is not ready for consumers. Keep the check result,
   tag and commit together as release evidence.
5. Grant consumers Viewer access to the shared repository. In each consuming
   repository, add the library repository under **Settings > Libraries**, then
   select the intended package version through library search. Confirm its
   `meta.yaml` entry and repository checks. Consumer repositories keep their
   selected versions until upgraded deliberately.

To identify existing consumers, find the package version in the Artifacts
repository Search tab and inspect its **Consumers** section. If a consumer
cannot resolve the library, check its repository reference and permissions
before changing source code. If checks failed, repair the producer and tag a
reviewed version; do not describe the failed tag as published.

## Offline validation and result interpretation

With prepared synthetic repository, package, tag, check and permission facts,
an offline reader can produce a dependency decision or sharing plan. Check
that it names the selected version, backing repository, `meta.yaml` effect,
check state, consumer reference and recovery for denied access or missing tag.
Record `PENDING` for tenant-only check runs, package publication and actual
consumer import when no authorized Foundry observation is supplied.

Optional source provenance: [discover and use Python libraries](https://www.palantir.com/docs/foundry/transforms-python/use-python-libraries/),
[share Python libraries](https://www.palantir.com/docs/foundry/transforms-python/share-python-libraries/).
