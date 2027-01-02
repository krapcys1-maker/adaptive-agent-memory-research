"""Descriptive re-scoring for Appendix B1/B2. Never changes the registered endpoint."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import audit_budget_controls as audit  # noqa: E402


def run(be, programs):
    report = audit.report()
    out = {}
    for model in ("haiku", "qwen"):
        item = report[model]
        gap = item["change"][audit.U]
        out[f"budget/{model}/change"] = be.f3(gap["diff"])
        out[f"budget/{model}/ci"] = be.ci3([gap["low"], gap["high"]])
        for a in (audit.R, audit.U):
            for t in (20, 50):
                out[f"budget/{model}/{a}/{t}"] = str(item["curve"][a][t - 1])
        curve = item["curve"]
        change = (curve[audit.R][19] - curve[audit.U][19] - curve[audit.R][-1] + curve[audit.U][-1])
        be.check(f"{model}: paired change agrees with marginal counts",
                 abs(change / gap["n"] - gap["diff"]) < 1e-12, "expert vs bare, steps 20 and 50")
    for arm in (audit.R, audit.S, audit.P, audit.N):
        summary = report["haiku"]["steps"][arm]
        out[f"common/{arm}"] = f"{summary['common_mean']:.2f}"
        out["common/n"] = str(summary["common_n"])
        out[f"early/{arm}/n"] = str(summary["n"])
        out[f"early/{arm}/mean"] = f"{summary['mean']:.2f}"
    for arm, counts in report["haiku"]["transitions"].items():
        for k, v in counts.items():
            out[f"discordant/{arm}/{k}"] = str(v)
    for k, v in report["pooled"].items():
        out[f"pooled/{k}/diff"] = be.f3(v["diff"])
        out[f"pooled/{k}/ci"] = be.ci3([v["low"], v["high"]])
        out[f"pooled/{k}/n"] = str(v["n"])
        out[f"pooled/{k}/floors"] = str(v["floors"])
    tc = report["textcraft"]
    for a in (audit.P, audit.R):
        out[f"swap/late/{a}"] = str(tc["curve"][a][-1])
        out[f"swap/early/{a}"] = str(tc["curve"][a][1])
        for k, v in tc["transitions"][a].items():
            out[f"swap/{a}/{k}"] = str(v)
    for when, i in (("early", 1), ("late", -1)):
        gap = (tc["curve"][audit.R][i] - tc["curve"][audit.P][i]) / 240
        out[f"swap/{when}/diff"] = be.f3(gap)
    units = next(p["_units"] for p in programs if p["key"] == "TCS")
    be.check("RT-SWAP: re-scored early transitions agree with binary outcomes",
             all(tc["transitions"][a]["only"] == sum(x[a] > x[b] for x in units.values())
                 for a, b in ((audit.R, audit.P), (audit.P, audit.R))),
             "both directions at ceiling of 1.25 times expert steps")
    return out
