"""Bundle the live dashboard into one offline HTML file (passport + validated life data inlined)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
tpl = (ROOT / "dashboard" / "template.html").read_text(encoding="utf-8")
passport = (ROOT / "tyre_passport.json").read_text(encoding="utf-8")
data = (ROOT / "results" / "dashboard_data.json").read_text(encoding="utf-8")
out = ROOT / "dashboard" / "TorqueTalk_Live.html"
out.write_text(tpl.replace("__PASSPORT__", passport).replace("__DATA__", data), encoding="utf-8")
print("wrote", out, f"({out.stat().st_size // 1024} kB)")
