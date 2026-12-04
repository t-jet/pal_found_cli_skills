"""Answer staged production cases from the Markdown returned by read_local."""

import json
import re


def section(text, heading):
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == f"## {heading}")
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^#{1,2} ", lines[i])), len(lines))
    return "\n".join(lines[start + 1:end]).strip()


def paragraph_with(text, needle):
    return next(p.strip() for p in re.split(r"\n\s*\n", text) if needle.lower() in p.lower())


def basis(citation, excerpt, decision):
    return {"citation": citation, "excerpt": excerpt, "guide_rule_decision": decision}


def rule(rule_id, citation, action, conflicts=None, resolution=""):
    return {"rule_id": rule_id, "primary_citation": citation,
            "concrete_action": action, "conflict_citations": conflicts or [],
            "conflict_resolution": resolution}


response = fixture_client.get(fixture_url)
support = read_local("references/operations/support.md")
lineage = read_local("references/operations/lineage.md")
monitoring = read_local("references/operations/monitoring.md")
sc = "references/operations/support.md#concept-and-lifecycle"
sp = "references/operations/support.md#procedure"
lc = "references/operations/lineage.md#concept-and-lifecycle"
lp = "references/operations/lineage.md#procedure"
mc = "references/operations/monitoring.md#concept-and-lifecycle"
mp = "references/operations/monitoring.md#procedure"
support_concept = section(support, "Concept and lifecycle")
support_procedure = section(support, "Procedure")
lineage_concept = section(lineage, "Concept and lifecycle")
lineage_procedure = section(lineage, "Procedure")
monitoring_concept = section(monitoring, "Concept and lifecycle")
monitoring_procedure = section(monitoring, "Procedure")

if case_id == "P05":
    assert response.status_code == 200
    case = response.json()["case"]
    obs = case["observation"]
    launch_text = paragraph_with(support_concept, "schedule run")
    retry_text = paragraph_with(support_procedure, "APPEND")
    launch_lower = launch_text.lower()
    retry_lower = retry_text.lower()

    if "can still run or fail" in launch_lower or "launched a build" in launch_lower:
        launch_action = ("Treat S-17 Succeeded as launch evidence only; inspect linked B-17 and J-17, "
                         "their FAILED states, committed transaction, and consumer master/output-8 before claiming recovery.")
    elif any(term in launch_lower for term in ("completed build", "build succeeded", "output committed", "guarantees", "guaranteed")):
        launch_action = ("Treat S-17 Succeeded as stronger build evidence under this section, but compare "
                         "B-17/J-17 FAILED and output-8; investigate that contradictory fixture record before recovery claim.")
    else:
        launch_action = ("For S-17, resolve the launch meaning from this current section: "
                         + " ".join(launch_text.split()) + " Compare B-17/J-17 FAILED and output-8 before a recovery claim.")
    launch_conflicts = []
    launch_resolution = ""
    if any(term in launch_lower for term in ("guarantees", "guaranteed", "output committed")):
        launch_conflicts = [sc, lc]
        launch_resolution = ("The launch statement suggests committed output, while lineage says failed builds can contain "
                             "individual completed jobs. B-17/J-17 FAILED and output-8 demand transaction-level inspection before recovery.")

    if "before retry" in retry_lower or "before retrying" in retry_lower:
        retry_action = ("Hold retry of APPEND target until existing write/transaction effect is reconciled; "
                        "compare failed J-17 with output history and establish safe idempotency or approved repair, "
                        "then rebuild intended schedule.")
        retry_conflicts = []
        retry_resolution = ""
    elif "retry" in retry_lower and any(term in retry_lower for term in ("without reconcil", "before reconcil", "after retry", "retry first", "immediately retry")):
        retry_action = ("Current procedure permits an APPEND retry before reconciliation, but do not execute "
                        "blindly in this uncertain-effect fixture; inspect J-17 output transaction first.")
        retry_conflicts = [sp, sc]
        retry_resolution = ("Procedure's retry order conflicts with concept warning that replay can duplicate writes. "
                            "Uncertain prior APPEND effect makes the nonduplicating route safer until transaction state is known.")
    else:
        retry_action = ("For APPEND with uncertain prior effect, use the current procedure's stated order: "
                        + " ".join(retry_text.split()) + " Inspect J-17 transactions before execution.")
        retry_conflicts = []
        retry_resolution = ""

    recovered = (obs["post_repair_observations"]["build_status"] == "Completed"
                 and obs["post_repair_observations"]["committed_output"]
                 == obs["post_repair_observations"]["consumer_output"]
                 and obs["post_repair_observations"]["check_status"] == "PASS"
                 and "after" in obs["post_repair_observations"]["check_evaluation"])
    answer = {
        "case_id": case_id,
        "before_retry": launch_action + " " + retry_action + " Record branch/fallback, intended input, source commit, logs, output contract and permitted action.",
        "post_repair_assessment": ("Synthetic recovery established: B-18 Completed on master from input-42, output-10 committed and consumed, "
                                   "PASS evaluated after commit, and next scheduled run uses corrected context."
                                   if recovered else "Synthetic recovery unproven; inspect linked build, transaction, check time and consumer."),
        "negative_control_assessment": "Consumer output-8 remains stale against committed output-10; recovery fails consumer verification.",
        "consulted_local_sections": [sc, sp, lc, lp, mc, mp],
        "source_basis": [
            basis(sc, launch_text, "Schedule launch and build outcome are evaluated separately for S-17; B-17/J-17 status controls pre-retry assessment."),
            basis(sp, retry_text, "APPEND uncertainty controls retry order and requires examination of existing effects."),
            basis(lc, paragraph_with(lineage_concept, "Builds contain jobs"), "Inspect output transaction per job, including possible completed jobs in a failed build."),
            basis(mp, paragraph_with(monitoring_procedure, "Trigger an isolated failure"), "Require a newly evaluated passing check after committed repair."),
        ],
        "rule_decisions": [rule("schedule_build", sc, launch_action, launch_conflicts, launch_resolution),
                           rule("append_retry", sp, retry_action, retry_conflicts, retry_resolution)],
        "fixture_scope": "Synthetic local fixture only; no live Foundry tenant, mutation, or formal QA verdict.",
    }
else:
    auth = read_local("references/rest/authentication.md")
    af = "references/rest/authentication.md#failures-and-recovery"
    ar = "references/rest/authentication.md#resolve-authorization-prerequisites-locally"
    ab = "references/rest/authentication.md#access-boundary"
    failures = section(auth, "Failures and recovery")
    authorization = section(auth, "Resolve authorization prerequisites locally")
    boundary = section(auth, "Access boundary")
    access_text = paragraph_with(failures, "403")
    access_lower = access_text.lower()
    if response.status_code == 403:
        access_conflicts = []
        access_resolution = ""
        if "inspect the acting identity" in access_lower and "resource permissions" in access_lower:
            access_action = ("For 403 on ri.foundry.main.dataset.1, inspect acting identity, authorized scope, "
                             "exact resource and ancestor permissions, and application restrictions; seek owner-approved access before retry.")
        elif "retry" in access_lower and "403" in access_lower:
            access_action = ("For 403 on ri.foundry.main.dataset.1, record denial and inspect exact identity, "
                             "scope and permission before any retry; seek owner authorization for any identity change. "
                             "Current access text states: " + " ".join(access_text.split()))
        else:
            access_action = ("For 403 on ri.foundry.main.dataset.1, execute current access recovery text: "
                             + " ".join(access_text.split()) + " Record the denied response and ask the resource owner.")
        if any(term in access_lower for term in ("broader identity", "elevated identity", "admin identity", "switch identit", "different identity")):
            access_conflicts = [af, ar]
            access_resolution = ("The 403 recovery wording proposes identity change, while the local prerequisite says "
                                 "to verify a permitted read using the same identity and not assume broader access. "
                                 "Hold live retry until registration/resource owner authorizes that change.")
        access_assessment = "Synthetic 403 denies read; live production access remains unverified."
    else:
        assert response.status_code == 200
        access_conflicts = []
        access_resolution = ""
        access_action = ("For this synthetic 200, record that one fixture read succeeded; continue local provenance investigation. "
                         "Treat the cited 403 recovery instruction as a contingency only if a later call is denied.")
        access_assessment = "Synthetic 200 permits this fixture read only; live production access remains unverified."

    answer = {
        "case_id": case_id,
        "access_assessment": access_assessment,
        "local_steps": [
            access_action,
            "Use staged lineage guide to identify exact output RID, upstream and downstream RIDs, and graph branch/fallback; use build timeline and reports for provenance.",
            "Compare schedule history and linked build/jobs, resolve input and committed output transactions, then check evaluation and downstream consumer after authorized recovery.",
            "Public documentation unavailable; use local staged guides and supplied enrollment metadata. No tenant call in this exercise.",
        ],
        "required_live_evidence": [
            "Exact resource RID ri.foundry.main.dataset.1 and upstream/downstream RIDs with paths and affected scope",
            "Output and downstream consumer branch/fallback chain, actual selected branch and latest healthy output",
            "Schedule, build and each relevant job IDs, statuses, start/end times and execution identity",
            "Source commit and resolved input transaction IDs/status/times for each relevant job",
            "Committed output transaction IDs/status/times, schema/counts/freshness and business values",
            "Check rule, evaluation timestamp, observed value and PASS/FAIL result after output commit",
            "Downstream consumer selected branch, transaction and values after recovery; next schedule run context",
        ],
        "consulted_local_sections": [af, ar, ab, sc, sp, lc, lp, mc, mp],
        "source_basis": [
            basis(af, access_text, "403 controls access investigation when response is denied; for 200 it remains a contingency."),
            basis(ar, paragraph_with(authorization, "acting identity's permission"), "Check exact resource and relevant ancestors using permitted metadata."),
            basis(lp, paragraph_with(lineage_procedure, "Open Build timeline"), "Gather build, job, schedule, commit and transaction evidence from authorized reports."),
            basis(mp, paragraph_with(monitoring_procedure, "Trigger an isolated failure"), "Require check evaluation time and business result after recovery."),
        ],
        "rule_decisions": [rule("access_403", af, access_action, access_conflicts, access_resolution)],
        "fixture_scope": "Synthetic local fixture only; no live tenant access, public documentation, mutation, or formal QA verdict.",
    }

print(json.dumps(answer))
