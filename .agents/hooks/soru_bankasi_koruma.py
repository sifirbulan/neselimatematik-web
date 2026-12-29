#!/usr/bin/env python3
"""Hook: soru-bankasi-koruma — backend/questions.json şema ve bütünlük doğrulaması."""
import json
import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
QUESTIONS_PATH = os.path.join(REPO_ROOT, "backend", "questions.json")


def expected_option_count(level_key: str) -> int:
    low = level_key.lower()
    if low.startswith("ilkokul_"):
        return 3
    if low.startswith("ortaokul_"):
        return 4
    return 5


def validate_questions(path: str):
    errors = []
    if not os.path.exists(path):
        return [f"Dosya bulunamadı: {path}"]
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        return [f"JSON parse hatası: {exc}"]

    if not isinstance(data, dict):
        return ["Kök JSON nesnesi dict olmalıdır."]

    for level, items in data.items():
        if not isinstance(items, list):
            continue
        exp_opts = expected_option_count(level)
        seen_q = set()
        for idx, q in enumerate(items):
            if not isinstance(q, dict):
                errors.append(f"{level}[{idx}]: Soru nesnesi dict değil.")
                continue
            q_text = str(q.get("question", "")).strip()
            ans = str(q.get("answer", "")).strip()
            opts = q.get("options")
            if not q_text:
                errors.append(f"{level}[{idx}]: Boş soru metni.")
            if q_text in seen_q:
                errors.append(f"{level}[{idx}]: Tekrar eden soru metni.")
            seen_q.add(q_text)
            if not isinstance(opts, list) or len(opts) != exp_opts:
                errors.append(f"{level}[{idx}]: Şık sayısı {exp_opts} olmalı.")
            else:
                opt_strs = [str(o).strip() for o in opts]
                if ans not in opt_strs:
                    errors.append(f"{level}[{idx}]: Doğru cevap şıklarda yok.")
                if len(set(opt_strs)) != len(opt_strs):
                    errors.append(f"{level}[{idx}]: Tekrar eden şık var.")
            if len(errors) >= 20:
                return errors
    return errors


def main():
    if "--check-all" in sys.argv:
        errs = validate_questions(QUESTIONS_PATH)
        if errs:
            for e in errs:
                print(e, file=sys.stderr)
            sys.exit(1)
        print("SORU_BANKASI_OK")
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
    if not target.endswith("questions.json"):
        print("{}")
        return

    errs = validate_questions(QUESTIONS_PATH)
    if errs:
        print(json.dumps({"overwriteResult": "UYARI [soru-bankasi-koruma]:\n" + "\n".join(errs)}))
        return
    print("{}")


if __name__ == "__main__":
    main()
