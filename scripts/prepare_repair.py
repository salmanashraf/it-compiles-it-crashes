#!/usr/bin/env python3
"""Build one-round repair prompts for the risky tasks, sample 1 of each agent.

Mirrors static-analysis feedback loops (Blyth et al., SCAM 2025; LLMLOOP, ICSME 2025): the model sees its own original
answer plus the analyser findings, with no hints about how to fix them. Writes repair/<agent>/<task>/feedback-prompt.md.
The repaired answer is saved as raw/<agent>/<task>/r1.md and analysed exactly like any other sample.
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RISKY = ["T04", "T05", "T10", "T14", "T20"]
EXCLUDE = {"style", "dependencies", "harness"}
MAX_FINDINGS = 60
tasks = json.loads((ROOT / "scripts/tasks.json").read_text())

for agent in (sys.argv[1:] or ["haiku", "sonnet", "opus"]):
    for t in RISKY:
        rec_p = ROOT / "results/samples" / f"{agent}_{t}_s1.json"
        if not rec_p.exists(): print("missing", rec_p.name); continue
        rec = json.loads(rec_p.read_text())
        answer = (ROOT / "raw" / agent / t / "s1.md").read_text()
        findings = [i for i in rec["issues"] if i["category"] not in EXCLUDE]
        lines = [f"- [{i['tool']} {i['id']}] {i['file']}:{i.get('line') or '?'} {i['message']}" for i in findings[:MAX_FINDINGS]]
        if len(findings) > MAX_FINDINGS: lines.append(f"- ... and {len(findings) - MAX_FINDINGS} more findings of the same kinds")
        build = ""
        be = rec.get("build_errors_as_is")
        if not rec.get("compiles_as_is") and be:
            build = "The project did not compile. First compiler errors:\n" + "\n".join(f"- {e}" for e in be.get("first_errors", [])) + "\n\n"
        prompt = f"""{tasks[t]['prompt']}

---
Below is the answer you previously gave to this request.

{answer}

---
{build}Static analysis of that code (Android Lint and detekt) reported these issues:
{chr(10).join(lines) if lines else '- (no actionable issues reported)'}

Fix these issues. Return the complete, updated set of files in the same format as before (every file labelled with its // File: path, code only).
"""
        out = ROOT / "repair" / agent / t; out.mkdir(parents=True, exist_ok=True)
        (out / "feedback-prompt.md").write_text(prompt)
        print(agent, t, "findings:", len(findings), "compiles:", rec.get("compiles_as_is"), "prompt chars:", len(prompt))
