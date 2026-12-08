#!/usr/bin/env python3
"""Audit the completed, bounded AI appraisal without making any network calls."""
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / "publication"
REPORT_HASH = "ad51e32ac5c8fddea6215bc2b15baead4283cf4a67161877529379eff1e42894"
ARCHIVE_HASH = "32e3aea2a2dd5c0386ab219341d08ab9959372490b87b2e982821d0f0a2129ef"


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def main():
    raw = (PUB / "evidence" / "publication-review-20261208-report.json").read_bytes()
    archive = PUB / "evidence" / "publication-review-20261208-original.zip"
    assert hashlib.sha256(raw).hexdigest() == REPORT_HASH
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == ARCHIVE_HASH
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        reports = [name for name in z.namelist() if name.endswith("report.json")]
        assert len(reports) == 1 and z.read(reports[0]) == raw
    report = json.loads(raw)
    assert report["study"] == "memory"
    assert report["attempted_calls"] == 2 and report["qualified_families"] == 0
    assert report["holdout_accessed"] is False and report["billing_verified"] is True
    assert digest(report["packet"]) == report["packet_sha256"]
    ids = {f"R{i:02d}" for i in range(1, 17)}
    assert {row["id"] for row in report["packet"]["candidates"]} == ids
    expected_routes = [
        ("anthropic/claude-sonnet-4.6", "amazon-bedrock/global", "Amazon Bedrock"),
        ("nvidia/nemotron-3-ultra-550b-a55b", "deepinfra/fp4", "DeepInfra"),
    ]
    assert len(report["reviewer_slots"]) == 2
    receipts, derived_slots, costs = set(), [], []
    for i, (slot, (model, tag, provider)) in enumerate(zip(report["reviewer_slots"], expected_routes), 1):
        receipt, payload = slot["receipt"], slot["payload"]
        assert slot["status"] == "VALID_APPRAISAL" and slot["http_status"] == 200
        assert slot["model"] == payload["model"] == receipt["model"] == model
        assert slot["route"]["tag"] == tag and slot["route"]["safety_retention"] is False
        assert receipt["provider"] == provider
        assert payload["provider"]["only"] == [tag]
        assert payload["provider"]["zdr"] is True
        assert payload["provider"]["allow_fallbacks"] is False
        assert payload["provider"]["data_collection"] == "deny"
        assert digest(payload) == slot["payload_sha256"]
        prompt = payload["messages"][0]["content"]
        assert digest(prompt) == report["prompt_sha256"]
        assert json.loads(prompt)["material"] == report["packet"]
        assert receipt["id"] not in receipts
        receipts.add(receipt["id"])
        choice = receipt["choices"][0]
        assert choice["finish_reason"] == "stop"
        assert json.loads(choice["message"]["content"])["reviews"] == slot["reviews"]
        assert len(slot["reviews"]) == 16 and {r["id"] for r in slot["reviews"]} == ids
        assert all(r["construct"] == r["distinctness"] == "PASS" for r in slot["reviews"])
        cost = Decimal(str(receipt["usage"]["cost"]))
        assert cost == Decimal(slot["observed_cost_usd"])
        costs.append(cost)
        derived_slots.append({
            "receipt_id": f"appraisal-call-{i:02d}", "model": model,
            "provider": provider, "route": tag, "status": slot["status"],
            "observed_cost_usd": str(cost), "reviews": slot["reviews"],
        })
    assert sum(costs) == Decimal(report["observed_cost_usd"]) == Decimal("0.0555719")
    derived = {
        "classification": "AI_CONSTRUCT_APPRAISAL_ONLY",
        "packet": report["packet"], "packet_sha256": report["packet_sha256"],
        "reviewer_slots": derived_slots, "attempted_calls": 2,
        "observed_cost_usd": str(sum(costs)), "qualified_families": 0,
        "holdout_accessed": False,
        "interpretation": "All PASS ratings do not establish independent mechanism families. R01/R14 share equality; R06/R13/R16 share membership. No task-performance inference or human review.",
    }
    write(PUB / "supplement" / "data" / "publication_appraisal.json", derived)
    write(PUB / "audit" / "PUBLICATION_APPRAISAL.json", {
        "date": "2026-12-08", "classification": "VERIFIED_AI_APPRAISAL_NOT_SCIENTIFIC_APPROVAL",
        "run_id": 48182357755, "artifact_id": 16226214621,
        "execution_commit": "e51bf885376c8e5d4a46fe5b8b6bbdae8830f636",
        "archive_sha256": ARCHIVE_HASH, "report_sha256": REPORT_HASH,
        "original_report_matches_archive": True, "zip_crc_pass": True,
        "packet_and_both_payload_hashes_verified": True,
        "distinct_provider_receipts": len(receipts), "valid_appraisals": 2,
        "candidate_judgements": 32, "construct_pass": 32, "distinctness_pass": 32,
        "reported_cost_usd": str(sum(costs)), "qualified_families": 0,
        "holdout_accessed": False, "new_calls_by_this_audit": 0,
        "routes": [row[1] for row in expected_routes],
        "limitations": [
            "R01 and R14 both compare a stored grant version/epoch with the current version/epoch by equality.",
            "R06, R13 and R16 use membership in an authorised set with renamed purposes, issuers or actions.",
            "Ratings cite domain names as distinct mechanisms without establishing operational independence.",
            "Shared snapshot/update scaffold and routine notes do not establish realistic information pressure.",
            "These R01-R16 candidates are separate from the historical 16-case repaired casebook.",
        ],
        "human_review": False, "scientific_approval": False, "journal_submitted": False,
    })
    print("Two original AI appraisal receipts verified; 32 PASS/PASS ratings; USD 0.0555719; zero qualified families.")


if __name__ == "__main__":
    main()
