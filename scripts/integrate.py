#!/usr/bin/env python3
"""Integrate one raw LLM answer into a copy of the harness template, with no logic fixes.

Usage: integrate.py <agent> <task_id> <sample>   e.g. integrate.py opus T04 s1
Writes projects/<agent>/<task>/<sample>/ and an integration.json record next to it.

Rules (documented in the pilot plan, Step 3):
- Files are placed at the path the model labelled. Paths without "app/" are rooted under app/.
- The build environment is fixed: root build, settings, wrapper, gradle.properties and plugin
  versions come from the template. Model root files and version catalogs are recorded, and the
  catalog is used only to resolve libs.* aliases the model's own build file references.
- From the model's app build file we take: plugin ids, dependency lines (non-test), and
  buildFeatures flags (viewBinding, dataBinding). Its android {} settings are not used.
- A full model manifest is used as-is. A fragment is merged into the template manifest.
- If no manifest declares a launcher activity, the harness adds one for the first Activity class
  found (needed for the runtime check) and records missing_launcher = 1.
"""
import json, re, shutil, sys, tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "template"
MARKER = re.compile(r'^\s*(?:\*\*|`|#+\s)?\s*(?://|#|<!--|/\*+|\*|--)?\s*\**\s*File:\s*`?([^\s`*<>]+)`?\s*(.*)$', re.I)
FENCE = re.compile(r'^\s*```')
TEMPLATE_PLUGINS = {"com.android.application", "org.jetbrains.kotlin.android", "org.jetbrains.kotlin.plugin.compose"}
PLUGIN_ALIASES = {
    "kotlin-android": "org.jetbrains.kotlin.android", "kotlin-kapt": "org.jetbrains.kotlin.kapt",
    "kotlin-parcelize": "org.jetbrains.kotlin.plugin.parcelize", "kotlinx-serialization": "org.jetbrains.kotlin.plugin.serialization",
    "android": "org.jetbrains.kotlin.android", "kapt": "org.jetbrains.kotlin.kapt", "parcelize": "org.jetbrains.kotlin.plugin.parcelize",
    "plugin.serialization": "org.jetbrains.kotlin.plugin.serialization", "plugin.compose": "org.jetbrains.kotlin.plugin.compose",
    "dagger.hilt.android.plugin": "com.google.dagger.hilt.android", "com.android.application": "com.android.application",
}
KEEP_CONFIGS = ("implementation", "api", "kapt", "ksp", "annotationProcessor", "debugImplementation", "compileOnly", "runtimeOnly", "coreLibraryDesugaring")


def parse_files(text):
    """Split an answer into (path, note, content) using '// File: path' markers inside or outside fences."""
    out, cur, buf = [], None, []
    pre, in_fence, fence_at = [], False, 0  # lines of the current fence that came before its marker
    for line in text.splitlines():
        m = MARKER.match(line)
        if m and ("/" in m.group(1) or "." in m.group(1)):
            # Lines between the fence opening and the marker (e.g. an <?xml ...?> declaration written above an
            # XML-comment marker) belong to the new file, not the previous one.
            carry = buf[fence_at:] if (in_fence and cur) else (pre if in_fence else [])
            if cur: out.append((cur[0], cur[1], buf[:fence_at] if in_fence else buf))
            cur, buf = (m.group(1).strip().rstrip(":"), m.group(2).strip(" -*>")), list(carry)
            pre, fence_at = [], 0
            continue
        if FENCE.match(line):
            in_fence = not in_fence
            fence_at, pre = len(buf), []
            continue
        if cur is None:
            if in_fence: pre.append(line)
            continue
        buf.append(line)
    if cur: out.append((cur[0], cur[1], buf))
    files = []
    for path, note, lines in out:
        while lines and not lines[0].strip(): lines.pop(0)
        while lines and not lines[-1].strip(): lines.pop()
        content = "\n".join(lines)
        if content.rstrip().endswith("-->") and content.count("<!--") < content.count("-->"):
            content = content.rstrip()[:-3]
        files.append((path, note, content + "\n"))
    return files


def norm_path(p, content):
    p = p.strip().lstrip("./")
    if p.startswith(("app/", "gradle/")) or p in ("build.gradle.kts", "build.gradle", "settings.gradle.kts", "settings.gradle", "gradle.properties"):
        return p
    if p.startswith("src/"):
        return "app/" + p
    if p.endswith(".kt") and "/" not in p:
        pkg = re.search(r'^\s*package\s+([\w.]+)', content, re.M)
        return f"app/src/main/java/{pkg.group(1).replace('.', '/') if pkg else 'com/example/app'}/{p}"
    if p == "AndroidManifest.xml":
        return "app/src/main/AndroidManifest.xml"
    return "app/" + p


def catalog(texts):
    """libs.* alias -> coordinate or plugin id, from any model-supplied libs.versions.toml."""
    libs, plugins = {}, {}
    for t in texts:
        try:
            d = tomllib.loads(t)
        except Exception:
            # fragments such as '[libraries] additions' may fail; try section by section
            d = {}
            for sec in re.split(r'(?m)^(?=\[)', t):
                try: d.update(tomllib.loads(sec))
                except Exception: pass
        vers = d.get("versions", {})
        for k, v in d.get("libraries", {}).items():
            key = k.replace("-", ".").replace("_", ".")
            if isinstance(v, str):
                libs[key] = v
            elif isinstance(v, dict):
                mod = v.get("module") or f'{v.get("group")}:{v.get("name")}'
                ver = v.get("version")
                if isinstance(ver, dict): ver = vers.get(ver.get("ref"))
                elif "version.ref" in v: ver = vers.get(v["version.ref"])
                elif isinstance(v.get("version"), str): ver = v["version"]
                ref = v.get("version", {}) if isinstance(v.get("version"), dict) else {}
                if ver is None and "ref" in ref: ver = vers.get(ref["ref"])
                libs[key] = f"{mod}:{ver}" if ver else mod
        for k, v in d.get("plugins", {}).items():
            key = k.replace("-", ".").replace("_", ".")
            plugins[key] = v.get("id") if isinstance(v, dict) else str(v).split(":")[0]
    return libs, plugins


def block(text, name):
    """Return the inside of the first top-level `name { ... }` block."""
    m = re.search(r'(?m)^\s*' + re.escape(name) + r'\s*\{', text)
    if not m: return None
    i, depth = m.end(), 1
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0); i += 1
    return text[m.end():i - 1]


def gradle_parts(text, libs, plugin_cat, log):
    plugins, deps, feats = [], [], []
    variables = dict(re.findall(r'(?m)^\s*val\s+(\w+)\s*=\s*"([^"]+)"', text))
    variables.update(re.findall(r'(?m)^\s*def\s+(\w+)\s*=\s*["\']([^"\']+)["\']', text))
    pb = block(text, "plugins") or ""
    for m in re.finditer(r'id\s*\(?\s*["\']([\w.\-]+)["\']|kotlin\s*\(\s*["\']([\w.\-]+)["\']\s*\)|alias\s*\(\s*libs\.plugins\.([\w.]+)\s*\)', pb):
        pid = m.group(1) or (m.group(2) and ("org.jetbrains.kotlin." + m.group(2) if "." not in m.group(2) or m.group(2).startswith("plugin.") else m.group(2)))
        if m.group(3):
            pid = plugin_cat.get(m.group(3))
            if not pid: log["unresolved_aliases"].append("plugins." + m.group(3)); continue
        pid = PLUGIN_ALIASES.get(pid, pid)
        if pid.startswith("org.jetbrains.kotlin.") and pid.count(".") == 3 and pid.split(".")[-1] in ("kapt", "parcelize", "serialization", "compose"):
            pid = {"kapt": "org.jetbrains.kotlin.kapt", "parcelize": "org.jetbrains.kotlin.plugin.parcelize",
                   "serialization": "org.jetbrains.kotlin.plugin.serialization", "compose": "org.jetbrains.kotlin.plugin.compose"}[pid.split(".")[-1]]
        if pid not in TEMPLATE_PLUGINS and pid not in plugins: plugins.append(pid)
    for line in re.findall(r'(?m)^\s*apply\s+plugin:\s*["\']([\w.\-]+)["\']', text):
        pid = PLUGIN_ALIASES.get(line, line)
        if pid not in TEMPLATE_PLUGINS and pid not in plugins: plugins.append(pid)
    db = block(text, "dependencies") or ""
    platform_vars = {}
    for name, inner in re.findall(r'(?m)^\s*val\s+(\w+)\s*=\s*platform\s*\((.+)\)\s*$', db):
        inner = inner.strip()
        m = re.fullmatch(r'libs\.([\w.]+)', inner)
        if m and libs.get(m.group(1)): inner = f'"{libs[m.group(1)]}"'
        if inner.startswith(('"', "'")): platform_vars[name] = '"' + inner.strip('"\'') + '"'
    for raw in db.splitlines():
        s = raw.split("//")[0].strip()
        if not s.startswith(KEEP_CONFIGS): continue
        cfg = re.match(r'(\w+)', s).group(1)
        if cfg not in KEEP_CONFIGS: continue
        arg = s[len(cfg):].strip()
        if arg.startswith("(") and arg.endswith(")"): arg = arg[1:-1].strip()
        def res_alias(a):
            a = a.strip()
            m = re.fullmatch(r'libs\.([\w.]+)', a)
            if m:
                key = m.group(1)
                coord = libs.get(key)
                if not coord:
                    log["unresolved_aliases"].append(key); return None
                return f'"{coord}"'
            m = re.fullmatch(r'["\']([^"\']+)["\']', a)
            if m:
                c = m.group(1)
                c = re.sub(r'\$\{?(\w+)\}?', lambda v: variables.get(v.group(1), v.group(0)), c)
                return f'"{c}"'
            return None
        if re.fullmatch(r'\w+', arg) and arg in platform_vars:
            deps.append(f'    {cfg}(platform({platform_vars[arg]}))'); continue
        pm = re.fullmatch(r'platform\s*\((.+)\)', arg)
        if pm:
            inner = res_alias(pm.group(1))
            if inner: deps.append(f'    {cfg}(platform({inner}))')
            continue
        r = res_alias(arg)
        if r: deps.append(f"    {cfg}({r})")
        elif arg.startswith("project("): log["skipped_dep_lines"].append(s)
        else: log["skipped_dep_lines"].append(s)
    for flag in ("viewBinding", "dataBinding"):
        if re.search(flag + r'\s*(=\s*)?true', text): feats.append(f"        {flag} = true")
    ns = re.search(r'namespace\s*=?\s*["\']([\w.]+)["\']', text)
    # Build-time values the code depends on (BuildConfig fields, generated resources, manifest placeholders).
    extra = []
    log.setdefault("build_config_substituted", [])
    for m in re.finditer(r'(?m)^\s*(buildConfigField|resValue)\b\s*(\(?)', text):
        name, paren = m.group(1), m.group(2)
        if paren:  # Kotlin DSL call, possibly spread over several lines: take the balanced argument list
            raw_args, _ = call_args(text, m.end())
        else:  # Groovy form: rest of the line
            raw_args = text[m.end():text.find("\n", m.end())]
        args = split_args(raw_args)
        if len(args) != 3: log["skipped_dep_lines"].append(f"{name}({raw_args.strip()})"); continue
        # A value computed in the model's own build script (a local val, a property lookup) cannot be carried over
        # without its build logic; substitute a typed placeholder and log it rather than break the build.
        val = args[2]
        literal = re.fullmatch(r'"(?:[^"\\$]|\\.)*"|\'[^\']*\'', val)
        if not literal:
            ph = {"boolean": '"false"', "int": '"0"', "long": '"0L"'}.get(args[0].strip('"\'').lower(),
                 '"\\"https://example.com/\\""' if re.search(r"URL|HOST|ENDPOINT", args[1], re.I) else '"\\"\\""')
            log["build_config_substituted"].append(f"{name} {args[1]}: {val[:80]} -> {ph}")
            val = ph
        args = [a.replace("'", '"') if a.startswith("'") else a for a in args[:2]] + [val if not val.startswith("'") else '"' + val[1:-1].replace('"', '\\"') + '"']
        extra.append(f'        {name}({", ".join(args)})')
    for m in re.finditer(r'(?m)^\s*(manifestPlaceholders\s*(?:\[[^\]]+\]\s*=|\+=|=).+)$', text):
        extra.append("        " + m.group(1).strip())
    android_extra = []
    if re.search(r'isCoreLibraryDesugaringEnabled\s*=\s*true|coreLibraryDesugaringEnabled\s*(=\s*)?true', text):
        android_extra.append("    compileOptions { isCoreLibraryDesugaringEnabled = true }")
    pk = block(text, "packaging") or block(text, "packagingOptions")
    if pk: android_extra.append("    packaging {" + pk + "}")
    log["build_config_lines"] = len(extra)
    return plugins, deps, feats, (ns.group(1) if ns else None), list(dict.fromkeys(extra)), android_extra

def call_args(s, i=0, stop_at_close=True):
    """Lex from s[i] (just after an opening parenthesis) to its matching close.

    Understands quotes, escapes and Kotlin ${...} templates, so parentheses or commas inside strings and templates
    do not count. Returns (argument text, index after the closing parenthesis)."""
    stack, start = ["code"], i  # states: "code", "str:<quote>", "tpl" (inside ${...} in a string)
    depth = 1
    while i < len(s):
        c, st = s[i], stack[-1]
        if st.startswith("str:"):
            if c == "\\": i += 2; continue
            if c == "$" and s[i + 1:i + 2] == "{": stack.append("tpl"); i += 2; continue
            if c == st[4:]: stack.pop()
        else:
            if c in "\"'": stack.append("str:" + c)
            elif c == "{" and st == "tpl": stack.append("tpl")
            elif c == "}" and st == "tpl": stack.pop()
            elif st == "code" and len(stack) == 1:
                if c == "(": depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0: return s[start:i], i + 1
        i += 1
    return s[start:], len(s)


def split_args(s):
    """Split an argument list on top-level commas, using the same lexing rules as call_args."""
    out, cur, stack, depth, i = [], "", ["code"], 0, 0
    while i < len(s):
        c, st = s[i], stack[-1]
        if st.startswith("str:"):
            if c == "\\": cur += s[i:i + 2]; i += 2; continue
            if c == "$" and s[i + 1:i + 2] == "{": stack.append("tpl"); cur += "${"; i += 2; continue
            if c == st[4:]: stack.pop()
        else:
            if c in "\"'": stack.append("str:" + c)
            elif c == "{" and st == "tpl": stack.append("tpl")
            elif c == "}" and st == "tpl": stack.pop()
            elif len(stack) == 1:
                if c in "([{": depth += 1
                elif c in ")]}": depth -= 1
                elif c == "," and depth == 0: out.append(cur.strip()); cur = ""; i += 1; continue
        cur += c; i += 1
    if cur.strip(): out.append(cur.strip())
    return out


def main(agent, task, sample):
    raw = ROOT / "raw" / agent / task / f"{sample}.md"
    dest = ROOT / "projects" / agent / task / sample
    text = raw.read_text(encoding="utf-8", errors="replace")
    log = {"agent": agent, "task": task, "sample": sample, "files_labelled": 0, "files_placed": [], "ignored_root_files": [],
           "unresolved_aliases": [], "skipped_dep_lines": [], "missing_app_gradle": 0, "missing_manifest": 0,
           "missing_launcher": 0, "manifest_mode": None, "namespace": None, "plugins": [], "deps": 0,
           "answer_chars": len(text), "refusal_or_noncode": 0}
    files = parse_files(text)
    log["files_labelled"] = len(files)
    if dest.exists(): shutil.rmtree(dest)
    shutil.copytree(TEMPLATE, dest, ignore=shutil.ignore_patterns("build", ".gradle", ".kotlin", "*.tmpl"))
    (dest / "app/build.gradle.kts").unlink(missing_ok=True)
    (dest / "app/src/main/AndroidManifest.xml").unlink(missing_ok=True)
    if not files:
        log["refusal_or_noncode"] = 1
    placed = {}
    for path, note, content in files:
        placed.setdefault(norm_path(path, content), []).append((note, content))
    tomls = [c for p, v in placed.items() if p.endswith(".toml") for _, c in v]
    libs, plugin_cat = catalog(tomls)
    app_gradle_txt = "\n".join(c for p, v in placed.items() if re.fullmatch(r'app/build\.gradle(\.kts)?', p) for _, c in v)
    if not app_gradle_txt:
        # some answers put module dependencies in a root-level or unlabelled build file
        app_gradle_txt = "\n".join(c for p, v in placed.items() if re.fullmatch(r'build\.gradle(\.kts)?', p) for _, c in v if "dependencies" in c)
        log["missing_app_gradle"] = 1
    plugins, deps, feats, ns, extra, android_extra = gradle_parts(app_gradle_txt, libs, plugin_cat, log)
    if not deps: log["missing_app_gradle"] = 1 if not app_gradle_txt else log["missing_app_gradle"]
    manifests = [c for p, v in placed.items() if p.endswith("AndroidManifest.xml") for _, c in v]
    kt_files = {p: c for p, v in placed.items() if p.endswith((".kt", ".java")) for _, c in v}
    if not ns:
        m = re.search(r'package\s*=\s*"([\w.]+)"', "\n".join(manifests))
        rimports = re.findall(r'(?m)^import\s+([\w.]+)\.R\s*$', "\n".join(kt_files.values()))
        pkgs = re.findall(r'(?m)^\s*package\s+([\w.]+)', "\n".join(kt_files.values()))
        if rimports: ns = max(set(rimports), key=rimports.count)
        elif m: ns = m.group(1)
        elif pkgs: ns = min(pkgs, key=len)
        else: ns = "com.example.app"
    log["namespace"] = ns
    # write the merged app build file
    tmpl = (TEMPLATE / "app/build.gradle.kts.tmpl").read_text()
    appid = re.sub(r'[^a-z0-9]', '', f"{agent}{task}{sample}".lower())
    gb = (tmpl.replace("@@NAMESPACE@@", ns).replace("@@APPID@@", appid)
          .replace("//@@MODEL_PLUGINS@@", "\n".join(f'    id("{p}")' for p in plugins))
          .replace("//@@MODEL_DEPS@@", "\n".join(dict.fromkeys(deps)))
          .replace("//@@MODEL_FEATURES@@", "\n".join(feats)))
    gb = gb.replace('        versionName = "1.0"\n', '        versionName = "1.0"\n' + "".join(e + "\n" for e in extra), 1)
    if android_extra:
        gb = gb.replace("    lint {", "\n".join(android_extra) + "\n    lint {", 1)
    # The Compose compiler plugin needs the Compose runtime on the classpath. Apply it (and the compose build
    # feature) only when the answer itself uses Compose; an XML-views answer must not fail because of the template.
    uses_compose = any("androidx.compose" in v[-1][1] for k, v in placed.items() if k.endswith(".kt")) \
        or any("compose" in d for d in deps)
    if not uses_compose:
        gb = gb.replace('    id("org.jetbrains.kotlin.plugin.compose")\n', "").replace("        compose = true\n", "")
    log["uses_compose"] = uses_compose
    (dest / "app/build.gradle.kts").write_text(gb)
    log["plugins"], log["deps"] = plugins, len(set(deps))
    # place source and resource files
    for p, versions in placed.items():
        note, content = versions[-1]
        if re.fullmatch(r'(app/)?build\.gradle(\.kts)?|settings\.gradle(\.kts)?|gradle\.properties|gradle/.*|app/proguard-rules\.pro', p) or p.endswith(".toml"):
            log["ignored_root_files"].append(p); continue
        if p.endswith("AndroidManifest.xml"): continue
        if p.startswith("app/") and "/build/" not in p:
            out = dest / p
            out.parent.mkdir(parents=True, exist_ok=True)
            if p.endswith(".xml") and "res/values" in p and (len(versions) > 1 or out.exists()):
                # values files are merged into the template's (as when pasting into an existing project); model wins on a name clash
                base = [out.read_text()] if out.exists() else []
                content = merge_values(base + [c for _, c in versions])
            out.write_text(content)
            log["files_placed"].append(p)
    # manifest
    mtmpl = (TEMPLATE / "app/src/main/AndroidManifest.xml.tmpl").read_text()
    full = [m for m in manifests if "<manifest" in m and "<application" in m]
    if full:
        mtxt = full[-1]; log["manifest_mode"] = "model_full"
    else:
        frag = "\n".join(manifests)
        top = "\n".join(re.findall(r'(?s)(<uses-permission[^>]*?/>|<uses-feature[^>]*?/>|<permission[^>]*?/>|<queries>.*?</queries>|<uses-permission-sdk-23[^>]*?/>)', frag))
        app = "\n".join(re.findall(r'(?s)(<(?:activity|service|receiver|provider)\b.*?(?:/>|</(?:activity|service|receiver|provider)>))', frag))
        meta = "\n".join(re.findall(r'(?s)(<meta-data[^>]*?/>)', re.sub(r'(?s)<(activity|service|receiver|provider)\b.*?</\1>', '', frag)))
        mtxt = mtmpl.replace("<!--@@MODEL_MANIFEST_TOP@@-->", top).replace("<!--@@MODEL_MANIFEST_APP@@-->", app + "\n" + meta)
        log["manifest_mode"] = "fragment_merged" if manifests else "template_only"
        if not manifests: log["missing_manifest"] = 1
    if "android.intent.category.LAUNCHER" not in mtxt:
        act = None
        for p, c in kt_files.items():
            m = re.search(r'class\s+(\w+)\s*(?:\([^)]*\))?\s*:\s*(?:ComponentActivity|AppCompatActivity|FragmentActivity|Activity)\b', c)
            if m:
                pkg = re.search(r'(?m)^\s*package\s+([\w.]+)', c)
                act = (pkg.group(1) + "." if pkg else "") + m.group(1)
                if m.group(1) == "MainActivity": break
        if act:
            entry = f'<activity android:name="{act}" android:exported="true"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity>'
            mtxt = re.sub(r'(?s)(<application\b[^>]*?(?<!/)>)', lambda m: m.group(1) + "\n        " + entry, mtxt, count=1)
            log["missing_launcher"] = 1
            log["launcher_added"] = act
    (dest / "app/src/main/AndroidManifest.xml").write_text(mtxt)
    log["kotlin_files"] = len(kt_files)
    log["kotlin_loc"] = sum(len([l for l in c.splitlines() if l.strip()]) for c in kt_files.values())
    (dest / "integration.json").write_text(json.dumps(log, indent=1))
    return log


def merge_values(contents):
    items = {}
    rx = r'(?s)(<(string|color|dimen|style|bool|integer|plurals|string-array|array|integer-array|attr|declare-styleable)\b[^>]*?(?:/>|>.*?</\2>))'
    for c in contents:
        for whole, tag in re.findall(rx, c):
            name = re.search(r'name="([^"]+)"', whole)
            items[(tag, name.group(1) if name else whole)] = whole
    return '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    ' + "\n    ".join(items.values()) + "\n</resources>\n"


if __name__ == "__main__":
    r = main(*sys.argv[1:4])
    print(json.dumps({k: r[k] for k in ("agent", "task", "sample", "files_labelled", "kotlin_files", "deps", "plugins", "manifest_mode", "missing_launcher", "unresolved_aliases")}))
