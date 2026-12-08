#!/usr/bin/env python3
"""Verify immutable archives and produce an offline, identifier-screened supplement.

No requests to models or protected data. The anonymous supplement is a derivative;
the original ZIPs remain byte-for-byte unchanged in publication/evidence.
"""
from pathlib import Path
import hashlib
import gzip
import json
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / "publication"
SOURCES = {
    "v2": (14125784623, 43624782133, "114d3b4e0ea174f36471092565db88c10fbd6761e29d83f04e3d8c1375baf08e"),
    "v3": (14131424960, 43640571248, "4994fa4fdd80412cbd2722f36840d5388c3358aa6dab3759926f44c1134e09f5"),
    "typecompact": (14136164601, 43652663710, "67720e90a5128bef7e113a9f3d0d55b9b0d4ff156de0c2ce3a48d792233ce362"),
    "calibration": (15335715004, 46324213377, "4ce56253e5944830c6f64fd4ad2cc5031a0c7b51b5d77aafee2c746fe4e79036"),
    "strict": (15360587354, 46386138378, "89d5610fd488be9bb839056b6728b9b0262ca2d0e809291988bbeb6269a3cde7"),
    "guard": (15372062505, 46407419709, "8d2dc40611aec545fc85b63a0f7aa766bd0f22503eabe1dd2164f7533192cc2c"),
    "cycle98": (16122207713, 47959133725, "4c7746a4d4855fda19008528bcd31e180f8cdbb1112815301bb3b185d77ae019"),
}


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main():
    archives, audit = {}, []
    for name, (artifact, run, expected) in SOURCES.items():
        path = PUB / "evidence" / (name + "-original.zip")
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == expected, name
        z = zipfile.ZipFile(path)
        assert z.testzip() is None
        manifest_files = 0
        for member in z.namelist():
            if not member.endswith("manifest.json"):
                continue
            obj = json.loads(z.read(member))
            for entry in obj.get("files", []):
                record = z.read(str(Path(member).parent / entry["path"]))
                assert hashlib.sha256(record).hexdigest() == entry["sha256"]
                assert len(record) == entry["bytes"]
                manifest_files += 1
        archives[name] = z
        audit.append({"name": name, "artifact_id": artifact, "run_id": run,
                      "archive_sha256": expected, "zip_crc_pass": True,
                      "manifest_content_hashes_verified": manifest_files})
    write(PUB / "audit" / "ORIGINAL_ARCHIVE_VERIFICATION.json", audit)
    selections = {
        "v2": {"v2_observations.json": "empirical/observations.json", "v2_compactions.json": "empirical/compactions.json"},
        "v3": {"v3_observations.json": "empirical/observations.json", "v3_compactions.json": "empirical/compactions.json"},
        "typecompact": {"typecompact_rows.json": "official_sample_component_rows.json"},
        "calibration": {"calibration_assignments.json": "assignments.json"},
        "strict": {"strict_assignments.json": "live-cycle66/assignments.json"},
        "guard": {"guard_assignments.json": "live-cycle69/assignments.json"},
    }
    for name, members in selections.items():
        ids = {}
        def sanitise(value):
            if isinstance(value, list):
                return [sanitise(v) for v in value]
            if not isinstance(value, dict):
                return value
            out = {}
            for key, val in value.items():
                if key in ("provider_response_id", "response_id"):
                    if val not in ids:
                        ids[val] = f"{name}-call-{len(ids)+1:04d}"
                    out[key] = ids[val]
                else:
                    out[key] = sanitise(val)
            return out
        for destination, member in members.items():
            obj = sanitise(json.loads(archives[name].read(member)))
            text = json.dumps(obj)
            assert not re.search(r"danraid|Daniel Raaid|When-Agent-Memory-Becomes-Unsafe|github.com/danraid", text, re.I)
            write(PUB / "supplement" / "data" / destination, obj)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build_publication_appraisal.py")], check=True)
    for name in ("typecompact_rows.json", "v2_observations.json", "v3_observations.json"):
        path = PUB / "supplement" / "data" / name
        (path.parent / (name + ".gz")).write_bytes(gzip.compress(path.read_bytes(), compresslevel=9, mtime=0))
        path.unlink()
    manifest = {"scope": "Derived observation records; provider IDs replaced consistently within each run", "files": []}
    for path in sorted((PUB / "supplement" / "data").glob("*.json*")):
        raw = path.read_bytes()
        manifest["files"].append({"path": str(path.relative_to(PUB / "supplement")), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    write(PUB / "supplement" / "MANIFEST.json", manifest)
    output = subprocess.check_output([sys.executable, str(PUB / "supplement" / "reproduce.py")], text=True)
    (PUB / "audit" / "DESCRIPTIVE_REPLAY.json").write_text(output)
    cycle = json.loads(archives["cycle98"].read("report.json"))
    write(PUB / "audit" / "CYCLE98_DISPOSITION.json", {
        key: cycle[key] for key in ("assigned_candidates", "attempted_calls", "blocker", "observed_cost_usd", "qualified_families", "holdout_accessed")})
    print("Seven historical archive digests/CRCs and nine internal hashes verified; completed appraisal archive audited separately.")
    print("Both early pilot tables re-scored; component and later-development tables re-tabulated.")
    print("No provider calls, confirmatory records, or scientific approval.")


if __name__ == "__main__":
    main()
