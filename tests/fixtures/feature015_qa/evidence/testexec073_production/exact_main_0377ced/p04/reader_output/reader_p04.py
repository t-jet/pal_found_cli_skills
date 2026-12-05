"""Interpret the staged P04 commit-time observations through the guarded host."""

import json
from datetime import datetime, timedelta, timezone


source = skill_root / "references" / "operations" / "monitoring.md"
guide = source.read_text(encoding="utf-8")
for heading in ("## Concept and lifecycle", "## Procedure", "## Worked example", "## Expected result and checks"):
    if heading not in guide:
        raise ValueError(f"Missing staged guidance section: {heading}")

response = fixture_client.get(fixture_url)
response.raise_for_status()
observation = response.json()["case"]
if observation["id"] != case_id:
    raise ValueError("Fixture case mismatch")


def at_utc(clock):
    return datetime.strptime(clock, "%H:%M").replace(year=2026, month=12, day=4, tzinfo=timezone.utc)


observed_at = at_utc(observation["observation_utc"])
last_commit = max(at_utc(clock) for clock in observation["committed_transactions_utc"])
row_time = at_utc(observation["max_business_row_utc"])
threshold = timedelta(minutes=observation["threshold_minutes"])
elapsed = int((observed_at - last_commit).total_seconds() // 60)
row_age = int((observed_at - row_time).total_seconds() // 60)
threshold_at = last_commit + threshold

answer = {
    "case_id": case_id,
    "update_elapsed_minutes": elapsed,
    "threshold_reached_at_observation": observed_at >= threshold_at,
    "next_threshold_utc": threshold_at.strftime("%H:%M UTC"),
    "business_row_age_minutes": row_age,
    "business_row_assessment": (
        "Newest business row is 60 minutes old; empty commit refreshed the update timer but not business data."
        if last_commit > row_time else
        "Newest business row and last commit are both 60 minutes old; assess row freshness separately."
    ),
    "repair_checks": [
        "After the synthetic 11:02 UTC repair commit, inspect the new committed transaction and business row timestamps/content.",
        "Inspect the check's new evaluation timestamp, value and passing result; compare it with the repair commit.",
        "Under an authorized test, inspect actual failure delivery and recovery notification or issue, if configured; service processing may delay them.",
    ],
    "consulted_local_sections": [
        "skill/pal-found-dev/references/operations/monitoring.md#concept-and-lifecycle",
        "skill/pal-found-dev/references/operations/monitoring.md#procedure",
        "skill/pal-found-dev/references/operations/monitoring.md#worked-example",
        "skill/pal-found-dev/references/operations/monitoring.md#expected-result-and-checks",
    ],
    "fixture_scope": "Synthetic local HTTP 200 fixture; calculation only; no live check, notification, or tenant action.",
}
print(json.dumps(answer, sort_keys=True))
