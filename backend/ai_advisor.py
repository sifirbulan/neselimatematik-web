import json
import os
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

LESSON_INTENT_KEYWORDS = (
    "ders",
    "deneme",
    "özel ders",
    "ozel ders",
    "grup dersi",
    "kayıt",
    "kayit",
    "başlamak",
    "baslamak",
    "ücret",
    "ucret",
    "fiyat",
    "paket",
    "randevu",
    "uzman",
    "öğretmen",
    "ogretmen",
    "görüşmek",
    "gorusmek",
    "takviye",
    "katılmak",
    "katilmak",
    "lesson",
    "trial",
    "tutor",
    "enroll",
    "register",
    "price",
    "teacher",
    "expert",
    "unterricht",
    "nachhilfe",
    "probestunde",
    "lehrer",
    "waney",
    "mamoste",
    "درس",
    "دروس",
    "تجريبي",
    "معلم",
    "خبير",
    "课程",
    "试听",
    "老师",
    "一对一",
)

NURTURE_ONLY_KEYWORDS = (
    "sadece pdf",
    "sadece bilgi",
    "şimdilik istemiyorum",
    "simdilik istemiyorum",
    "daha sonra",
    "sadece merak",
    "gerek yok",
    "hayır",
    "hayir",
    "just pdf",
    "only pdf",
    "later",
    "no thanks",
    "nur pdf",
    "nur info",
    "später",
    "nein",
    "tenê pdf",
    "فقط pdf",
    "لاحقا",
    "لا شكرا",
    "只要pdf",
    "稍后",
    "不用了",
)

GOAL_OPTIONS = [
    "Okul / Yazılı Destek",
    "LGS / YKS Sınav Hazırlığı",
    "Temel Matematik Güçlendirme",
    "Sadece Seviyemi Merak Ettim",
]

FORMAT_OPTIONS = [
    "Ücretsiz Deneme Dersi İstiyorum",
    "Birebir Özel Ders",
    "Küçük Grup Dersi",
    "Şimdilik Sadece PDF ve Bilgi",
]

SCHEDULE_OPTIONS = [
    "Hafta İçi Akşam (17:00-20:00)",
    "Hafta Sonu",
    "Esnek / Uzmanla Belirleyelim",
]


def is_gemini_configured() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def _extract_weak_area(exam_context: Dict[str, Any]) -> str:
    dstats = exam_context.get("difficulty_stats") or {}
    weakest_label = ""
    weakest_pct = 101
    for key, label in (("kolay", "temel/kolay"), ("orta", "orta düzey"), ("zor", "zor/yeni nesil")):
        st = dstats.get(key) or {}
        tot = int(st.get("total", 0) or 0)
        cor = int(st.get("correct", 0) or 0)
        if tot > 0:
            pct = round((cor / tot) * 100)
            if pct < weakest_pct:
                weakest_pct = pct
                weakest_label = f"{label} sorularda (%{pct})"
    return weakest_label


def _detect_slots_from_messages(messages: List[Dict[str, str]], prev_slots: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    slots: Dict[str, Any] = dict(prev_slots or {})
    user_texts = [str(m.get("content") or "").strip() for m in messages if m.get("role") == "user"]
    joined = " | ".join(user_texts).lower()

    # Hedef tespiti
    if not slots.get("goal"):
        for txt in user_texts:
            low = txt.lower()
            if any(k in low for k in ("lgs", "yks", "tyt", "ayt", "kpss", "dgs", "ales", "sınav", "sinav")):
                slots["goal"] = "Sınav Hazırlığı (LGS/YKS/Merkezi)"
            elif any(k in low for k in ("yazılı", "yazili", "okul", "not", "karne")):
                slots["goal"] = "Okul ve Yazılı Destek"
            elif any(k in low for k in ("temel", "eksik", "sıfır", "sifir", "güçlendir", "guclendir")):
                slots["goal"] = "Temel Matematik Güçlendirme"
            elif any(k in low for k in ("merak", "denedim", "sadece baktım")):
                slots["goal"] = "Seviye Merakı / Bilgi Alma"

    # Ders formatı tespiti
    if not slots.get("lesson_format"):
        for txt in user_texts:
            low = txt.lower()
            if "deneme" in low or "trial" in low:
                slots["lesson_format"] = "Ücretsiz Deneme Dersi"
            elif any(k in low for k in ("birebir", "özel ders", "ozel ders", "1-1", "tek")):
                slots["lesson_format"] = "Birebir Özel Ders"
            elif "grup" in low or "group" in low:
                slots["lesson_format"] = "Küçük Grup Dersi"
            elif any(k in low for k in NURTURE_ONLY_KEYWORDS):
                slots["lesson_format"] = "Şimdilik Sadece Bilgi / PDF"

    # Uygun zaman tespiti
    if not slots.get("availability"):
        for txt in user_texts:
            low = txt.lower()
            if any(k in low for k in ("hafta içi", "hafta ici", "akşam", "aksam", "17:", "18:", "19:", "20:")):
                slots["availability"] = "Hafta İçi Akşam"
            elif any(k in low for k in ("hafta sonu", "cumartesi", "pazar")):
                slots["availability"] = "Hafta Sonu"
            elif any(k in low for k in ("esnek", "fark etmez", "her gün", "uygunum", "belirleyelim")):
                slots["availability"] = "Esnek"

    # Ders niyeti kontrolü
    wants_lesson = False
    if slots.get("lesson_format") in {"Ücretsiz Deneme Dersi", "Birebir Özel Ders", "Küçük Grup Dersi"}:
        wants_lesson = True
    elif any(k in joined for k in LESSON_INTENT_KEYWORDS) and not any(k in joined for k in NURTURE_ONLY_KEYWORDS):
        wants_lesson = True
    slots["wants_lesson"] = wants_lesson

    nurture_only = (
        slots.get("lesson_format") == "Şimdilik Sadece Bilgi / PDF"
        or (any(k in joined for k in NURTURE_ONLY_KEYWORDS) and not wants_lesson)
    )
    slots["nurture_only"] = nurture_only
    return slots


def build_handoff_summary(exam_context: Dict[str, Any], slots: Dict[str, Any], messages: List[Dict[str, str]]) -> str:
    student_name = str(exam_context.get("student_name") or "Öğrenci").strip()
    level_label = str(exam_context.get("level_label") or exam_context.get("level") or "-").strip()
    group_name = str(exam_context.get("group_name") or "-").strip()
    score_pct = exam_context.get("score_pct", 0)
    net_score = exam_context.get("net_score", 0)
    c = exam_context.get("correct_count", 0)
    w = exam_context.get("wrong_count", 0)
    b = exam_context.get("blank_count", 0)
    goal = slots.get("goal") or "Belirtilmedi"
    fmt = slots.get("lesson_format") or "Uzmanla Belirlenecek"
    avail = slots.get("availability") or "Esnek"

    user_notes = [
        str(m.get("content") or "").strip()
        for m in messages
        if m.get("role") == "user" and str(m.get("content") or "").strip()
    ]
    short_notes = " / ".join(user_notes[-3:])[:220] if user_notes else "-"

    lines = [
        f"Öğrenci: {student_name}",
        f"Seviye: {level_label} | Grup: {group_name}",
        f"Sınav: {c}D / {w}Y / {b}B | Net: {net_score} (%{score_pct})",
        f"Hedef: {goal}",
        f"Ders Tercihi: {fmt}",
        f"Uygun Zaman: {avail}",
        f"Veli/Öğrenci Notu: {short_notes}",
    ]
    return "\n".join(lines)


_LANG_LABELS = {
    "tr": "Turkish",
    "en": "English",
    "ku": "Kurdish (Kurmanji)",
    "de": "German",
    "ar": "Arabic",
    "zh": "Simplified Chinese",
}


def _localize_advisor_result(
    res: Dict[str, Any],
    lang: str,
    translate_fn: Optional[Any] = None,
) -> Dict[str, Any]:
    safe_lang = (lang or "tr").strip().lower()
    if safe_lang == "tr" or not translate_fn:
        return res
    texts: List[str] = []
    if res.get("reply"):
        texts.append(str(res["reply"]))
    qrs = [str(x) for x in (res.get("quick_replies") or []) if x]
    texts.extend(qrs)
    if not texts:
        return res
    try:
        tmap = translate_fn(texts, safe_lang) or {}
        if res.get("reply"):
            res["reply"] = tmap.get(res["reply"], res["reply"])
        if qrs:
            res["quick_replies"] = [tmap.get(x, x) for x in qrs]
    except Exception:
        pass
    return res


def build_initial_greeting(
    exam_context: Dict[str, Any],
    lang: str = "tr",
    translate_fn: Optional[Any] = None,
) -> Dict[str, Any]:
    name = str(exam_context.get("student_name") or "Öğrenci").strip()
    level_label = str(exam_context.get("level_label") or exam_context.get("level") or "").strip()
    group_name = str(exam_context.get("group_name") or "").strip()
    score_pct = int(exam_context.get("score_pct", 0) or 0)
    weak = _extract_weak_area(exam_context)
    weak_note = f" Özellikle {weak} küçük destekle hızlı net artışı yakalayabilirsin." if weak else ""

    reply = (
        f"Merhaba {name}! 👋 Ben Neş AI Eğitim Danışmanı.\n"
        f"{level_label} sınav sonucunu inceledim: %{score_pct} başarı ({group_name}) ve detaylı PDF raporun hazır.{weak_note}\n\n"
        f"Seni doğru yönlendirebilmem için temel hedefin nedir?"
    )
    res = {
        "reply": reply,
        "stage": "QUALIFYING",
        "ready_for_human": False,
        "quick_replies": list(GOAL_OPTIONS),
        "slots": {},
        "handoff_summary": "",
        "provider": "gemini" if is_gemini_configured() else "rule_engine",
    }
    return _localize_advisor_result(res, lang, translate_fn)


def _call_gemini_advisor(
    exam_context: Dict[str, Any],
    messages: List[Dict[str, str]],
    slots: Dict[str, Any],
    lang: str = "tr",
) -> Optional[Dict[str, Any]]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    weak = _extract_weak_area(exam_context)
    safe_lang = (lang or "tr").strip().lower()
    lang_label = _LANG_LABELS.get(safe_lang, "Turkish")
    system_prompt = (
        "Sen 'Neş' platformunun sıcak, güven veren, kısa ve net konuşan Yapay Zeka Eğitim Danışmanısın. "
        "Görevin: Öğrencinin/velinin sınav sonucunu yorumlamak, hedefini, ders tercihini (ücretsiz deneme dersi / birebir / küçük grup) "
        "ve uygun gün-saat aralığını öğrenmek. Kullanıcı henüz sadece bilgi istiyorsa gerçek öğretmeni meşgul etme; "
        "yalnızca ders, deneme dersi, paket veya kayıt aşamasına geçtiğinde ready_for_human=true yap. "
        f"CRITICAL LANGUAGE RULE: Write 'reply' and 'quick_replies' strictly in {lang_label} (code: {safe_lang}), max 3-4 short sentences. "
        "NEVER translate the brand word 'Neş' — always keep 'Neş' unchanged in every language. "
        f"Öğrenci Bağlamı: Ad={exam_context.get('student_name')}, Seviye={exam_context.get('level_label')}, "
        f"Grup={exam_context.get('group_name')}, Başarı=%{exam_context.get('score_pct')}, "
        f"Net={exam_context.get('net_score')}, Doğru={exam_context.get('correct_count')}, "
        f"Yanlış={exam_context.get('wrong_count')}, Boş={exam_context.get('blank_count')}, Zayıf Alan={weak or 'Genel'}. "
        f"Mevcut Tespitler: {json.dumps(slots, ensure_ascii=False)}.\n"
        "SADECE şu JSON formatında yanıt ver: "
        '{"reply":"...","stage":"QUALIFYING|NURTURING|LESSON_READY","ready_for_human":false,'
        '"quick_replies":["..."],"goal":"...","lesson_format":"...","availability":"..."}'
    )

    contents = []
    for m in messages[-10:]:
        role = "model" if m.get("role") == "assistant" else "user"
        txt = str(m.get("content") or "").strip()
        if txt:
            contents.append({"role": role, "parts": [{"text": txt}]})
    if not contents:
        contents.append({"role": "user", "parts": [{"text": "Sınav sonucumu değerlendirir misin?"}]})

    body = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 420,
            "responseMimeType": "application/json",
        },
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=14) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        text = raw["candidates"][0]["content"]["parts"][0]["text"]
        text = re.sub(r"^```json\s*|\s*```$", "", text.strip(), flags=re.I)
        parsed = json.loads(text)
        if not isinstance(parsed, dict) or not parsed.get("reply"):
            return None
        return parsed
    except Exception:
        return None


def run_advisor_turn(
    exam_context: Dict[str, Any],
    messages: List[Dict[str, str]],
    prev_slots: Optional[Dict[str, Any]] = None,
    lang: str = "tr",
    translate_fn: Optional[Any] = None,
) -> Dict[str, Any]:
    """Gemini API varsa onu kullanır; yoksa akıllı ön-eleme motoruyla kesintisiz yanıt üretir."""
    slots = _detect_slots_from_messages(messages, prev_slots)
    last_user_msg = ""
    for m in reversed(messages):
        if m.get("role") == "user":
            last_user_msg = str(m.get("content") or "").strip()
            break
    low_last = last_user_msg.lower()

    # Önce Gemini dene (anahtar tanımlıysa)
    gem = _call_gemini_advisor(exam_context, messages, slots, lang=lang)
    if gem:
        for k in ("goal", "lesson_format", "availability"):
            if gem.get(k) and not slots.get(k):
                slots[k] = str(gem[k]).strip()[:80]
        stage = str(gem.get("stage") or "QUALIFYING").upper()
        if stage not in {"QUALIFYING", "NURTURING", "LESSON_READY"}:
            stage = "QUALIFYING"
        ready = bool(gem.get("ready_for_human")) or stage == "LESSON_READY"
        if ready:
            stage = "LESSON_READY"
        q_replies = [str(x).strip()[:60] for x in (gem.get("quick_replies") or []) if str(x).strip()][:4]
        return {
            "reply": str(gem["reply"]).strip(),
            "stage": stage,
            "ready_for_human": ready,
            "quick_replies": [] if ready else q_replies,
            "slots": slots,
            "handoff_summary": build_handoff_summary(exam_context, slots, messages) if ready else "",
            "provider": "gemini",
        }

    # Yerleşik Akıllı Ön-Eleme Motoru (API anahtarı olmadan da %100 çalışır)
    name = str(exam_context.get("student_name") or "Öğrenci").strip()
    weak = _extract_weak_area(exam_context)

    if any(k in low_last for k in ("ücret", "ucret", "fiyat", "kaç tl", "kac tl", "price", "cost", "preis", "سعر", "价格")):
        reply = (
            "Ders ücretlerimiz birebir veya küçük grup programına ve haftalık ders saatine göre belirleniyor; "
            "ilk tanışma ve seviye değerlendirme dersimiz tamamen ücretsiz. "
            "Ücretsiz deneme dersi veya program tercihinizi seçerseniz gerçek uzmanımıza özetinizle birlikte hemen aktarabilirim."
        )
        return _localize_advisor_result(
            {
                "reply": reply,
                "stage": "QUALIFYING",
                "ready_for_human": False,
                "quick_replies": list(FORMAT_OPTIONS),
                "slots": slots,
                "handoff_summary": "",
                "provider": "rule_engine",
            },
            lang,
            translate_fn,
        )

    if slots.get("nurture_only") and not slots.get("wants_lesson"):
        reply = (
            f"Harika {name}, hiç sorun değil! Detaylı PDF sınav raporunu yukarıdan indirebilirsin. "
            "Yazılı haftaları yaklaştığında ücretsiz yeni denemeler için tekrar bekliyoruz. "
            "İstediğin zaman aşağıdan deneme dersi talep edebilirsin."
        )
        return _localize_advisor_result(
            {
                "reply": reply,
                "stage": "NURTURING",
                "ready_for_human": False,
                "quick_replies": ["Ücretsiz Deneme Dersi İstiyorum", "Birebir Özel Ders"],
                "slots": slots,
                "handoff_summary": "",
                "provider": "rule_engine",
            },
            lang,
            translate_fn,
        )

    # Kullanıcı ders aşamasına geçti ve uygun zamanı da verdiyse (veya direkt uzman/deneme dersi istediyse) -> İNSAN DEVRİ!
    explicit_handoff = any(k in low_last for k in ("gerçek uzman", "uzmana bağla", "uzmanla görüş", "hemen başla", "human expert", "real teacher"))
    if (slots.get("wants_lesson") and slots.get("availability")) or explicit_handoff:
        if not slots.get("lesson_format"):
            slots["lesson_format"] = "Ücretsiz Deneme Dersi"
        summary = build_handoff_summary(exam_context, slots, messages)
        reply = (
            f"Harika {name}! Tüm ön bilgileri ve PDF sınav raporunu hazırladım. ✅\n"
            "Artık ders planlaması ve ücretsiz deneme dersi için gerçek eğitim uzmanımız devreye girebilir. "
            "Aşağıdaki butona dokunduğunda görüşme özetin ve PDF raporun doğrudan uzmanımıza iletilecek."
        )
        return _localize_advisor_result(
            {
                "reply": reply,
                "stage": "LESSON_READY",
                "ready_for_human": True,
                "quick_replies": [],
                "slots": slots,
                "handoff_summary": summary,
                "provider": "rule_engine",
            },
            lang,
            translate_fn,
        )

    # Ders istiyor ama henüz uygun gün/saat vermedi -> uygun zamanı sor
    if slots.get("wants_lesson") and not slots.get("availability"):
        fmt = slots.get("lesson_format") or "ders programı"
        reply = (
            f"Süper seçim! {fmt} için {weak or 'eksik konularına'} özel bir çalışma planı çıkarabiliriz. "
            "Gerçek uzmanımıza aktarmadan önce hangi gün/saat aralığı sizin için daha uygun?"
        )
        return _localize_advisor_result(
            {
                "reply": reply,
                "stage": "QUALIFYING",
                "ready_for_human": False,
                "quick_replies": list(SCHEDULE_OPTIONS),
                "slots": slots,
                "handoff_summary": "",
                "provider": "rule_engine",
            },
            lang,
            translate_fn,
        )

    # Hedef seçildi ama ders formatı henüz seçilmedi -> ders tercihini sor
    if slots.get("goal") and not slots.get("lesson_format"):
        reply = (
            f"Anladım, hedefiniz: {slots['goal']}. 🎯 "
            "Sınav raporuna göre planlama yapabilmem için hangi seçeneği tercih edersiniz?"
        )
        return _localize_advisor_result(
            {
                "reply": reply,
                "stage": "QUALIFYING",
                "ready_for_human": False,
                "quick_replies": list(FORMAT_OPTIONS),
                "slots": slots,
                "handoff_summary": "",
                "provider": "rule_engine",
            },
            lang,
            translate_fn,
        )

    # Genel serbest soru cevabı -> hedef/ders sorusuna yönlendir
    reply = (
        f"Teşekkürler {name}! {weak or 'Sınav analizine'} göre bireysel bir yol haritası oluşturabiliriz. "
        "Ücretsiz deneme dersi veya ders programı düşünür müsünüz, yoksa şimdilik sadece PDF raporunu mu incelemek istersiniz?"
    )
    return _localize_advisor_result(
        {
            "reply": reply,
            "stage": "QUALIFYING",
            "ready_for_human": False,
            "quick_replies": list(FORMAT_OPTIONS),
            "slots": slots,
            "handoff_summary": "",
            "provider": "rule_engine",
        },
        lang,
        translate_fn,
    )
