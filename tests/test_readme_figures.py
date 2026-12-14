"""Keep the plot and its accessible text version in step with the published rows."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import make_readme_figures as chart  # noqa: E402


def test_readme_chart_matches_published_packages():
    assert chart.OUT.read_bytes() == chart.generate().encode("utf-8"), "Run python scripts/make_readme_figures.py"
    readme = (ROOT / "README.md").read_text(encoding="utf-8").split("<!-- aamr-findings:start")[0]
    for domain, _, studies in chart.GROUPS:
        for name, study, arm in studies:
            diff, lo, hi = chart.read_row(domain, study, arm)
            values = f"{diff:+.1f} ({lo:+.1f} to {hi:+.1f})".replace("-", "−")
            note = ", sequential" if name.endswith("*") else ", clustered" if domain == "TextCraft" else ""
            link = f"data/lab/autolab-{domain.lower()}-{study}/README.md"
            assert f"| [{name.rstrip('*')}]({link}) | {values}{note} |" in readme


def test_readme_graphics_have_accessible_titles():
    for path in (ROOT / "assets/promo").glob("*.svg"):
        svg = ET.parse(path).getroot()
        for tag in ("title", "desc"):
            assert svg.findtext("{http://www.w3.org/2000/svg}" + tag), path
