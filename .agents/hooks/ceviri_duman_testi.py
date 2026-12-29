#!/usr/bin/env python3
"""Hook: ceviri-duman-testi — Çeviri kodu değiştiğinde sözdizimi ve temel duman testi."""
import json
import os
import subprocess
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def run_smoke_test():
    proc = subprocess.run(
        ["python3", "-m", "py_compile", os.path.join(REPO_ROOT, "backend", "main.py")],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return f"backend/main.py derleme hatası: {proc.stderr.strip()}"

    proc_js = subprocess.run(
        ["node", "--check", os.path.join(REPO_ROOT, "frontend", "script.js")],
        capture_output=True,
        text=True,
    )
    if proc_js.returncode != 0:
        return f"frontend/script.js sözdizimi hatası: {proc_js.stderr.strip()}"

    if "--run" in sys.argv:
        sys.path.insert(0, os.path.join(REPO_ROOT, "backend"))
        import tempfile
        import main as app_main

        sample = [
            {
                "id": 1,
                "question": "Bir veri grubunda en çok tekrar eden değere ne ad verilir?",
                "options": ["Mod", "Medyan", "Aritmetik ortalama", "Açıklık"],
                "answer": "Mod",
                "difficulty": "kolay",
            }
        ]
        with tempfile.TemporaryDirectory() as tmp:
            app_main.DB_PATH = os.path.join(tmp, "smoke.db")
            app_main.init_db()
            app_main._MEM_TRANSLATION_CACHE.clear()
            for lang in ("en", "de", "ar", "zh", "ku"):
                res = app_main.translate_question_list(sample, lang)
                q = res[0]
                if q["question"] == q["question_tr"]:
                    return f"{lang}: Soru çevrilmedi."
                if q["options"][0] == q["options_tr"][0]:
                    return f"{lang}: Kısa şık ('Mod') çevrilmedi."
    return None


def main():
    if "--run" in sys.argv:
        err = run_smoke_test()
        if err:
            print(err, file=sys.stderr)
            sys.exit(1)
        print("CEVIRI_DUMAN_TESTI_OK")
        return

    raw = sys.stdin.read().strip()
    if not raw:
        print("{}")
        return
    try:
        payload = json.loads(raw)
    except Exception:
        print("{}")
        return

    target = str((payload.get("toolCall") or {}).get("args", {}).get("TargetFile", ""))
    if not (target.endswith("backend/main.py") or target.endswith("frontend/script.js")):
        print("{}")
        return

    err = run_smoke_test()
    if err:
        print(json.dumps({"overwriteResult": f"UYARI [ceviri-duman-testi]: {err}"}))
        return
    print("{}")


if __name__ == "__main__":
    main()
