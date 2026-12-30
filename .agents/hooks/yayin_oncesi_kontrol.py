#!/usr/bin/env python3
"""Hook: yayin-oncesi-kontrol — Cloud Run yayını öncesi sözdizimi ve sw.js kontrolü."""
import json
import os
import subprocess
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def run_checks():
    checks = [
        ["python3", "-m", "py_compile", os.path.join(REPO_ROOT, "backend", "main.py")],
        ["python3", "-m", "py_compile", os.path.join(REPO_ROOT, "backend", "pdf_report.py")],
        ["python3", "-m", "py_compile", os.path.join(REPO_ROOT, "backend", "ai_advisor.py")],
        ["python3", "-m", "py_compile", os.path.join(REPO_ROOT, "backend", "web_push.py")],
        ["python3", "-m", "py_compile", os.path.join(REPO_ROOT, "backend", "tymm_engine.py")],
        ["python3", "-m", "py_compile", os.path.join(REPO_ROOT, "backend", "firestore_sync.py")],
        ["node", "--check", os.path.join(REPO_ROOT, "frontend", "script.js")],
        ["node", "--check", os.path.join(REPO_ROOT, "frontend", "translations.js")],
        ["node", "--check", os.path.join(REPO_ROOT, "frontend", "sw.js")],
    ]
    for cmd in checks:
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            return f"Sözdizimi hatası ({' '.join(cmd)}): {(proc.stderr or proc.stdout).strip()}"

    vendor_dir = os.path.join(REPO_ROOT, "vendor")
    if os.path.isdir(vendor_dir) and not os.path.isdir(os.path.join(vendor_dir, "pysqlite3")):
        return "vendor/ içinde pysqlite3 eksik (Cloud Run python313 için pysqlite3-binary gereklidir)."

    diff = subprocess.run(
        ["git", "-C", REPO_ROOT, "diff", "--name-only"],
        capture_output=True,
        text=True,
    )
    changed = [line.strip() for line in diff.stdout.splitlines() if line.strip()]
    frontend_changed = any(
        f.startswith("frontend/") and f != "frontend/sw.js" for f in changed
    )
    if frontend_changed and "frontend/sw.js" not in changed:
        return "frontend/ dosyaları değişmiş ancak frontend/sw.js CACHE_NAME sürümü artırılmamış."

    # Stacking-context ve dropdown güvenlik kontrolü
    html_path = os.path.join(REPO_ROOT, "frontend", "index.html")
    css_path = os.path.join(REPO_ROOT, "frontend", "style.css")
    js_path = os.path.join(REPO_ROOT, "frontend", "script.js")
    if os.path.exists(html_path) and os.path.exists(css_path):
        html_txt = open(html_path, encoding="utf-8").read()
        css_txt = open(css_path, encoding="utf-8").read()
        if 'id="userAccountMenu"' in html_txt:
            import re
            m = re.search(r"\.language-switcher\.top-mini-bar\s*\{[^}]*z-index:\s*(\d+)", css_txt, re.S)
            if not m or int(m.group(1)) <= 10:
                return ".language-switcher.top-mini-bar z-index değeri >10 olmalı (açılır menü <section> altında kalır)."
    if os.path.exists(js_path):
        js_txt = open(js_path, encoding="utf-8").read()
        if "e.target !== userGreeting" in js_txt:
            return "script.js içinde 'e.target !== userGreeting' yerine '!userGreeting.contains(e.target)' kullanılmalı."
    return None


def main():
    raw = sys.stdin.read().strip()
    if not raw:
        print(json.dumps({"decision": "allow"}))
        return
    try:
        payload = json.loads(raw)
    except Exception:
        print(json.dumps({"decision": "allow"}))
        return

    cmd = str((payload.get("toolCall") or {}).get("args", {}).get("CommandLine", ""))
    if "run deploy" not in cmd:
        print(json.dumps({"decision": "allow"}))
        return

    err = run_checks()
    if err:
        print(json.dumps({"decision": "deny", "reason": f"[yayin-oncesi-kontrol] {err}"}))
        return
    print(json.dumps({"decision": "allow"}))


if __name__ == "__main__":
    main()
