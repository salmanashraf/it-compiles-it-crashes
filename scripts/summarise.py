#!/usr/bin/env python3
"""Aggregate every sample record into results/results.csv, results/summary.json and results/summary.md."""
import csv, json, statistics as st
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
AGENTS = [a for a in ("haiku", "sonnet", "opus", "codex") if any((R / "samples").glob(f"{a}_*.json"))]
NAMES = {"haiku": "Claude Haiku 5.5", "sonnet": "Claude Sonnet 5.5", "opus": "Claude Opus 5.5", "codex": "Codex"}
CATS = ["security", "permissions", "lifecycle_leaks", "performance", "accessibility", "compose", "correctness", "i18n", "usability", "code_smells"]
RISKY = ["T04", "T05", "T10", "T14", "T20"]

recs = [json.loads(p.read_text()) for p in sorted((R / "samples").glob("*.json"))]
by = defaultdict(dict)
for r in recs: by[(r["agent"], r["sample"])][r["task_id"]] = r

# ---- results.csv -------------------------------------------------------------------------
cols = ["task_id", "agent", "sample", "compiles_as_is", "compiles_after_trivial_fixes", "trivial_fix_count", "build_error_kinds",
        "kotlin_errors", "files_labelled", "kotlin_files", "kotlin_loc", "missing_app_gradle", "missing_manifest", "missing_launcher",
        "lint_ran", "lint_errors", "lint_warnings", "detekt_issues", "actionable_count", "actionable_per_kloc", "severity_weighted"] + CATS + ["unmapped_rules"]
with open(R / "results.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(cols)
    for r in sorted(recs, key=lambda r: (r["agent"], r["sample"], r["task_id"])):
        be = r.get("build_errors_as_is") or {}
        row = {**r, "trivial_fix_count": len(r.get("trivial_fixes") or []), "build_error_kinds": "|".join(be.get("error_kinds", [])),
               "kotlin_errors": be.get("kotlin_errors", 0),
               "actionable_per_kloc": round(r["actionable_count"] / r["kotlin_loc"] * 1000, 1) if r.get("kotlin_loc") else "",
               "unmapped_rules": "|".join(r.get("unmapped_rules", []))}
        for c in CATS: row[c] = r["by_category"].get(c, 0)
        w.writerow([row.get(c, "") for c in cols])

def med(xs): return st.median(xs) if xs else None
def rng(xs): return f"{min(xs)}–{max(xs)}" if xs else "–"

S = {"agents": AGENTS, "static": {}, "variance": {}, "runtime": {}, "repair": {}, "top_rules": {}, "errors": {}}
for a in AGENTS:
    s1 = list(by[(a, "s1")].values())
    n = len(s1)
    comp = [r for r in s1 if r.get("compiles_as_is")]
    comp2 = [r for r in s1 if r.get("compiles_after_trivial_fixes")]
    analysed = [r for r in s1 if r.get("lint_ran")]
    act = [r["actionable_count"] for r in analysed]
    kloc = sum(r["kotlin_loc"] for r in analysed) / 1000
    cats = Counter()
    for r in analysed: cats.update(r["by_category"])
    S["static"][a] = {"tasks": n, "compiles_as_is": len(comp), "compiles_after_trivial": len(comp2), "lint_analysed": len(analysed),
                      "median_actionable": med(act), "range_actionable": rng(act), "total_actionable": sum(act),
                      "actionable_per_kloc": round(sum(act) / kloc, 1) if kloc else None, "kotlin_loc_total": int(kloc * 1000),
                      "median_loc": med([r["kotlin_loc"] for r in s1]),
                      "lint_errors": sum(r["lint_errors"] for r in analysed), "lint_warnings": sum(r["lint_warnings"] for r in analysed),
                      "detekt": sum(r["detekt_issues"] for r in s1), "by_category": dict(cats),
                      "missing_launcher": sum(r.get("missing_launcher", 0) for r in s1), "missing_manifest": sum(r.get("missing_manifest", 0) for r in s1),
                      "failed_tasks": [r["task_id"] for r in s1 if not r.get("compiles_as_is")]}
    ek = Counter(k for r in s1 if not r.get("compiles_as_is") for k in (r.get("build_errors_as_is") or {}).get("error_kinds", []))
    S["errors"][a] = dict(ek)
    rules = Counter((i["tool"], i["id"], i["category"]) for r in analysed for i in r["issues"] if i["category"] not in ("style", "dependencies", "harness"))
    S["top_rules"][a] = [list(k) + [v] for k, v in rules.most_common(12)]
    # sample-to-sample variance on the risky tasks
    pairs = []
    for t in RISKY:
        x, y = by[(a, "s1")].get(t), by[(a, "s2")].get(t)
        if x and y: pairs.append({"task": t, "s1_compiles": x.get("compiles_as_is"), "s2_compiles": y.get("compiles_as_is"),
                                  "s1_actionable": x["actionable_count"], "s2_actionable": y["actionable_count"],
                                  "s1_loc": x["kotlin_loc"], "s2_loc": y["kotlin_loc"]})
    S["variance"][a] = pairs
    # repair loop: r1 vs s1
    rep = []
    for t in RISKY:
        x, y = by[(a, "s1")].get(t), by[(a, "r1")].get(t)
        if x and y:
            keep = lambda r, tool: Counter((i["tool"], i["id"]) for i in r["issues"] if i["category"] not in ("style", "dependencies", "harness") and (tool is None or i["tool"] == tool))
            both_lint = x.get("lint_ran") and y.get("lint_ran")
            tool = None if both_lint else "detekt"
            before, after = keep(x, tool), keep(y, tool)
            rep.append({"task": t, "basis": "Lint + detekt" if both_lint else "detekt only (a version did not compile)",
                        "before": sum(before.values()), "after": sum(after.values()),
                        "removed": sum((before - after).values()), "introduced": sum((after - before).values()),
                        "compiled_before": x.get("compiles_as_is"), "compiles_after": y.get("compiles_as_is"),
                        "loc_before": x["kotlin_loc"], "loc_after": y["kotlin_loc"]})
    S["repair"][a] = rep
    # runtime
    rt = [json.loads(p.read_text()) for p in sorted((R / "runtime").glob(f"{a}_*_s1.json"))] if (R / "runtime").exists() else []
    rt_r = {json.loads(p.read_text())["task_id"]: json.loads(p.read_text()) for p in sorted((R / "runtime").glob(f"{a}_*_r1.json"))} if (R / "runtime").exists() else {}
    rt_s = {r["task_id"]: r for r in rt}
    for e in S["repair"][a]:
        b, r2 = rt_s.get(e["task"], {}), rt_r.get(e["task"], {})
        e["runtime_before"] = "no APK" if not b.get("apk") else ("crash" if b.get("any_crash") else "ok")
        e["runtime_after"] = "no APK" if not r2.get("apk") else ("crash" if r2.get("any_crash") else "ok")
    S["runtime"][a] = rt

S["manual"] = {}
for a in AGENTS:
    mp = R / "manual" / f"{a}.json"
    if not mp.exists(): continue
    items = json.loads(mp.read_text()).get("items", [])
    for it in items:
        rec = by[(a, "s1")].get(it["task"])
        base_name = (it.get("file") or "").split("/")[-1]
        tool = [i for i in (rec or {}).get("issues", []) if i["category"] not in ("style", "dependencies", "harness")]
        # A manual finding counts as caught only when a tool issue in the same file addresses the same defect:
        # same category, and never via generic smell rules (MagicNumber, LongMethod, ...) that merely share the
        # code_smells label. Hard-coded user-facing text is caught only by Lint's string rules.
        STRING_RULES = {"HardcodedText", "SetTextI18n"}
        GENERIC = {"MagicNumber", "LongMethod", "SwallowedException", "TooGenericExceptionCaught", "ReturnCount",
                   "CyclomaticComplexMethod", "ThrowsCount", "LongParameterList", "UseKtx", "TooManyFunctions",
                   "NestedBlockDepth", "ComplexCondition", "MaxLineLength"}
        hard_coded = "hard-coded" in it.get("issue", "").lower() or "hardcoded" in it.get("issue", "").lower()
        same_file = [i for i in tool if i["file"].split("/")[-1] == base_name]
        if hard_coded:
            it["tool_caught"] = any(i["id"] in STRING_RULES for i in same_file)
        else:
            it["tool_caught"] = any(i["category"] == it["category"] and i["id"] not in GENERIC for i in same_file)
        it["caught_by"] = sorted({i["id"] for i in same_file if (i["id"] in STRING_RULES if hard_coded else (i["category"] == it["category"] and i["id"] not in GENERIC))})
    S["manual"][a] = {"items": items, "total": len(items), "high": sum(1 for i in items if i["severity"] == "high"),
                      "missed_by_tools": sum(1 for i in items if not i["tool_caught"]),
                      "high_missed": sum(1 for i in items if i["severity"] == "high" and not i["tool_caught"]),
                      "by_category": dict(Counter(i["category"] for i in items))}

base = json.loads((R / "baseline.json").read_text()) if (R / "baseline.json").exists() else {}
S["baseline"] = base
(R / "summary.json").write_text(json.dumps(S, indent=1, default=str))

# ---- summary.md ---------------------------------------------------------------------------
L = []
H = lambda *xs: L.append("| " + " | ".join(str(x) for x in xs) + " |")
L.append("# Pilot results: quality of LLM-generated Android code\n")
L.append("Generated by `scripts/summarise.py` from `results/samples/*.json`. Sample 1 of every task unless stated.\n")
L.append("## Static quality (20 tasks, sample 1)\n")
H("Metric", *[NAMES[a] for a in AGENTS]); H(*["---"] * (len(AGENTS) + 1))
rows = [("Compiles as-is (of 20)", "compiles_as_is"), ("Compiles after trivial fixes (of 20)", "compiles_after_trivial"),
        ("Samples Lint could analyse", "lint_analysed"), ("Median actionable issues per task", "median_actionable"),
        ("Range of actionable issues per task", "range_actionable"), ("Actionable issues per 1,000 Kotlin lines", "actionable_per_kloc"),
        ("Median Kotlin lines per answer", "median_loc"), ("Lint errors (total)", "lint_errors"), ("Lint warnings (total)", "lint_warnings"),
        ("detekt issues (total, incl. style)", "detekt"), ("No launcher activity declared", "missing_launcher"), ("No manifest given", "missing_manifest")]
for label, k in rows: H(label, *[S["static"][a][k] for a in AGENTS])
L.append("\n### Actionable issues by category (sample 1, compiled-or-analysed samples)\n")
H("Category", *[NAMES[a] for a in AGENTS]); H(*["---"] * (len(AGENTS) + 1))
for c in CATS: H(c, *[S["static"][a]["by_category"].get(c, 0) for a in AGENTS])
L.append("\n### Build failures (as-is)\n")
for a in AGENTS:
    L.append(f"- **{NAMES[a]}**: failed {S['static'][a]['failed_tasks'] or 'none'}; error kinds {S['errors'][a] or '–'}")
L.append("\n### Most frequent actionable rules\n")
for a in AGENTS:
    L.append(f"- **{NAMES[a]}**: " + "; ".join(f"{t}:{i} ({c}) ×{n}" for t, i, c, n in S["top_rules"][a][:8]))
if base:
    L.append("\n## Human-written baseline (detekt only, same config)\n")
    H("App", "Kotlin lines", "Actionable detekt issues", "Per 1,000 lines"); H("---", "---", "---", "---")
    for k, v in base.items(): H(k, v["kotlin_loc"], v["detekt_actionable"], v["actionable_per_kloc"])
    L.append("")
    H("Agent (detekt only, all analysed samples)", "Kotlin lines", "Actionable detekt issues", "Per 1,000 lines"); H("---", "---", "---", "---")
    for a in AGENTS:
        s1 = list(by[(a, "s1")].values())
        loc = sum(r["kotlin_loc"] for r in s1)
        d = sum(1 for r in s1 for i in r["issues"] if i["tool"] == "detekt" and i["category"] not in ("style", "dependencies", "harness"))
        H(NAMES[a], loc, d, round(d / loc * 1000, 1) if loc else "–")
L.append("\n## Sample-to-sample variation (risky tasks, sample 1 vs sample 2)\n")
H("Agent", "Task", "Compiles s1/s2", "Actionable s1/s2", "Lines s1/s2"); H(*["---"] * 5)
for a in AGENTS:
    for p in S["variance"][a]:
        H(NAMES[a], p["task"], f'{"yes" if p["s1_compiles"] else "no"}/{"yes" if p["s2_compiles"] else "no"}', f'{p["s1_actionable"]}/{p["s2_actionable"]}', f'{p["s1_loc"]}/{p["s2_loc"]}')
if any(S["runtime"].values()):
    L.append("\n## Runtime check (risky tasks, sample 1, emulators API 36 and 37)\n")
    H("Agent", "Task", "APK", "Crash", "Crash step", "Permission asked", "Leaks", "Notes"); H(*["---"] * 8)
    for a in AGENTS:
        for r in S["runtime"][a]:
            note = r.get("skipped") or r.get("install_error") or r.get("crash_exception") or ""
            if r.get("timer"): note += f' timer {r["timer"].get("initial")}→{r["timer"].get("running")}→rot {r["timer"].get("after_rotation")}' + (" STATE LOST" if r.get("rotation_state_lost") else "")
            if r.get("no_launcher"): note += " no launcher"
            H(NAMES[a], r["task_id"], "yes" if r.get("apk") else "no", "yes" if r.get("any_crash") else ("–" if not r.get("apk") else "no"),
              r.get("crash_step") or "", "yes" if r.get("permission_requested") else "no", r.get("leak_count", "–"), note[:120])
if S["manual"]:
    L.append("\n## LLM review (risky tasks, sample 1) versus the tools\n")
    H("Agent", "Defects flagged by LLM reviewer", "High severity", "Missed by Lint and detekt", "High severity missed"); H(*["---"] * 5)
    for a, m in S["manual"].items(): H(NAMES[a], m["total"], m["high"], m["missed_by_tools"], m["high_missed"])
    L.append("")
    for a, m in S["manual"].items():
        for it in [i for i in m["items"] if i["severity"] == "high"][:6]:
            L.append(f"- **{NAMES[a]} {it['task']}** ({it['category']}{', tool caught' if it['tool_caught'] else ', tools missed'}): {it['issue']}")
if any(S["repair"].values()):
    L.append("\n## One-round repair loop (risky tasks: Lint + detekt findings fed back once)\n")
    H("Agent", "Task", "Actionable before → after", "Removed", "Introduced", "Compiles before → after", "Runtime before → after", "Counted with"); H(*["---"] * 8)
    for a in AGENTS:
        for p in S["repair"][a]:
            H(NAMES[a], p["task"], f'{p["before"]} → {p["after"]}', p["removed"], p["introduced"],
              f'{"yes" if p["compiled_before"] else "no"} → {"yes" if p["compiles_after"] else "no"}', f'{p.get("runtime_before","–")} → {p.get("runtime_after","–")}', p["basis"])
(R / "summary.md").write_text("\n".join(L) + "\n")
print("\n".join(L))
