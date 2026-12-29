#!/usr/bin/env python3
"""Hook: iletisim-izin-ve-saat-kapisi — Öğrenci mesaj/arama işlemlerinde saat ve onay kapısı."""
import datetime
import json
import re
import sys

TR_TZ = datetime.timezone(datetime.timedelta(hours=3))
OUTREACH_RE = re.compile(
    r"(written-exams/notify-all|send[-_]?(sms|whatsapp|call)|netgsm|bulutfon|twilio|iletimerkezi)",
    re.IGNORECASE,
)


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
    if not OUTREACH_RE.search(cmd):
        print(json.dumps({"decision": "allow"}))
        return

    now_tr = datetime.datetime.now(TR_TZ)
    if not (9 <= now_tr.hour < 20):
        print(
            json.dumps(
                {
                    "decision": "deny",
                    "reason": (
                        f"[iletisim-izin-ve-saat-kapisi] Türkiye saati {now_tr.strftime('%H:%M')}. "
                        "Öğrenci/veli mesaj ve arama işlemleri yalnızca 09:00–20:00 aralığında yapılabilir."
                    ),
                }
            )
        )
        return

    print(
        json.dumps(
            {
                "decision": "ask",
                "reason": (
                    "[iletisim-izin-ve-saat-kapisi] Kayıtlı öğrenci/velilere dış iletişim "
                    "tetikleniyor; KVKK/veli izni ve RET listesi doğrulandıysa onaylayın."
                ),
            }
        )
    )


if __name__ == "__main__":
    main()
