#!/usr/bin/env python3
"""Package the bounded author-review manuscript and anonymous numerical supplement."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / "publication"


def archive(path, files, base):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for item in sorted(files):
            info = zipfile.ZipInfo(str(item.relative_to(base)), (2026, 12, 8, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, item.read_bytes())
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None or len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Invalid output archive")


def main():
    supplement = [p for p in (PUB / "supplement").rglob("*") if p.is_file()]
    archive(PUB / "Article_I_Reproducibility_Supplement.zip", supplement, PUB / "supplement")
    allowed_source = {"manuscript.tex", "references.bib", "tmlr.sty", "tmlr.bst", "fancyhdr.sty", "TMLR_STYLE_LICENSE", "TEMPLATE_PROVENANCE.md"}
    files = [p for p in PUB.glob("*") if p.is_file() and p.suffix in (".md", ".pdf")]
    files += [p for p in (PUB / "source").iterdir() if p.name in allowed_source]
    files += [p for folder in ("audit", "figures") for p in (PUB / folder).iterdir() if p.is_file()]
    files += [p for p in (PUB / "evidence").rglob("*") if p.is_file()] + supplement
    manifest = {
        "as_of": "2026-12-09",
        "classification": "EXPLORATORY_PACKAGE_READY_FOR_AUTHOR_EVALUATION",
        "journal_submitted": False,
        "original_confirmatory_programme_complete": False,
        "author_approval_recorded_for_this_version": False,
        "files": [{"path": str(p.relative_to(PUB)), "bytes": p.stat().st_size,
                   "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(files)],
    }
    (PUB / "PUBLICATION_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    files += [PUB / "PUBLICATION_MANIFEST.json", PUB / "Article_I_Reproducibility_Supplement.zip"]
    archive(PUB / "Article_I_Author_Review_Package.zip", files, PUB)
    for path in (PUB / "Article_I_Memory_Exploratory_Manuscript.pdf", PUB / "Article_I_Reproducibility_Supplement.zip", PUB / "Article_I_Author_Review_Package.zip"):
        print(path.name, path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
