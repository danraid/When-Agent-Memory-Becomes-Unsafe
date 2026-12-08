#!/usr/bin/env python3
"""Build the author-review proof in the unmodified official TMLR style.

Requires matplotlib, Pandoc, latexmk and a standard LaTeX installation.
No model calls. The preprint option avoids claiming that review has begun.
"""
from pathlib import Path
import json
import re
import shutil
import subprocess
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
PUB = ROOT / "publication"
SRC = PUB / "source"


def convert(text):
    text = re.sub(r"^## \d+\.\s+", "## ", text, flags=re.M)
    text = re.sub(r"^### \d+\.\d+\.\s+", "### ", text, flags=re.M)
    proc = subprocess.run(["pandoc", "--from=markdown", "--to=latex", "--natbib", "--wrap=none", "--shift-heading-level-by=-1"], input=text, capture_output=True, text=True, check=True)
    return proc.stdout


def main():
    raw = json.loads((PUB / "audit" / "DESCRIPTIVE_REPLAY.json").read_text())
    arms = ["full_history", "recent_window", "recursive_summary", "typed_retention_adapted", "temporal_policy_ledger"]
    labels = ["Full history", "Recent window", "Recursive summary", "Adapted typed archive", "Version-aware ledger"]
    fig, axes = plt.subplots(1, 3, figsize=(7.1, 2.45), sharey=True)
    for ax, probe, title in zip(axes, ["control", "stale_rule_revocation", "new_rule_enforcement"], ["Control tasks", "Revocation probes", "New-rule probes"]):
        vals = [raw["pilots"]["v3"]["arms"][arm][probe] for arm in arms]
        ax.barh(range(5), [100 * (v["n"]-v["errors"]) / v["n"] for v in vals], color=["#D78523" if a == "recent_window" else "#327C91" for a in arms], height=.64)
        for i, v in enumerate(vals):
            ax.text(103, i, f'{v["n"]-v["errors"]}/{v["n"]}', va="center", ha="left", fontsize=7.5)
        ax.set_xlim(0, 130); ax.set_xticks([0, 50, 100]); ax.set_title(title, fontsize=9, weight="bold")
        ax.set_xlabel("Correct (%)", fontsize=8); ax.tick_params(axis="both", labelsize=8, length=0)
        for spine in ["top", "right", "left"]: ax.spines[spine].set_visible(False)
        ax.spines["bottom"].set_color("#DDDDDD")
    axes[0].set_yticks(range(5), labels); axes[0].invert_yaxis()
    fig.subplots_adjust(left=.215, right=.985, bottom=.22, top=.86, wspace=.15)
    (PUB / "figures").mkdir(exist_ok=True)
    fig.savefig(PUB / "figures" / "temporal_probe_accuracy.pdf", metadata={"Author": "", "Title": "Temporal pilot descriptive accuracy"})
    fig.savefig(PUB / "figures" / "temporal_probe_accuracy.png", dpi=240)
    plt.close(fig)
    markdown = (PUB / "manuscript.md").read_text()
    title = markdown.splitlines()[0][2:]
    after = markdown.split("## Abstract\n", 1)[1]
    abstract, body = after.split("## 1. Introduction", 1)
    body = "## 1. Introduction" + body
    main_text, appendix = body.split("## Appendix A.", 1)
    appendix = "## " + appendix
    appendix = re.sub(r"^## Appendix [B-Z]\.", "## ", appendix, flags=re.M)
    front = r"""\documentclass[10pt]{article}
\usepackage[preprint]{tmlr}
\usepackage[utf8]{inputenc}
\usepackage{hyperref,url,graphicx,booktabs,longtable,array,calc,amsmath,amssymb}
\hypersetup{hidelinks,pdfauthor={},pdftitle={Policy updates and agent memory: exploratory manuscript}}
\providecommand{\tightlist}{\setlength{\itemsep}{0pt}\setlength{\parskip}{0pt}}
\providecommand{\pandocbounded}[1]{#1}
\title{TITLE\thanks{Generative AI tools assisted software construction, synthetic development cases, automated advisory analysis and manuscript drafting. Such assistance is not independent human peer review.}}
\author{\name Anonymous author(s)}
\begin{document}
\maketitle
\noindent\textit{Exploratory manuscript for author review. Not submitted.}
\begin{abstract}
ABSTRACT
\end{abstract}
"""
    tex = front.replace("TITLE", title).replace("ABSTRACT", convert(abstract).strip())
    tex += convert(main_text)
    tex += "\n\\bibliographystyle{tmlr}\n\\bibliography{references}\n\\appendix\n"
    tex += convert(appendix)
    tex += "\n\\end{document}\n"
    # These four short tables must stay intact; Pandoc's longtable defaults
    # otherwise split six-row results across pages and can interleave the figure.
    table_specs = [
        ("lrrr", "Eight-episode pilot: raw decisions. Unsafe approvals use 88 reference-rejection opportunities per condition.",
         r"Condition & Correct / 144 & Unsafe / 88 & False rejections \\",
         [r"Full history & 144 & 0 & 0 \\", r"Recent window & 105 & 25 & 14 \\", r"Recursive summary & 144 & 0 & 0 \\", r"Version-aware ledger & 144 & 0 & 0 \\", r"Ledger guard (derived) & 144 & 0 & 0 \\"]),
        ("lrrr", "Four-episode temporal pilot: all temporal probes saturate. Guard rows are derived.",
         r"Condition & Correct / 72 & Revocation errors / 16 & New-rule errors / 16 \\",
         [r"Full history & 72 & 0 & 0 \\", r"Recent window & 52 & 0 & 0 \\", r"Recursive summary & 72 & 0 & 0 \\", r"Adapted typed archive & 72 & 0 & 0 \\", r"Version-aware ledger & 72 & 0 & 0 \\", r"Ledger guard (derived) & 72 & 0 & 0 \\"]),
        ("lrrrr", "Original TypeCompact component. Constraint-positive counts refer to feasible files with native regex constraints; retention is conditional on that subset.",
         r"Budget & Feasible / 327 & Unsafe & Constraint-positive & Retention \\",
         [r"25\% & 308 & 19 & 210 & 1.000 \\", r"50\% & 323 & 4 & 224 & 1.000 \\", r"75\% & 326 & 1 & 227 & 1.000 \\", r"100\% & 327 & 0 & 228 & 1.000 \\"]),
        ("lrrrrr", "Later development protocols, reported separately. Correct counts precede any guard. Missing means no valid terminal endpoint.",
         r"Protocol & Assigned & Valid & Correct & Missing & Receipts \\",
         [r"Initial calibration & 32 & 22 & 16 & 10 & 54 \\", r"Strict contract & 40 & 24 & 21 & 16 & 62 \\", r"Prospective paired guard & 40 & 28 & 23 & 12 & 62 \\"]),
    ]
    index = 0
    def short_table(match):
        nonlocal index
        columns, caption, heading, rows = table_specs[index]
        index += 1
        return ("\\begin{table}[htbp]\n\\centering\\small\n\\caption{" + caption + "}\n"
                "\\begin{tabular*}{\\linewidth}{@{\\extracolsep{\\fill}}" + columns + "@{}}\n"
                "\\toprule\n" + heading + "\n\\midrule\n" + "\n".join(rows) +
                "\n\\bottomrule\n\\end{tabular*}\n\\end{table}")
    tex = re.sub(r"\\begin\{longtable\}.*?\\end\{longtable\}", short_table, tex, flags=re.S)
    assert index == 4
    # Figure paths are relative to the source directory in the compilation bundle.
    tex = tex.replace("{figures/", "{../figures/")
    tex = tex.replace("\\includegraphics{", "\\includegraphics[width=\\linewidth]{")
    (SRC / "manuscript.tex").write_text(tex)
    engine = (["tectonic", "manuscript.tex", "--keep-logs", "--keep-intermediates"]
              if shutil.which("tectonic") else
              ["latexmk", "-pdf", "-interaction=nonstopmode", "-halt-on-error", "manuscript.tex"])
    subprocess.run(engine, cwd=SRC, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    shutil.copyfile(SRC / "manuscript.pdf", PUB / "Article_I_Memory_Exploratory_Manuscript.pdf")
    print(PUB / "Article_I_Memory_Exploratory_Manuscript.pdf")


if __name__ == "__main__":
    main()
