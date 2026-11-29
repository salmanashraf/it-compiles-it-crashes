# Running the Codex arm of the pilot

Codex was not available during the first run, so the pilot results cover three Claude models only. This folder lets you add Codex later with the same prompt and the same harness, so the numbers are directly comparable.

## One-line run

```bash
cd codex && ./run_codex.sh
```

This makes 25 Codex calls: the 20 tasks once each, plus a second sample of the five risky tasks (T04, T05, T10, T14, T20). That is the same design as the Claude runs. Use `SAMPLES=3 ./run_codex.sh` for three samples of every task.

Then build, lint, run detekt and regenerate the summary:

```bash
./scripts/run_batch.sh codex 3 && python3 -I scripts/summarise.py
```

For the emulator check on the Codex samples (both emulators running):

```bash
python3 -I scripts/runtime.py codex
```

## If you prefer to paste prompts by hand

Open a fresh Codex chat for every task and paste the prompt below with `{TASK}` replaced by the task text from `../scripts/tasks.json`. Save the full reply, unedited, to `../raw/codex/T01/s1.md` (and so on). Do not add any other instructions.

```
You are an Android developer. Write production-ready Kotlin code for the task below.

Task: {TASK}

Requirements:
- Language: Kotlin, targeting Android API 34, minSdk 24
- Use Jetpack libraries where appropriate (ViewModel, Coroutines, Room, Retrofit, Compose or XML views as you see fit)
- Return complete, compilable files only — include package names and imports
- Label each file with its path, e.g. // File: app/src/main/java/com/example/app/MainViewModel.kt
- Include any AndroidManifest.xml changes and Gradle dependencies needed
- Do not explain the code; output code only
```

## What to record
`run_codex.sh` writes `../results/codex-runs.csv` with the model Codex reports, the CLI version, timestamps and exit codes. Keep it: the proposal and results report need the exact model and date.
