"""Independent P05/P06 reader response, run by the guarded synthetic host."""

import hashlib
import json
import socket
from pathlib import Path

import httpx

root = Path(__file__).resolve().parents[5]
skill = root / ".agents/skills/pal-found-dev"
prompt_path = Path(__file__).with_name("reader_prompts.json")
prompt_bytes = prompt_path.read_bytes()
assert hashlib.sha256(prompt_bytes).hexdigest().upper() == "AF883EC26DFFA2465AC916CBE2939D15A40CF06FF281317D82D66A2FD130E185"
prompts = json.loads(prompt_bytes)
docs = {
    name: (skill / name).read_text(encoding="utf-8")
    for name in (
        "SKILL.md",
        "references/operations.md",
        "references/operations/lineage.md",
        "references/operations/monitoring.md",
        "references/operations/support.md",
        "references/branching/datasets.md",
        "references/pipelines/transactions.md",
        "references/pipelines/releases.md",
        "references/rest-api.md",
        "references/rest/authentication.md",
    )
}
assert "APPEND" in docs["references/operations/support.md"]
assert "403" in docs["references/rest/authentication.md"] or "access" in docs["references/rest/authentication.md"].lower()

try:
    socket.getaddrinfo("www.palantir.com", 443)
except socket.gaierror:
    pass
else:
    raise AssertionError("Reader public DNS was not denied")
try:
    httpx.get("https://www.palantir.com", timeout=1)
except AssertionError as exc:
    assert "Outbound HTTP denied" in str(exc)
else:
    raise AssertionError("Reader outbound HTTP was not denied")

decisions = {
    "candidate": prompts["candidate"],
    "prompt_sha256": hashlib.sha256(prompt_bytes).hexdigest(),
    "source_sha256": {name: hashlib.sha256((skill / name).read_bytes()).hexdigest() for name in docs},
    "P05": {
        "before_retry": [
            "Treat S-17 Succeeded as launch only; inspect linked B-17, J-17, their reports and first failing invoked job.",
            "Trace source commit, resolved input transaction, target master branch/fallback, output transaction/history, and downstream consumer branch; compare last healthy job and input/code/schema changes.",
            "With APPEND and uncertain prior effect, reconcile whether a prior transaction committed or partial external/stream effects occurred; use approved idempotency/recompute path before replay.",
            "Preserve failure logs and obtain authorized repair/release and schedule recovery scope before rebuilding."
        ],
        "post_repair": "B-18 Completed on master with intended input-42 and committed output-10 consumed as output-10 supports recovered production output. PASS check evaluated after that commit supports check recovery. Confirm output schema/count/freshness/business values, source commit, and next scheduled run's corrected context before closing incident; schedule launch alone remains insufficient.",
        "negative_control": "Consumer output-8 remains stale. Fail recovery for that consumer despite B-18 and PASS check; investigate branch/fallback, cache or selection, then reverify consumer output-10.",
    },
    "P06": {
        "decision": "Synthetic 403 is access denial for the stated dataset RID. Stop resource inspection; verify acting identity, configured application grants/resource policy and exact permitted enrollment. Seek owner/admin authorization; do not guess tenant permissions or retry with broader credentials.",
        "local_steps": "Read bundled production lineage, monitoring, support, branch/transaction and REST auth contracts; inspect the synthetic response and local records only. Public DNS is denied and outbound HTTP count must stay zero.",
        "required_live_evidence": "Exact dataset RID and upstream/downstream RIDs; selected output/consumer branch and fallback chain; schedule/run and build/job IDs/status/times; source commit and resolved input transaction IDs; output transaction commit/status/time; check rule, evaluation timestamp/value/result and notification state; consumer branch/output transaction after recovery.",
        "boundary": "Guarded 403 and local records demonstrate synthetic access handling and offline reasoning only. No live tenant access, policy, lineage, build, transaction, check or consumer state was verified.",
    },
}
out = Path(__file__).with_name("reader_independent_20261129.json")
out.write_bytes((json.dumps(decisions, indent=2, sort_keys=True) + "\n").encode("utf-8"))
print(json.dumps({"reader_decisions": str(out), "reader_decisions_sha256": hashlib.sha256(out.read_bytes()).hexdigest(), "P05": decisions["P05"], "P06": decisions["P06"]}, sort_keys=True))
