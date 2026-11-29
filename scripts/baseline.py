#!/usr/bin/env python3
"""Human-written baseline: detekt (same frozen config and Compose rules) on real apps, normalised per 1,000 Kotlin lines.

Usage: baseline.py            writes results/baseline.json (app paths come from baseline-apps.json)
Lint is not run on these apps, because each needs its own Gradle environment; the comparison is detekt-only.
"""
import json, subprocess, sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from categories import detekt_category, ACTIONABLE_EXCLUDED  # noqa: E402

# The human apps are private, so their paths are read from baseline-apps.json (not published):
#   {"QRCode (XML views)": "/path/to/QRCode", ...}
_cfg = ROOT / "baseline-apps.json"
APPS = json.loads(_cfg.read_text()) if _cfg.exists() else {}
DETEKT = ROOT / "tools/detekt-cli-1.23.8-all.jar"
PLUGINS = f'{ROOT / "tools/compose-rules-detekt-0.4.22.jar"},{ROOT / "tools/compose-rules-common-0.4.22.jar"}'


def main_dirs(app):
    out = []
    for d in Path(app).rglob("*"):
        if d.is_dir() and d.name in ("main", "commonMain", "androidMain") and d.parent.name == "src" and "/build/" not in str(d):
            out.append(d)
    return out


res = {}
for name, app in APPS.items():
    dirs = main_dirs(app)
    kt = [f for d in dirs for f in d.rglob("*.kt")]
    loc = sum(sum(1 for l in f.read_text(errors="replace").splitlines() if l.strip()) for f in kt)
    rep = ROOT / "results" / f"baseline-{name.split()[0].lower()}-detekt.xml"
    subprocess.run(["java", "-jar", str(DETEKT), "--input", ",".join(str(d) for d in dirs), "--config", str(ROOT / "rules/detekt-config.yml"),
                    "--plugins", PLUGINS, "--report", f"xml:{rep}", "--jvm-target", "17"], capture_output=True, text=True, timeout=900)
    cats, total = {}, 0
    for f in ET.parse(rep).getroot().iter("file"):
        for e in f.iter("error"):
            c = detekt_category((e.get("source") or "").replace("detekt.", ""))
            total += 1
            if c not in ACTIONABLE_EXCLUDED: cats[c] = cats.get(c, 0) + 1
    act = sum(cats.values())
    res[name] = {"kotlin_files": len(kt), "kotlin_loc": loc, "detekt_total": total, "detekt_actionable": act,
                 "actionable_per_kloc": round(act / loc * 1000, 1) if loc else None, "by_category": cats}
    print(name, res[name], flush=True)
(ROOT / "results/baseline.json").write_text(json.dumps(res, indent=1))
