"""Build the prototype page from a local data export (never versioned: it derives from real recordings).

Usage: python3 build.py [data.json]   (default: data-2017.json next to this file)
"""
import sys
from pathlib import Path

here = Path(__file__).parent
data = Path(sys.argv[1]) if len(sys.argv) > 1 else here / "data-2017.json"
html = (here / "template.html").read_text().replace("/*DATA*/null", data.read_text())
(here / "index.html").write_text(html)
