#!/bin/zsh
# Live demo: one task end to end, using results already produced by the pilot (no new generation needed).
#   ./scripts/demo.sh [agent] [task]        default: opus T20  (the timer whose ViewModel crashes at launch)
# Steps shown: the prompt -> the raw answer -> build -> Lint/detekt findings -> emulator run -> one-round repair -> re-check.
set -u
cd "${0:A:h}/.."
A=${1:-opus}; T=${2:-T20}
ADB="${ADB:-${ANDROID_HOME:-$HOME/Library/Android/sdk}/platform-tools/adb}"
DEV=$($ADB devices | awk 'NR>1 && $2=="device"{print $1; exit}')
pause() { print -P "\n%F{cyan}== $1%f"; read -s -k "?(press any key)"; echo; }

pause "1. The prompt given to $A for $T"
python3 -I -c "import json;print(json.load(open('scripts/tasks.json'))['$T']['prompt'])"

pause "2. The raw answer, saved unedited (first 40 lines)"
head -40 raw/$A/$T/s1.md; echo "... ($(wc -l < raw/$A/$T/s1.md) lines in total)"

pause "3. Integrate into the blank template and build it (Gradle + Android Lint + detekt)"
python3 -I scripts/run_sample.py $A $T s1

pause "4. What the static tools found"
python3 -I -c "
import json;d=json.load(open('results/samples/${A}_${T}_s1.json'))
print('compiles as-is:',d['compiles_as_is'],'| actionable issues:',d['actionable_count'],'| by category:',d['by_category'])
for i in d['issues']:
    if i['category'] not in ('style','dependencies','harness'): print(f\"  [{i['tool']} {i['id']}] {i['file']}:{i.get('line')}  {i['message'][:90]}\")"

pause "5. Run it on the emulator ($DEV): launch, permissions, rotation, background, LeakCanary"
APK=projects/$A/$T/s1/app/build/outputs/apk/debug/app-debug.apk
PKG="pilot.$(echo "${A}${T}s1" | tr 'A-Z' 'a-z' | tr -cd 'a-z0-9')"
$ADB -s $DEV install -r $APK >/dev/null && $ADB -s $DEV logcat -c -b crash
ACT=$($ADB -s $DEV shell cmd package query-activities --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER $PKG | grep "^$PKG/" | grep -vi leakcanary | head -1 | tr -d '\r')
$ADB -s $DEV shell am start -W -n "$ACT" >/dev/null; sleep 5
if $ADB -s $DEV logcat -d -b crash | grep -q "FATAL EXCEPTION"; then
  print -P "%F{red}CRASH:%f $($ADB -s $DEV logcat -d -b crash | grep -m1 -E 'Exception|Error')"
else
  print -P "%F{green}No crash on launch.%f Rotate the device now to check state."
fi

pause "6. One-round repair: the analyser findings are fed back to the same model (prompt shown in repair/$A/$T/)"
head -c 600 repair/$A/$T/feedback-prompt.md | tail -c 300; echo " ..."
echo "\nRepaired answer: raw/$A/$T/r1.md"

pause "7. Re-check the repaired answer"
python3 -I scripts/run_sample.py $A $T r1
python3 -I -c "
import json;b=json.load(open('results/samples/${A}_${T}_s1.json'));a=json.load(open('results/samples/${A}_${T}_r1.json'))
print(f\"actionable issues: {b['actionable_count']} -> {a['actionable_count']} | compiles: {b['compiles_as_is']} -> {a['compiles_as_is']}\")"
[ -f results/runtime/${A}_${T}_r1.json ] && python3 -I -c "
import json;r=json.load(open('results/runtime/${A}_${T}_r1.json'));print('runtime after repair: crash =',r.get('any_crash'),'|',r.get('crash_exception') or 'no exception')"

pause "8. Pilot summary across all tasks and models"
sed -n '/## Static quality/,/### Actionable/p' results/summary.md
