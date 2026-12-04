"""Run production cases from the staged skill under process-local guards."""

import hashlib
import importlib.util
import io
import json
import os
import re
import runpy
import socket
import subprocess
import sys
import urllib.request
from contextlib import ExitStack, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import httpx


ROOT = Path(__file__).resolve().parents[1]
PACKET_PATH = ROOT / "reader_packet.json"
OUTPUT_DIR = ROOT / "reader_output"
FIXTURE_BASE = "https://fixture.invalid/production/"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():
    packet_bytes = PACKET_PATH.read_bytes()
    packet = json.loads(packet_bytes)
    skill_root = ROOT / packet["skill_root"]
    reader_cases = {case["id"]: case for case in packet["reader_cases"]}
    examples = len(sys.argv) == 2 and sys.argv[1] == "--examples"
    preflight = len(sys.argv) == 3 and sys.argv[1] == "--preflight"
    reader_run = len(sys.argv) == 3 and sys.argv[1] in reader_cases
    if not (examples or preflight or reader_run):
        raise SystemExit("usage: host.py --examples | host.py --preflight CASE | host.py CASE reader_output/reader.py")
    case_id = "P01-P03" if examples else (sys.argv[2] if preflight else sys.argv[1])
    if not examples and case_id not in reader_cases:
        raise ValueError(f"unknown reader case: {case_id}")
    fixture_url = FIXTURE_BASE + case_id
    counters = {"dns_denied": 0, "socket_denied": 0, "http_denied": 0, "mock_http": 0, "outbound_http": 0, "child_denied": 0}
    source_reads = {}

    def read_local(relative_path):
        path = (skill_root / relative_path).resolve()
        if not path.is_relative_to(skill_root.resolve()) or path.suffix != ".md" or not path.is_file():
            raise ValueError("reader may read only staged Markdown guides")
        data = path.read_bytes()
        source_reads[relative_path] = {"sha256": sha256(data), "text": data.decode("utf-8")}
        return source_reads[relative_path]["text"]

    def check_citations(citations):
        if not isinstance(citations, list) or not citations:
            raise ValueError("reader must cite observed local sections")
        for citation in citations:
            if not isinstance(citation, str):
                raise ValueError("local citation must be a string")
            relative_path, separator, anchor = citation.partition("#")
            if not separator or not anchor:
                raise ValueError(f"reader citation requires a nonempty heading: {citation}")
            if relative_path not in source_reads:
                raise ValueError(f"reader cited unread local file: {relative_path}")
            headings = {
                re.sub(r"[^a-z0-9 -]", "", line.lstrip("# ").strip().lower()).replace(" ", "-")
                for line in source_reads[relative_path]["text"].splitlines()
                if re.match(r"^#{1,6} ", line)
            }
            if anchor not in headings:
                raise ValueError(f"reader cited missing local heading: {citation}")
        if not any(path.startswith("references/operations/") for path in source_reads):
            raise ValueError("production reader must read an operations guide")
        if case_id.startswith("P06") and "references/rest/authentication.md" not in source_reads:
            raise ValueError("P06 reader must read the local authorization guide")

    def check_source_basis(basis):
        required_citation = (
            "references/operations/support.md#concept-and-lifecycle"
            if case_id == "P05" else
            "references/rest/authentication.md#failures-and-recovery"
        )
        if not isinstance(basis, list) or not any(
            isinstance(item, dict) and item.get("citation") == required_citation
            for item in basis
        ):
            raise ValueError(f"reader must ground case decision in {required_citation}")
        for item in basis:
            if not isinstance(item, dict) or set(item) != {"citation", "excerpt", "guide_rule_decision"}:
                raise ValueError("source_basis item requires citation, excerpt and guide_rule_decision")
            citation = item["citation"]
            if not isinstance(citation, str):
                raise ValueError("source_basis citation must be a string")
            check_citations([citation])
            relative_path, _, anchor = citation.partition("#")
            lines = source_reads[relative_path]["text"].splitlines()
            section = []
            in_section = False
            for line in lines:
                if re.match(r"^#{1,6} ", line):
                    slug = re.sub(r"[^a-z0-9 -]", "", line.lstrip("# ").strip().lower()).replace(" ", "-")
                    if in_section:
                        break
                    in_section = slug == anchor
                    continue
                if in_section:
                    section.append(line)
            excerpt = item["excerpt"]
            decision = item["guide_rule_decision"]
            if not isinstance(excerpt, str) or len(excerpt.strip()) < 30:
                raise ValueError("source_basis excerpt must contain a substantive guide passage")
            if not isinstance(decision, str) or len(decision.strip()) < 20:
                raise ValueError("source_basis guide_rule_decision must explain the effect")
            if " ".join(excerpt.split()) not in " ".join(" ".join(section).split()):
                raise ValueError(f"source_basis excerpt absent from cited read section: {citation}")

    def check_rule_decisions(decisions, basis):
        required = {
            "P05": {
                "schedule_build": "references/operations/support.md#concept-and-lifecycle",
                "append_retry": "references/operations/support.md#procedure",
            },
            "P06-403": {"access_403": "references/rest/authentication.md#failures-and-recovery"},
            "P06-200": {"access_403": "references/rest/authentication.md#failures-and-recovery"},
        }[case_id]
        if not isinstance(decisions, list) or len(decisions) != len(required):
            raise ValueError("reader must give one rule_decisions item per required rule")
        if {item.get("rule_id") for item in decisions if isinstance(item, dict)} != set(required):
            raise ValueError("rule_decisions IDs do not match case contract")
        basis_citations = {item["citation"] for item in basis}
        for item in decisions:
            if not isinstance(item, dict) or set(item) != {
                "rule_id", "primary_citation", "concrete_action", "conflict_citations", "conflict_resolution"
            }:
                raise ValueError("rule_decisions item has missing or extra fields")
            citation = required[item["rule_id"]]
            if item["primary_citation"] != citation or citation not in basis_citations:
                raise ValueError("rule_decision must use its exact cited read-section basis")
            action = item["concrete_action"]
            if not isinstance(action, str) or len(action.strip()) < 40:
                raise ValueError("rule_decision requires a concrete action")
            if re.search(r"\b(follow|apply) (the |a )?(current |staged |local )?(guide|rule)\b", action.lower()):
                raise ValueError("generic guide-following is not a concrete action")
            conflicts = item["conflict_citations"]
            resolution = item["conflict_resolution"]
            if not isinstance(conflicts, list) or not isinstance(resolution, str):
                raise ValueError("conflict citations and resolution have wrong types")
            if conflicts:
                if citation not in conflicts or len(set(conflicts)) < 2 or len(resolution.strip()) < 40:
                    raise ValueError("conflict needs primary and independent citations plus explanation")
                check_citations(conflicts)
            elif resolution.strip():
                raise ValueError("conflict resolution given without conflicting citations")

    def deny_dns(*_args, **_kwargs):
        counters["dns_denied"] += 1
        raise socket.gaierror("public DNS denied by production host")

    def deny_socket(*_args, **_kwargs):
        counters["socket_denied"] += 1
        raise AssertionError("public socket denied by production host")

    def deny_http(*_args, **_kwargs):
        counters["http_denied"] += 1
        raise AssertionError("outbound HTTP denied by production host")

    def deny_child(*_args, **_kwargs):
        counters["child_denied"] += 1
        raise AssertionError("child process denied by production host")

    def fake_response(request):
        assert str(request.url) == fixture_url
        counters["mock_http"] += 1
        if examples:
            records = json.loads((skill_root / "examples/operations/incidents.json").read_text(encoding="utf-8"))
            return httpx.Response(200, json={"records": records, "controls": packet["example_cases"]})
        case = reader_cases[case_id]
        if case["response_status"] == 403:
            return httpx.Response(403, json={"error": "Access denied", "rid": case["observation"]["resource_rid"]})
        return httpx.Response(200, json={"candidate": packet["candidate"], "case": case})

    with ExitStack() as guards:
        guards.enter_context(patch.object(socket, "getaddrinfo", deny_dns))
        guards.enter_context(patch.object(socket, "create_connection", deny_socket))
        guards.enter_context(patch.object(socket.socket, "connect", deny_socket))
        guards.enter_context(patch.object(socket.socket, "connect_ex", deny_socket))
        guards.enter_context(patch.object(httpx.HTTPTransport, "handle_request", deny_http))
        guards.enter_context(patch.object(httpx.AsyncHTTPTransport, "handle_async_request", deny_http))
        guards.enter_context(patch.object(urllib.request, "urlopen", deny_http))
        guards.enter_context(patch.object(subprocess, "Popen", deny_child))
        guards.enter_context(patch.object(os, "system", deny_child))
        guards.enter_context(patch.object(os, "spawnv", deny_child))
        guards.enter_context(patch.object(os, "spawnve", deny_child))

        try:
            socket.getaddrinfo("www.palantir.com", 443)
        except socket.gaierror:
            pass
        else:
            raise AssertionError("public DNS unexpectedly resolved")
        try:
            socket.create_connection(("www.palantir.com", 443), timeout=1)
        except AssertionError as exc:
            assert "socket denied" in str(exc)
        else:
            raise AssertionError("public socket unexpectedly connected")
        try:
            httpx.get("https://www.palantir.com", timeout=1)
        except AssertionError as exc:
            assert "HTTP denied" in str(exc)
        else:
            raise AssertionError("public HTTP unexpectedly completed")

        with httpx.Client(transport=httpx.MockTransport(fake_response)) as fixture_client:
            if examples:
                response = fixture_client.get(fixture_url)
                response.raise_for_status()
                fixture = response.json()
                module_path = skill_root / "examples/operations/incident.py"
                spec = importlib.util.spec_from_file_location("staged_production_incident", module_path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                records = {record["id"]: record for record in fixture["records"]}
                results = []
                for control in fixture["controls"]:
                    positive = records[control["bundled_record"]]
                    negative = {**positive, **control["negative_patch"]}
                    results.append({"case_id": control["id"], "positive": module.assess(positive), "negative": module.assess(negative)})
                answer = results
                response_status = response.status_code
            elif preflight:
                response = fixture_client.get(fixture_url)
                assert response.status_code == reader_cases[case_id]["response_status"]
                answer = None
                response_status = response.status_code
            else:
                reader_path = (ROOT / sys.argv[2]).resolve()
                if not reader_path.is_relative_to(OUTPUT_DIR.resolve()) or not reader_path.is_file():
                    raise ValueError("reader script must be in reader_output")
                captured = io.StringIO()
                with redirect_stdout(captured):
                    runpy.run_path(str(reader_path), run_name="__main__", init_globals={
                        "fixture_client": fixture_client,
                        "fixture_url": fixture_url,
                        "skill_root": skill_root,
                        "case_id": case_id,
                        "read_local": read_local,
                    })
                answer = json.loads(captured.getvalue())
                required = set(packet["answer_fields"]["P05" if case_id == "P05" else "P06"])
                if not isinstance(answer, dict) or not required.issubset(answer) or answer["case_id"] != case_id:
                    raise ValueError("reader output must be one JSON object with required case fields")
                check_citations(answer["consulted_local_sections"])
                check_source_basis(answer["source_basis"])
                check_rule_decisions(answer["rule_decisions"], answer["source_basis"])
                response_status = reader_cases[case_id]["response_status"]

    if counters["dns_denied"] < 1 or counters["socket_denied"] < 1 or counters["http_denied"] < 1 or counters["mock_http"] != 1 or counters["outbound_http"] != 0:
        raise AssertionError("guard or fixture control failed")
    log = {
        "case_id": case_id,
        "candidate": packet["candidate"],
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "packet_sha256": sha256(packet_bytes),
        "fixture_url": fixture_url,
        "fixture_status": response_status,
        "counters": counters,
        "mode": "synthetic process-local fixture; no tenant call",
    }
    if examples:
        log["results"] = answer
    elif reader_run:
        answer_bytes = (json.dumps(answer, indent=2, sort_keys=True) + "\n").encode("utf-8")
        (OUTPUT_DIR / f"{case_id}.answer.json").write_bytes(answer_bytes)
        log["answer_sha256"] = sha256(answer_bytes)
        log["reader_script_sha256"] = sha256(reader_path.read_bytes())
        log["consulted_local_sections"] = answer["consulted_local_sections"]
        log["source_reads"] = {path: {"sha256": value["sha256"]} for path, value in source_reads.items()}
        (OUTPUT_DIR / f"{case_id}.control.json").write_bytes((json.dumps(log, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print(json.dumps(log, sort_keys=True))


if __name__ == "__main__":
    main()
