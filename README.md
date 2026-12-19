# It Compiles, It Crashes: data and scripts

This repository holds the data and code for the paper *"It Compiles, It Crashes: A Pilot Study of Platform Quality in Android Code Written by Four LLM Coding Agents"* (Salman Ashraf, 2026).

In the study, 20 Android tasks were given to four coding agents (Claude Haiku 5.5, Claude Sonnet 5.5, Claude Opus 5.5 and OpenAI Codex), with one fixed prompt per task, for 100 answers in all. The pipeline then:
- built every answer, unedited, in a fixed project;
- analysed it with Android Lint and detekt;
- for the five riskiest tasks, ran it on Android emulators, had an LLM reviewer (Claude Opus 5.5) flag defects, and repaired it once by feeding the analyser findings back to the same agent.

## Headline results

| | Haiku | Sonnet | Opus | Codex |
| --- | --- | --- | --- | --- |
| Compiles as-is (of 20) | 8 | 13 | 16 | 15 |
| Compiles after aligning library versions | 9 | 16 | 19 | 17 |
| Actionable static issues per 1,000 Kotlin lines | 22.3 | 22.6 | 22.3 | 42.1 |
| Defects flagged by the LLM reviewer in the 5 risky answers (missed by tools) | 10 (10) | 15 (15) | 12 (11) | 6 (5) |
| Actionable issues before → after one repair round | 38 → 8 | 34 → 3 | 51 → 6 | 59 → 7 |

- Lint and detekt caught 2 of the 43 defects flagged by the LLM reviewer; none of the 43 was checked by a human. Leaving aside 15 hard-coded strings, they caught 1 of 28.
- One answer crashed at launch on the emulator (Opus, T20) even though the tools reported only magic-number and modifier warnings for it.
- One repair round removed all 11 of that answer's reported issues, and the crash survived unchanged.

Full tables: [`results/summary.md`](results/summary.md).

## Layout

| Folder | Contents |
| --- | --- |
| `scripts/tasks.json`, `scripts/prompt-template.txt` | The 20 tasks and the exact prompt |
| `raw/<agent>/<task>/` | Unedited answers: `s1.md` (all tasks), `s2.md` (second sample of risky tasks), `r1.md` (after the repair round). Codex runs also keep the `codex exec` JSON event stream and stderr. |
| `repair/<agent>/<task>/feedback-prompt.md` | The exact repair prompt each agent received |
| `template/` | The fixed blank Android project (Gradle 9.5.0, AGP 9.2.1, Kotlin 2.4.10, KSP 2.3.10, compileSdk 37, minSdk 24, targetSdk 34, LeakCanary 2.10 for debug builds) |
| `rules/detekt-config.yml` | The frozen detekt configuration (generated default, including the Compose rules) |
| `scripts/` | The pipeline: `integrate.py` (places an answer in the template, never edits code), `run_sample.py` (build, trivial fixes, Lint, detekt, classification), `categories.py` (rule-to-category map written before analysis), `run_batch.sh`, `runtime.py` (emulator checks), `prepare_repair.py`, `baseline.py`, `summarise.py`, `demo.sh` |
| `codex/` | How the Codex arm was run (`run_codex.sh`, `run_codex_repair.sh`) |
| `reports/<agent>/<task>/<sample>/` | Build logs, Lint XML and detekt XML for every sample |
| `results/samples/*.json` | One record per sample; `results/results.csv` flattens them |
| `results/runtime/*.json`, `runtime/` | Emulator results, LeakCanary output and crash logs. Screenshots are not included. |
| `results/manual/*.json` | Defects flagged by the LLM reviewer (Claude Opus) for the risky tasks |
| `results/second-review/review.json` | A second, independent model review of each flag: 37 of 43 upheld, severity κ = 0.77 |
| `results/baseline.json` | detekt on three human-written apps. The apps themselves are private and not included. |
| `results/codex-runs.csv` | Codex CLI version and timing per run |

## Reproduce

Requirements: JDK 17+, the Android SDK (platform 37, build tools), Python 3.10+, and an emulator for the runtime step.

Fetch the analysers (exact versions, checksum-verified):

```bash
./tools/download.sh
```

Rebuild and re-analyse every sample, three at a time (this writes about 5 GB to `projects/`):

```bash
./scripts/run_batch.sh "haiku sonnet opus codex" 3
```

Emulator checks for the risky tasks (start one or more emulators first; set `ANDROID_HOME` or `ADB` if adb is not in the default place):

```bash
python3 -I scripts/runtime.py haiku sonnet opus codex
```

Repaired answers:

```bash
RT_SAMPLE=r1 python3 -I scripts/runtime.py haiku sonnet opus codex
```

Regenerate all tables:

```bash
python3 -I scripts/summarise.py
```

`run_batch.sh` skips samples that already have a record in `results/samples/`. Delete those records to rebuild from scratch.

## Notes on method

- **Agents.** Claude answers came from fresh Claude Code subagent sessions, one per task and sample, told not to read files or browse. Codex answers came from `codex exec` (CLI 0.171.0, configured default model) in a read-only sandbox, run from an empty folder.
- **Integration.** The integrator logs everything it could not place (`integration.json`, written per sample when you rebuild). Trivial fixes are limited to library version alignment and removing a manifest `package` attribute.
- **Harness fixes.** Adding Codex exposed three integrator assumptions, all fixed and described in the paper (Section 4):
  - multi-line `buildConfigField` calls;
  - the Compose compiler applied to apps built only with XML views;
  - an `<?xml ...?>` header written above a file marker.
- **Defect review.** The reviewer was an LLM (Claude Opus 5.5), and a second, independent model review re-judged every flag (`results/second-review/`). Neither is a human check. A finding counts as caught by the tools only when a tool issue in the same file addresses the same defect; see `scripts/summarise.py`.
- **Paths.** Absolute local paths in logs have been made relative to the repository root.

## Licence

Code: MIT (`LICENSE`). Data: CC BY 4.0 (`LICENSE-DATA.md`). Please cite the paper; see `CITATION.cff`.
