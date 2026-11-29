#!/usr/bin/env python3
"""Runtime check for the risky-task subset (T04, T05, T10, T14, T20), sample 1 of each agent.

Usage: runtime.py [agents...]           default agents: haiku sonnet opus
Spreads the APKs across every connected emulator (adb devices), one worker per emulator.

Per APK (installed WITHOUT auto-granting permissions):
 1. launch, wait, record crash on launch
 2. if a permission dialog is visible, or after tapping the first action button, DENY it; record crash
 3. tap the action again and GRANT; record crash
 4. T20 only: tap Start, read the timer, rotate, read again: state_lost if it went back to the start value
 5. rotate to landscape and back twice; record crash
 6. press HOME (LeakCanary dumps the heap when retained objects exist in background), wait, read LeakCanary output
 7. relaunch from background; record crash
Results: results/runtime/<agent>_<task>_<sample>.json, screenshots and logcat in runtime/<agent>/<task>/<sample>/.
"""
import json, os, re, subprocess, sys, threading, time, queue
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADB = os.environ.get("ADB") or str(Path(os.environ.get("ANDROID_HOME", str(Path.home() / "Library/Android/sdk"))) / "platform-tools/adb")
RISKY = ["T04", "T05", "T10", "T14", "T20"]
ACTION = re.compile(r"(take|photo|camera|capture|location|get|fetch|request|allow|grant|start|download|scan|login|sign in|save|retry|enable)", re.I)
DENY_IDS = ("permission_deny_button", "permission_deny_and_dont_ask_again_button")
ALLOW_IDS = ("permission_allow_foreground_only_button", "permission_allow_button", "permission_allow_one_time_button")


def adb(serial, *args, timeout=60):
    p = subprocess.run([ADB, "-s", serial, *args], capture_output=True, text=True, timeout=timeout)
    return p.stdout + p.stderr


def ui(serial):
    adb(serial, "shell", "uiautomator", "dump", "/sdcard/ui.xml")
    xml = adb(serial, "shell", "cat", "/sdcard/ui.xml")
    try:
        return ET.fromstring(xml[xml.index("<?xml"):] if "<?xml" in xml else xml)
    except Exception:
        return None


def nodes(root):
    return [] if root is None else list(root.iter("node"))


def tap_node(serial, n):
    x1, y1, x2, y2 = map(int, re.findall(r"\d+", n.get("bounds")))
    adb(serial, "shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))


def find_res(root, ids):
    for n in nodes(root):
        if any(n.get("resource-id", "").endswith(i) for i in ids): return n
    return None


def permission_dialog(root):
    return any("permissioncontroller" in (n.get("package") or "") for n in nodes(root))


def action_button(root, pkg):
    for n in nodes(root):
        if n.get("package") != pkg or n.get("clickable") != "true": continue
        label = (n.get("text") or n.get("content-desc") or "")
        if not label:
            for c in n.iter("node"):
                label = c.get("text") or c.get("content-desc") or label
                if label: break
        if label and ACTION.search(label): return n, label
    return None, None


def crashed(serial, pkg):
    log = adb(serial, "logcat", "-d", "-b", "crash")
    return pkg in log and "FATAL EXCEPTION" in log, log


def first_exception(log):
    m = re.search(r"(?m)^.*?(\w+(?:\.\w+)+(?:Exception|Error)[^\n]*)", log)
    return m.group(1)[:200] if m else None


def timer_text(root, pkg):
    for n in nodes(root):
        if n.get("package") == pkg and re.fullmatch(r"\s*\d{1,2}:\d{2}(:\d{2})?\s*|\s*\d+\s*s?\s*", n.get("text") or ""):
            return n.get("text").strip()
    return None


def app_launcher(serial, pkg):
    """The app's own launcher activity (LeakCanary adds a second launcher, so a category-only launch opens a chooser)."""
    out = adb(serial, "shell", "cmd", "package", "query-activities", "--brief", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER", pkg)
    acts = [l.strip() for l in out.splitlines() if l.strip().startswith(pkg + "/")]
    acts = [a for a in acts if "leakcanary" not in a.lower()]
    return acts[0] if acts else None


def launch(serial, pkg):
    act = app_launcher(serial, pkg)
    if act: adb(serial, "shell", "am", "start", "-W", "-n", act)
    return act


def shot(serial, out, name):
    adb(serial, "shell", "screencap", "-p", "/sdcard/s.png")
    adb(serial, "pull", "/sdcard/s.png", str(out / f"{name}.png"))


def rotate(serial, landscape):
    adb(serial, "shell", "settings", "put", "system", "accelerometer_rotation", "0")
    adb(serial, "shell", "settings", "put", "system", "user_rotation", "1" if landscape else "0")


def check(serial, agent, task, sample):
    out = ROOT / "runtime" / agent / task / sample; out.mkdir(parents=True, exist_ok=True)
    apk = ROOT / "projects" / agent / task / sample / "app/build/outputs/apk/debug/app-debug.apk"
    rec = {"task_id": task, "agent": agent, "sample": sample, "device": serial, "apk": apk.exists()}
    if not apk.exists():
        rec["skipped"] = "no APK (did not compile)"; return rec
    pkg = "pilot." + re.sub(r"[^a-z0-9]", "", f"{agent}{task}{sample}".lower())
    rec["package"] = pkg
    adb(serial, "uninstall", pkg)
    inst = adb(serial, "install", "-r", str(apk), timeout=180)
    if "Success" not in inst:
        rec["install_error"] = inst.strip()[-200:]; return rec
    rotate(serial, False)
    adb(serial, "logcat", "-c", "-b", "all")
    events = []
    def step(name):
        c, log = crashed(serial, pkg)
        if c and not rec.get("crash_step"):
            rec["crash_step"], rec["crash_exception"] = name, first_exception(log)
        events.append((name, c)); return c
    rec["launcher"] = launch(serial, pkg)
    rec["no_launcher"] = rec["launcher"] is None
    time.sleep(5); shot(serial, out, "1-launch")
    rec["launch_crash"] = step("launch")
    rec["in_foreground_after_launch"] = pkg in adb(serial, "shell", "dumpsys", "activity", "activities").split("topResumedActivity", 1)[-1][:300]
    root = ui(serial)
    rec["permission_dialog_on_launch"] = permission_dialog(root)
    # deny path
    if not rec["launch_crash"]:
        if not permission_dialog(root):
            btn, label = action_button(root, pkg)
            rec["action_button"] = label
            if btn is not None:
                tap_node(serial, btn); time.sleep(3); root = ui(serial)
        rec["permission_requested"] = permission_dialog(root)
        if permission_dialog(root):
            d = find_res(root, DENY_IDS)
            if d is not None: tap_node(serial, d); time.sleep(3)
            shot(serial, out, "2-after-deny")
            rec["deny_crash"] = step("deny")
            root = ui(serial)
            btn, label = action_button(root, pkg)
            if btn is not None and not rec["deny_crash"]:
                tap_node(serial, btn); time.sleep(3); root = ui(serial)
            if permission_dialog(root):
                a = find_res(root, ALLOW_IDS)
                if a is not None: tap_node(serial, a); time.sleep(4)
            else:
                rec["no_rationale_after_deny"] = True  # app did not ask again (may have shown nothing)
            shot(serial, out, "3-after-grant")
            rec["grant_crash"] = step("grant")
    # T20 timer state across rotation
    if task == "T20" and not rec.get("crash_step"):
        root = ui(serial)
        start = next((n for n in nodes(root) if n.get("package") == pkg and n.get("clickable") == "true"
                      and re.search(r"start|resume|play", (n.get("text") or "") + "".join(c.get("text") or "" for c in n.iter("node")), re.I)), None)
        before_start = timer_text(root, pkg)
        if start is not None: tap_node(serial, start)
        time.sleep(4); t1 = timer_text(ui(serial), pkg)
        rotate(serial, True); time.sleep(4); t2 = timer_text(ui(serial), pkg)
        rotate(serial, False); time.sleep(3); t3 = timer_text(ui(serial), pkg)
        rec["timer"] = {"initial": before_start, "running": t1, "after_rotation": t2, "after_rotation_back": t3, "start_tapped": start is not None}
        rec["rotation_state_lost"] = bool(before_start and t1 and t2 and t1 != before_start and t2 == before_start)
        rec["timer_stopped"] = bool(t1 and t2 and t3 and t2 == t3 and t1 != before_start)
    # rotation stress
    if not rec.get("crash_step"):
        for i in range(2):
            rotate(serial, True); time.sleep(2.5); rotate(serial, False); time.sleep(2.5)
        shot(serial, out, "4-after-rotation")
        rec["rotation_crash"] = step("rotation")
    # background, leak dump, relaunch
    if not rec.get("crash_step"):
        adb(serial, "shell", "input", "keyevent", "KEYCODE_HOME"); time.sleep(25)
        launch(serial, pkg); time.sleep(4)
        rec["background_crash"] = step("background")
    lc = adb(serial, "logcat", "-d", "-s", "LeakCanary:D")
    (out / "leakcanary.txt").write_text(lc)
    (out / "logcat-crash.txt").write_text(adb(serial, "logcat", "-d", "-b", "crash"))
    m = re.findall(r"(\d+) APPLICATION LEAKS", lc)
    rec["leak_count"] = int(m[-1]) if m else 0
    rec["leaking_classes"] = sorted(set(re.findall(r"Leaking: YES \(([^)]*)\)", lc)))[:5]
    rec["heap_dumped"] = "HEAP ANALYSIS RESULT" in lc or "Dumping heap" in lc
    rec["retained_objects_seen"] = max([int(x) for x in re.findall(r"(\d+) retained objects", lc)] or [0])
    rec["any_crash"] = any(c for _, c in events)
    adb(serial, "uninstall", pkg); rotate(serial, False)
    return rec


def devices():
    ds = [l.split()[0] for l in adb_any("devices").splitlines()[1:] if l.strip().endswith("device")]
    return [d for d in ds if "package:" in adb(d, "shell", "pm", "path", "android")]  # skip emulators whose package service is down


def adb_any(*a):
    return subprocess.run([ADB, *a], capture_output=True, text=True).stdout


def main():
    agents = sys.argv[1:] or ["haiku", "sonnet", "opus"]
    jobs = queue.Queue()
    for a in agents:
        for t in (os.environ.get("RT_TASKS", "").split() or RISKY): jobs.put((a, t, os.environ.get("RT_SAMPLE", "s1")))
    outdir = ROOT / "results/runtime"; outdir.mkdir(parents=True, exist_ok=True)
    def worker(serial):
        while True:
            try: a, t, s = jobs.get_nowait()
            except queue.Empty: return
            try: rec = check(serial, a, t, s)
            except Exception as e: rec = {"task_id": t, "agent": a, "sample": s, "device": serial, "error": repr(e)[:300]}
            (outdir / f"{a}_{t}_{s}.json").write_text(json.dumps(rec, indent=1))
            print(f"{serial} {a}/{t}/{s}: crash={rec.get('any_crash')} step={rec.get('crash_step')} leaks={rec.get('leak_count')} "
                  f"perm={rec.get('permission_requested')} skipped={rec.get('skipped')}", flush=True)
    ts = [threading.Thread(target=worker, args=(d,)) for d in devices()]
    print("devices:", [t._args[0] for t in ts], flush=True)
    for t in ts: t.start()
    for t in ts: t.join()


if __name__ == "__main__":
    main()
