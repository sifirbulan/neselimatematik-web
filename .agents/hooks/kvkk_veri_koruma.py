#!/usr/bin/env python3
"""Hook: kvkk-veri-koruma — Öğrenci/veli kişisel verilerinin ve gizli anahtarların sızmasını önler."""
import json
import re
import sys

SENSITIVE_CMD_RE = re.compile(
    r"(git\s+add\s+.*\.db\b|git\s+add\s+.*\.env\b|cat\s+.*\.env\b|/opt/antigravity/tokens)",
    re.IGNORECASE,
)
TR_PHONE_RE = re.compile(r"\+90\s?5\d{2}\s?\d{3}\s?\d{2}\s?\d{2}")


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

    tc = payload.get("toolCall") or {}
    name = str(tc.get("name", ""))
    args = tc.get("args") or {}

    if name == "run_command":
        cmd = str(args.get("CommandLine", ""))
        if SENSITIVE_CMD_RE.search(cmd):
            print(
                json.dumps(
                    {
                        "decision": "deny",
                        "reason": "[kvkk-veri-koruma] Veritabanı, .env veya token dosyalarının okunması/eklenmesi engellendi.",
                    }
                )
            )
            return

    if name in ("write_to_file", "replace_file_content"):
        target = str(args.get("TargetFile", ""))
        content = str(args.get("CodeContent") or args.get("ReplacementContent") or "")
        # Yalnızca örnek placeholder olmayan gerçek TR telefon numarası yazımını uyar
        if not target.endswith("index.html") and TR_PHONE_RE.search(content):
            print(
                json.dumps(
                    {
                        "decision": "ask",
                        "reason": "[kvkk-veri-koruma] Dosya içeriğinde telefon numarası tespit edildi; gerçek öğrenci/veli verisi olmadığından emin olun.",
                    }
                )
            )
            return

    print(json.dumps({"decision": "allow"}))


if __name__ == "__main__":
    main()
