#!/usr/bin/env python3
"""Integrate, build, lint, detekt and classify one sample.  Usage: run_sample.py <agent> <task> <sample>

Writes results/samples/<agent>_<task>_<sample>.json and keeps reports under reports/<agent>/<task>/<sample>/.
"""
import json, re, shutil, subprocess, sys, time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import integrate  # noqa: E402
from categories import lint_category, detekt_category, ACTIONABLE_EXCLUDED  # noqa: E402

DETEKT = ROOT / "tools/detekt-cli-1.23.8-all.jar"
COMPOSE_RULES = f'{ROOT / "tools/compose-rules-detekt-0.4.22.jar"},{ROOT / "tools/compose-rules-common-0.4.22.jar"}'
DETEKT_CFG = ROOT / "rules/detekt-config.yml"

# Harness catalog used ONLY by the trivial-fix pass (version alignment). Newest versions cached locally.
CATALOG = {
    "androidx.room": "2.8.4", "com.squareup.retrofit2": "2.11.0", "com.squareup.okhttp3": "4.12.0",
    "androidx.paging": "3.3.6", "androidx.work": "2.11.2", "androidx.datastore": "1.2.1", "androidx.camera": "1.5.1",
    "androidx.media3": "1.11.1", "io.coil-kt": "2.7.0", "androidx.lifecycle": "2.11.0", "androidx.activity": "1.13.0",
    "androidx.navigation": "2.9.8", "androidx.core:core-ktx": "1.19.0", "androidx.core:core": "1.19.0",
    "androidx.appcompat": "1.7.1", "com.google.android.material": "1.12.0", "androidx.constraintlayout": "2.2.0",
    "androidx.recyclerview": "1.3.2", "androidx.fragment": "1.8.5", "androidx.compose:compose-bom": "2026.06.01",
    "org.jetbrains.kotlinx:kotlinx-coroutines": "1.11.0", "org.jetbrains.kotlinx:kotlinx-serialization": "1.13.0",
    "com.google.code.gson": "2.13.2", "androidx.security:security-crypto": "1.1.0", "com.google.dagger": "2.59.2",
    "androidx.hilt": "1.3.0", "com.google.android.gms:play-services-location": "21.3.0",
}


def gradle(proj, tasks, log_path, timeout=900):
    t0 = time.time()
    p = subprocess.run(["./gradlew", *tasks, "--continue", "--console=plain", "-q", "-Dorg.gradle.workers.max=3"],
                       cwd=proj, capture_output=True, text=True, timeout=timeout)
    out = p.stdout + "\n" + p.stderr
    log_path.write_text(out)
    apk = proj / "app/build/outputs/apk/debug/app-debug.apk"
    return apk.exists(), out, round(time.time() - t0)


def error_profile(out):
    kotlin = [l for l in out.splitlines() if l.startswith("e: ")]
    kinds = []
    rules = [("dependency_resolution", r"Could not (resolve|find) "), ("plugin", r"Plugin \[id:|plugin .* was not found"),
             ("manifest", r"Manifest merger failed|AndroidManifest\.xml.*(error|Error)|package attribute"),
             ("resource_link", r"AAPT: error|Android resource linking failed|resource .* not found"),
             ("annotation_processing", r"\[ksp\]|\[kapt\]|kapt.*error|KSP"), ("kotlin_compile", r"^e: "),
             ("gradle_script", r"Script compilation error|build\.gradle\.kts:\d+:\d+")]
    for k, rx in rules:
        if re.search(rx, out, re.M): kinds.append(k)
    unresolved = sum(1 for l in kotlin if "Unresolved reference" in l)
    return {"kotlin_errors": len(kotlin), "unresolved_refs": unresolved, "error_kinds": kinds,
            "first_errors": kotlin[:5] or [l for l in out.splitlines() if "rror" in l][:5]}


def trivial_fix(proj):
    """Allow-listed fixes only: align dependency versions to the harness catalog; drop manifest package attribute."""
    changes = []
    gb = proj / "app/build.gradle.kts"
    txt = gb.read_text()
    def align(m):
        g, a, v = m.group(1), m.group(2), m.group(3)
        for key, ver in CATALOG.items():
            if (":" in key and f"{g}:{a}".startswith(key)) or (":" not in key and g == key):
                if v != ver: changes.append(f"{g}:{a} {v}->{ver}")
                return f'"{g}:{a}:{ver}"'
        return m.group(0)
    new = re.sub(r'"([\w.\-]+):([\w.\-]+):([\w.\-+]+)"', align, txt)
    if new != txt: gb.write_text(new)
    for mf in (proj / "app/src").rglob("AndroidManifest.xml"):
        t = mf.read_text()
        t2 = re.sub(r'\s+package="[\w.]+"', "", t, count=1)
        if t2 != t:
            mf.write_text(t2); changes.append("manifest: removed package attribute")
    return changes


def parse_lint(xml_path):
    issues = []
    if not xml_path.exists(): return None
    for i in ET.parse(xml_path).getroot().iter("issue"):
        loc = i.find("location")
        f = loc.get("file", "") if loc is not None else ""
        issues.append({"tool": "lint", "id": i.get("id"), "severity": i.get("severity"), "lint_category": i.get("category"),
                       "file": f.split("/app/")[-1] if "/app/" in f else f.split("/")[-1], "line": loc.get("line") if loc is not None else None,
                       "message": i.get("message", "")[:200]})
    return issues


def run_detekt(proj, out_xml):
    src = proj / "app/src/main"
    if not src.exists() or not any(src.rglob("*.kt")): return []
    subprocess.run(["java", "-jar", str(DETEKT), "--input", str(src), "--config", str(DETEKT_CFG), "--plugins", str(COMPOSE_RULES),
                    "--report", f"xml:{out_xml}", "--jvm-target", "17"], capture_output=True, text=True, timeout=300)
    issues = []
    if out_xml.exists():
        for f in ET.parse(out_xml).getroot().iter("file"):
            for e in f.iter("error"):
                rule = (e.get("source") or "").replace("detekt.", "")
                issues.append({"tool": "detekt", "id": rule, "severity": e.get("severity"), "file": f.get("name").split("/app/")[-1],
                               "line": e.get("line"), "message": (e.get("message") or "")[:200]})
    return issues


def main(agent, task, sample):
    rep = ROOT / "reports" / agent / task / sample
    if rep.exists(): shutil.rmtree(rep)
    rep.mkdir(parents=True)
    integ = integrate.main(agent, task, sample)
    proj = ROOT / "projects" / agent / task / sample
    rec = {"task_id": task, "agent": agent, "sample": sample, **{k: integ[k] for k in (
        "files_labelled", "kotlin_files", "kotlin_loc", "deps", "plugins", "manifest_mode", "missing_app_gradle", "missing_manifest",
        "missing_launcher", "unresolved_aliases", "skipped_dep_lines", "refusal_or_noncode", "namespace")}}
    if integ["refusal_or_noncode"]:
        rec.update(compiles_as_is=False, compiles_after_trivial_fixes=False, lint_ran=False, issues=[])
    else:
        ok, out, secs = gradle(proj, ["assembleDebug", "lintDebug"], rep / "build-as-is.log")
        rec["compiles_as_is"], rec["build_secs"] = ok, secs
        rec["build_errors_as_is"] = error_profile(out) if not ok else None
        rec["trivial_fixes"] = []
        if not ok:
            rec["trivial_fixes"] = trivial_fix(proj)
            if rec["trivial_fixes"]:
                ok2, out2, _ = gradle(proj, ["assembleDebug", "lintDebug"], rep / "build-trivial.log")
                rec["compiles_after_trivial_fixes"] = ok2
                rec["build_errors_after_fixes"] = error_profile(out2) if not ok2 else None
            else:
                rec["compiles_after_trivial_fixes"] = False
                rec["build_errors_after_fixes"] = rec["build_errors_as_is"]
        else:
            rec["compiles_after_trivial_fixes"] = True
        lx = proj / "app/build/reports/lint-results-debug.xml"
        lint = parse_lint(lx)
        rec["lint_ran"] = lint is not None
        if lint is not None: shutil.copy(lx, rep / "lint-results-debug.xml")
        det = run_detekt(proj, rep / "detekt.xml")
        issues = []
        template_res = ("R.string.app_name", "R.style.Theme_PilotApp", "R.mipmap.ic_launcher", "R.xml.backup_rules", "R.xml.data_extraction_rules")
        for i in (lint or []):
            i["category"] = lint_category(i["id"], i["lint_category"])
            if i["id"] == "UnusedResources" and any(r in i["message"] for r in template_res):
                i["category"] = "harness"  # unused resource supplied by the Empty Activity template, not by the model
            issues.append(i)
        for i in det:
            i["category"] = detekt_category(i["id"]); issues.append(i)
        rec["issues"] = issues
    iss = rec["issues"]
    act = [i for i in iss if i["category"] not in ACTIONABLE_EXCLUDED]
    rec["lint_errors"] = sum(1 for i in iss if i["tool"] == "lint" and i["severity"] in ("Error", "Fatal"))
    rec["lint_warnings"] = sum(1 for i in iss if i["tool"] == "lint" and i["severity"] == "Warning")
    rec["detekt_issues"] = sum(1 for i in iss if i["tool"] == "detekt")
    rec["actionable_count"] = len(act)
    rec["severity_weighted"] = sum(3 if i["severity"] in ("Error", "Fatal", "error") else 1 if i["severity"] in ("Warning", "warning") else 0 for i in act)
    cats = {}
    for i in act: cats[i["category"]] = cats.get(i["category"], 0) + 1
    rec["by_category"] = cats
    rec["unmapped_rules"] = sorted({i["id"] for i in iss if i["category"] == "unmapped"})
    out = ROOT / "results/samples"; out.mkdir(parents=True, exist_ok=True)
    (out / f"{agent}_{task}_{sample}.json").write_text(json.dumps(rec, indent=1))
    shutil.rmtree(proj / ".gradle", ignore_errors=True)
    print(f"{agent}/{task}/{sample} compiles_as_is={rec.get('compiles_as_is')} after_fix={rec.get('compiles_after_trivial_fixes')} "
          f"lint_ran={rec.get('lint_ran')} actionable={rec['actionable_count']} cats={cats}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
