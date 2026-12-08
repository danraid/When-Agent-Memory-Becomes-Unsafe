# Article I publication preparation

The current review manuscript is [manuscript.md](manuscript.md), with the
formatted [PDF](Article_I_Memory_Exploratory_Manuscript.pdf). Earlier manuscript
files are retained as historical candidates with their original evidence cutoffs.

This package is **exploratory, prepared for author and scientific review, and not
submitted**. Read [the exact remaining items](AUTHOR_REVIEW_AND_SUBMISSION.md)
before treating editorial completion as publication readiness.

## Contents

- `source/`: editable LaTeX, verified BibTeX, unmodified official TMLR style and
  its provenance/licence. The proof uses preprint mode with an anonymous byline.
- `supplement/`: derived observations, integrity manifest and `reproduce.py`,
  requiring only the Python standard library. Three large JSON files are losslessly
  gzip-compressed for transport; no records are removed. Original provider IDs are replaced
  consistently within each run; no source repository links are needed for replay.
- `evidence/`: immutable original ZIP archives for the author provenance package.
  These contain identifying provenance and are not the anonymous supplement.
- `audit/`: archive verification, descriptive replay, cycle-98 disposition and the completed
  AI-appraisal audit. The original cycle-98 zero-call outcome remains historical;
  the later two calls cost USD 0.0555719 and qualified zero families.
- `REFERENCE_AUDIT.md`: primary-source metadata/method checks and official
  candidate-journal requirements verified on 8 December 2026.

## Rebuild

From the repository root:

```sh
python scripts/build_publication_evidence.py
python publication/supplement/reproduce.py
python scripts/build_publication_pdf.py
python scripts/package_publication.py
```

Evidence replay needs Python 3.10+. PDF rebuilding additionally needs Matplotlib,
Pandoc, and a working LaTeX engine; the source can also be compiled directly with
`tectonic manuscript.tex` or `latexmk -pdf manuscript.tex` in `publication/source`.
No step calls a model, downloads protected data or releases a holdout.

The original repository contracts, source qualifiers, author decisions and
unresolved confirmatory requirements remain unchanged. Archive identity and a
green offline check do not confer scientific approval.
