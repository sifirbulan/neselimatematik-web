#!/usr/bin/env python3
"""Hook: soru-bankasi-koruma — backend/questions.json şema, bütünlük ve kalite doğrulaması."""
import json
import os
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
QUESTIONS_PATH = os.path.join(REPO_ROOT, "backend", "questions.json")
LETTERS = "ABCDE"
FORMULA_DIST_RE = re.compile(r"^(\d*x[²³]?(/\d+)?(\s*[+\-]\s*\d*x)?\s*\+\s*C|x²\s*\+\s*y²\s*=\s*\d+|y\s*=\s*-?\d*x\s*[+\-]\s*\d+|x\s*[≤≥]\s*\d+|ln\|x\|\s*\+\s*C|e\^x\s*\+\s*C)$")


def expected_option_count(level_key: str) -> int:
    low = level_key.lower()
    if low.startswith("ilkokul_"):
        return 3
    if low.startswith("ortaokul_"):
        return 4
    return 5


def iter_level_questions(level_val):
    """Hem {level: [q, ...]} hem {level: {kolay: [...], orta: [...], zor: [...]}} yapısını tarar."""
    if isinstance(level_val, list):
        for idx, q in enumerate(level_val):
            yield f"[{idx}]", q
    elif isinstance(level_val, dict):
        for diff, qs in level_val.items():
            if isinstance(qs, list):
                for idx, q in enumerate(qs):
                    yield f".{diff}[{idx}]", q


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

    for level, level_val in data.items():
        exp_opts = expected_option_count(level)
        is_primary = level.lower().startswith("ilkokul_")
        seen_q = {}
        for subloc, q in iter_level_questions(level_val):
            loc = f"{level}{subloc}"
            if not isinstance(q, dict):
                errors.append(f"{loc}: Soru nesnesi dict değil.")
                continue
            q_text = str(q.get("question", "")).strip()
            ans = str(q.get("answer", "")).strip()
            opts = q.get("options")
            ak = q.get("answer_key")
            if not q_text:
                errors.append(f"{loc}: Boş soru metni.")
            if q_text in seen_q:
                errors.append(f"{loc}: Tekrar eden soru metni ({seen_q[q_text]}).")
            else:
                seen_q[q_text] = loc
            if not isinstance(opts, list) or len(opts) != exp_opts:
                errors.append(f"{loc}: Şık sayısı {exp_opts} olmalı.")
            else:
                opt_strs = [str(o).strip() for o in opts]
                if ans not in opt_strs:
                    errors.append(f"{loc}: Doğru cevap şıklarda yok.")
                if len(set(opt_strs)) != len(opt_strs):
                    errors.append(f"{loc}: Tekrar eden şık var.")
                if ak in LETTERS:
                    idx = LETTERS.index(ak)
                    if idx >= len(opt_strs) or opt_strs[idx] != ans:
                        errors.append(f"{loc}: answer_key ({ak}) doğru cevapla uyuşmuyor.")
                if is_primary and any(s.startswith("-") for s in opt_strs):
                    errors.append(f"{loc}: İlkokul sorusunda negatif şık var.")
                if not FORMULA_DIST_RE.search(ans) and not re.search(r"integral|∫|\+\s*c$|türev|f'\(|çember.*denklem|doğru.*denklem|eşitsizlik", q_text + " " + ans, re.I):
                    bad = [s for s in opt_strs if FORMULA_DIST_RE.search(s)]
                    if bad:
                        errors.append(f"{loc}: Metin cevaplı soruda alakasız formül çeldirici var ({bad[0]}).")
            if len(errors) >= 25:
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
