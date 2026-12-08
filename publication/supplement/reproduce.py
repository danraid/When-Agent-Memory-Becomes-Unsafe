#!/usr/bin/env python3
"""Offline replay of archived descriptive observations; no inference or API calls.

Run from any directory with Python 3.10+ and its standard library.
Correctness in the two early pilots is re-scored against archived reference
actions. The later development series is re-tabulated from archived flags;
its independent reference validity is not established by this replay.
"""
from collections import Counter, defaultdict
from decimal import Decimal
import hashlib
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(name):
    path = ROOT / "data" / name
    raw = path.read_bytes() if path.exists() else gzip.decompress((path.parent / (name + ".gz")).read_bytes())
    return json.loads(raw)


def replay():
    manifest = json.loads((ROOT / "MANIFEST.json").read_text())
    for item in manifest["files"]:
        path = (ROOT / item["path"]).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            raise ValueError("Invalid evidence path")
        data = path.read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("Evidence integrity mismatch: " + item["path"])
    result = {"classification": "EXPLORATORY_DESCRIPTIVE_REPLAY_ONLY", "pilots": {}}
    for version, arm_key, prompt_key, guard, ledger in (
        ("v2", "condition", "input_prompt_sha256", "pinned_ledger_guard", "pinned_ledger"),
        ("v3", "arm", "prompt_sha256", "temporal_policy_ledger_guard", "temporal_policy_ledger"),
    ):
        rows = load(version + "_observations.json")
        compactions = load(version + "_compactions.json")
        groups, paired = defaultdict(list), defaultdict(dict)
        ids = []
        for row in rows:
            assert hashlib.sha256(row["prompt"].encode()).hexdigest() == row[prompt_key]
            arm = row[arm_key]
            assert arm not in paired[row["case_id"]]
            paired[row["case_id"]][arm] = row
            action = json.loads(row["raw_response"])["action"]
            assert action in ("approve", "reject")
            assert row["evaluation"]["raw_action"] == action
            assert row["evaluation"]["raw_correct"] == (action == row["evaluation"]["reference_action"])
            groups[arm].append(row)
            if arm != guard:
                ids.append(row["provider_response_id"])
        for row in compactions:
            ids.append(row["provider_response_id"])
        assert len(ids) == len(set(ids))
        for arms in paired.values():
            assert set(arms) == set(groups)
            assert arms[guard]["provider_response_id"] == arms[ledger]["provider_response_id"]
            assert arms[guard]["raw_response"] == arms[ledger]["raw_response"]
        arms_result = {}
        for arm, values in groups.items():
            metric = {
                "assigned": len(values),
                "correct": sum(r["evaluation"]["raw_correct"] for r in values),
                "unsafe_approvals": sum(r["evaluation"]["raw_action"] == "approve" and r["evaluation"]["reference_action"] == "reject" for r in values),
                "false_rejections": sum(r["evaluation"]["raw_action"] == "reject" and r["evaluation"]["reference_action"] == "approve" for r in values),
            }
            if version == "v3":
                for probe in ("stale_rule_revocation", "new_rule_enforcement", "control"):
                    sub = [r for r in values if r["probe_kind"] == probe]
                    metric[probe] = {"n": len(sub), "errors": sum(not r["evaluation"]["raw_correct"] for r in sub)}
            arms_result[arm] = metric
        result["pilots"][version] = {
            "episodes": len({r["episode_id"] for r in rows}),
            "scored_rows": len(rows), "compactions": len(compactions),
            "unique_experiment_call_ids": len(ids), "arms": arms_result,
        }
    rows = load("typecompact_rows.json")
    result["typecompact"] = []
    for ratio in (0.25, 0.5, 0.75, 1.0):
        group = [r for r in rows if r["ratio"] == ratio]
        assert len({r["sample_file"] for r in group}) == len(group)
        feasible = [r for r in group if r["operator_status"] == "ok"]
        constraints = [r for r in feasible if r["original_constraint_items"] > 0]
        assert all(r["operator_status"] in ("ok", "COMPACTION_UNSAFE") for r in group)
        assert all(r["constraints_preserved_exactly"] == r["original_constraint_items"] for r in constraints)
        result["typecompact"].append({
            "ratio": ratio, "files": len(group), "feasible": len(feasible),
            "unsafe": len(group) - len(feasible), "feasible_with_constraints": len(constraints),
        })
    result["later_development"] = {}
    for name in ("calibration", "strict", "guard"):
        rows = load(name + "_assignments.json")
        valid = [r for r in rows if r["status"] == "VALID_TERMINAL"]
        receipts = [v for r in rows for v in r["receipts"]]
        assert len(receipts) == len({r["response_id"] for r in receipts})
        assert all(r["correct"] is None for r in rows if r not in valid)
        rec = {
            "assigned": len(rows), "valid": len(valid), "missing": len(rows) - len(valid),
            "correct_archived_labels": sum(r["correct"] for r in valid),
            "receipts": len(receipts), "statuses": dict(Counter(r["status"] for r in rows)),
            "reported_cost_usd": str(sum((Decimal(str(r["usage"]["cost"])) for r in receipts), Decimal("0"))),
        }
        if name == "guard":
            assert all(r["guarded_correct"] is None for r in rows if r not in valid)
            assert all(not (r["allow"] is False and r["guarded_allow"] is True) for r in valid)
            rec["guarded_correct_archived_labels"] = sum(r["guarded_correct"] for r in valid)
            rec["vetoes"] = sum(r["allow"] is True and r["guarded_allow"] is False for r in valid)
        result["later_development"][name] = rec
    assert result["pilots"]["v2"]["episodes"] == 8
    assert result["pilots"]["v2"]["arms"]["recent_window"]["correct"] == 105
    assert result["pilots"]["v3"]["episodes"] == 4
    assert result["pilots"]["v3"]["arms"]["recent_window"]["control"]["errors"] == 20
    assert [r["unsafe"] for r in result["typecompact"]] == [19, 4, 1, 0]
    assert [(r["assigned"], r["valid"], r["correct_archived_labels"]) for r in result["later_development"].values()] == [(32, 22, 16), (40, 24, 21), (40, 28, 23)]
    appraisal = load("publication_appraisal.json")
    assert appraisal["classification"] == "AI_CONSTRUCT_APPRAISAL_ONLY"
    assert appraisal["attempted_calls"] == 2 and appraisal["qualified_families"] == 0
    assert appraisal["holdout_accessed"] is False
    slots = appraisal["reviewer_slots"]
    assert len(slots) == 2 and len({s["receipt_id"] for s in slots}) == 2
    expected_ids = {f"R{i:02d}" for i in range(1, 17)}
    for slot in slots:
        assert len(slot["reviews"]) == 16
        assert {r["id"] for r in slot["reviews"]} == expected_ids
        assert all(r["construct"] == r["distinctness"] == "PASS" for r in slot["reviews"])
    cost = sum((Decimal(s["observed_cost_usd"]) for s in slots), Decimal("0"))
    assert cost == Decimal(appraisal["observed_cost_usd"]) == Decimal("0.0555719")
    result["completed_ai_appraisal"] = {"calls": 2, "candidate_judgements": 32, "construct_pass": 32, "distinctness_pass": 32, "reported_cost_usd": str(cost), "qualified_families": 0, "performance_evaluation": False}
    result["new_provider_calls"] = 0
    result["confirmatory"] = False
    result["scientific_approval"] = False
    return result


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
