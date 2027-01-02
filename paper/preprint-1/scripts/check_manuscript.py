#!/usr/bin/env python3
"""Static checks of the manuscript sources (no LaTeX installation needed).

    python paper/preprint-1/scripts/check_manuscript.py

Fails (exit 1) if a section uses an \\ev{...} key that build_evidence.py did not define, cites a BibTeX key that
is not in references.bib, has unbalanced braces, contains control characters, or contains a decimal number that
looks like a hand-typed result outside a macro (reported as a warning, with the line, for manual review).
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MS = os.path.join(os.path.dirname(HERE), "manuscript")
BS = "\\"


def main():
    macros = open(os.path.join(MS, "generated", "macros.tex"), encoding="utf-8").read()
    defined = set(re.findall(re.escape(BS + "csname ev@") + r"(.+?)" + re.escape(BS + "endcsname"), macros))
    bib = set(re.findall(r"@\w+\{([^,]+),", open(os.path.join(MS, "references.bib"), encoding="utf-8").read()))
    ev_re = re.compile(re.escape(BS + "ev{") + r"([^}]+)\}")
    cite_re = re.compile(re.escape(BS) + r"cite(?:alp|[tp])?\{([^}]+)\}")
    num_re = re.compile(r"(?<![\w.{\-])[+\-−]?0\.\d{2,}")
    failed = False
    used_cites = set()
    for p in sorted(glob.glob(os.path.join(MS, "sections", "*.tex"))) + [os.path.join(MS, "main.tex")]:
        s = open(p, encoding="utf-8", newline="").read()
        name = os.path.relpath(p, MS)
        bad = [i for i, c in enumerate(s) if ord(c) < 32 and c != "\n"]
        if bad:
            print(f"FAIL {name}: {len(bad)} control characters")
            failed = True
        missing = [k for k in ev_re.findall(s) if k not in defined]
        if missing:
            print(f"FAIL {name}: undefined evidence keys {missing}")
            failed = True
        cites = set()
        for m in cite_re.findall(s):
            cites |= {k.strip() for k in m.split(",")}
        used_cites |= cites
        if cites - bib:
            print(f"FAIL {name}: citations missing from references.bib {sorted(cites - bib)}")
            failed = True
        t = s.replace(BS + "{", "").replace(BS + "}", "")
        depth = t.count("{") - t.count("}")
        if depth:
            print(f"FAIL {name}: brace imbalance {depth}")
            failed = True
        for ln, line in enumerate(s.split("\n"), 1):
            stripped = ev_re.sub("", line)
            if line.lstrip().startswith("%"):
                continue
            for m in num_re.findall(stripped):
                if m in ("0.12", "0.18", "0.03", "0.05", "0.7", "0.025"):
                    continue  # registered design constants
                print(f"WARN {name}:{ln}: number outside a macro: {m}  | {line.strip()[:100]}")
    # unescaped underscores outside commands that take raw arguments, and outside math
    raw_re = re.compile(re.escape(BS) + r"(ev|repo|ref|label|cite(?:alp|[tp])?|input|includegraphics|href|url)(\[[^\]]*\])?\{[^}]*\}")
    labels, refs = set(), []
    for p in sorted(glob.glob(os.path.join(MS, "sections", "*.tex"))) + [os.path.join(MS, "main.tex")]:
        s = open(p, encoding="utf-8").read()
        name = os.path.relpath(p, MS)
        labels |= set(re.findall(re.escape(BS) + r"label\{([^}]+)\}", s))
        refs += [(name, r) for r in re.findall(re.escape(BS) + r"(?:eq)?ref\{([^}]+)\}", s)]
        if name == "main.tex":
            continue
        for ln, line in enumerate(s.split("\n"), 1):
            if line.lstrip().startswith("%"):
                continue
            t = re.sub(r"\$[^$]*\$", "", raw_re.sub("", line))
            if re.search(r"(?<!\\)_", t):
                print(f"FAIL {name}:{ln}: unescaped underscore  | {line.strip()[:100]}")
                failed = True
    for name, r in refs:
        if r not in labels:
            print(f"FAIL {name}: reference to undefined label {r}")
            failed = True
    print(f"{len(used_cites)} distinct citations, {len(bib)} BibTeX entries ({len(bib - used_cites)} unused)")
    print("FAILED" if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
