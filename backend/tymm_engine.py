"""
Türkiye Yüzyılı Maarif Modeli (TYMM) Matematik Alan Becerileri (MAB1-MAB5)
ve Bütüncül Beceri Değerlendirme Motoru.

Resmî MEB TYMM Matematik Dersi Öğretim Programı çerçevesine göre:
- MAB1: Matematiksel Muhakeme
- MAB2: Matematiksel Problem Çözme
- MAB3: Matematiksel Temsil
- MAB4: Veri ile Çalışma ve Veriye Dayalı Karar Verme
- MAB5: Algoritmik Düşünme ve Matematiksel Araç Kullanımı
"""
import re
from typing import Any, Dict, List, Optional

TYMM_SKILLS: Dict[str, Dict[str, str]] = {
    "MAB1": {
        "code": "MAB1",
        "short": "Muhakeme",
        "name": "Matematiksel Muhakeme",
        "desc": "Örüntü bulma, mantıksal çıkarım yapma, cebirsel ve sayısal akıl yürütme",
        "color": "#1D4ED8",
    },
    "MAB2": {
        "code": "MAB2",
        "short": "Problem Çözme",
        "name": "Matematiksel Problem Çözme",
        "desc": "Günlük yaşam bağlamında problem anlama, strateji geliştirme ve çözme",
        "color": "#15803D",
    },
    "MAB3": {
        "code": "MAB3",
        "short": "Temsil & Modelleme",
        "name": "Matematiksel Temsil",
        "desc": "Geometrik şekil, kesir, fonksiyon, cebirsel ifade ve dönüşüm temsilleri",
        "color": "#7C3AED",
    },
    "MAB4": {
        "code": "MAB4",
        "short": "Veri & Olasılık",
        "name": "Veri ile Çalışma ve Karar Verme",
        "desc": "İstatistik, ortalama, olasılık, yüzde ve veri yorumlama",
        "color": "#D97706",
    },
    "MAB5": {
        "code": "MAB5",
        "short": "Algoritmik Düşünme",
        "name": "Algoritma ve Stratejik İşlem",
        "desc": "Adım adım algoritma, akış şeması, kural tanımlama ve ölçme araçları",
        "color": "#0F766E",
    },
}

TYMM_DIRECT_GRADES = {
    "ilkokul_1", "ilkokul_2", "ilkokul_3",
    "ortaokul_5", "ortaokul_6", "ortaokul_7",
    "lise_9", "lise_10", "lise_11",
}

_MAB4_RE = re.compile(
    r"(olasılık|ihtimal|zar|yazı.?tura|torba|rastgele|ortalama|medyan|mod|açıklık|"
    r"veri|grafik|tablo|anket|sıklık|standart sapma|yüzde|%\d|indirim|zam|faiz|kâr|kar|zarar|oran|orantı)",
    re.I,
)
_MAB5_RE = re.compile(
    r"(algoritma|akış şeması|kod|adım|sırayla|döngü|işlem tanımla|kuralına göre|"
    r"ebob|ekok|bölünebil|asal çarpan|basamak|ölçü|cetvel|saat|dakika|saniye|takvim|"
    r"metre|kilometre|santimetre|litre|gram|kilogram|ton|dönüştür|çevir)",
    re.I,
)
_MAB3_RE = re.compile(
    r"(üçgen|dörtgen|kare|dikdörtgen|çember|daire|açı|paralel|dik|çevre|alan|hacim|"
    r"prizma|silindir|koni|küre|koordinat|öteleme|yansıma|dönme|simetri|trigonometri|"
    r"sin|cos|tan|cot|parabol|fonksiyon|f\(|polinom|log|türev|integral|limit|dizi|"
    r"kesir|payda|ondalık|üslü|köklü|√|²|³|π|°)",
    re.I,
)
_MAB2_RE = re.compile(
    r"(öğrenci|okul|sınıf|kitap|sayfa|kalem|otobüs|araç|hız|yol|havuz|işçi|musluk|"
    r"bahçe|tarla|ağaç|mağaza|market|fiyat|tl|lira|bütçe|para|yaş|baba|anne|kardeş|"
    r"karışım|su|süt|şeker|bilet|fabrika|üretim|enerji|tasarruf|paket|kutu|sepet|"
    r"kaç tane|kaç gün|kaç kişi|kaç lir|kaç adet)",
    re.I,
)


def classify_question_tymm(question_tr: str, difficulty: str = "orta", level: str = "") -> Dict[str, str]:
    """Bir soruyu resmi MEB TYMM MAB1-MAB5 alan becerisine ve öğrenme temasına sınıflandırır."""
    txt = (question_tr or "").strip()
    low = txt.lower()

    if _MAB4_RE.search(low):
        code = "MAB4"
        theme = "Veri, Olasılık ve Oransal Karar Verme"
    elif _MAB5_RE.search(low):
        code = "MAB5"
        theme = "Algoritmik Düşünme ve Ölçme Stratejisi"
    elif _MAB2_RE.search(low) and len(txt) >= 42:
        code = "MAB2"
        theme = "Bağlam Temelli Günlük Yaşam Problemi"
    elif _MAB3_RE.search(low):
        code = "MAB3"
        theme = "Geometrik, Sayısal ve Cebirsel Temsil"
    else:
        code = "MAB1"
        theme = "Sayısal Muhakeme ve Akıl Yürütme"

    meta = TYMM_SKILLS[code]
    return {
        "tymm_skill_code": code,
        "tymm_skill_short": meta["short"],
        "tymm_skill_name": meta["name"],
        "tymm_skill_color": meta["color"],
        "tymm_theme": theme,
    }


def get_level_tymm_status(level: str) -> Dict[str, str]:
    low = (level or "").strip().lower()
    if low in TYMM_DIRECT_GRADES:
        return {
            "badge": "2026–2027 TYMM Doğrudan Uygulama",
            "detail": "Bu sınıf düzeyi MEB Türkiye Yüzyılı Maarif Modeli (TYMM) öğretim programı ile birebir uyumludur.",
        }
    return {
        "badge": "TYMM Beceri Uyumlu Ölçme Modeli",
        "detail": "Sınav müfredatı korunurken sonuçlar MEB TYMM MAB1–MAB5 alan becerileri çerçevesinde analiz edilir.",
    }


def compute_tymm_profile(
    answers: List[Dict[str, Any]],
    level: str = "",
    duration_sec: int = 0,
    score_pct: int = 0,
) -> Dict[str, Any]:
    """Öğrencinin cevaplarından MAB1-MAB5 beceri karnesini ve TYMM bütüncül eğilim notlarını üretir."""
    buckets: Dict[str, Dict[str, Any]] = {}
    for code, meta in TYMM_SKILLS.items():
        buckets[code] = {
            "code": code,
            "short": meta["short"],
            "name": meta["name"],
            "color": meta["color"],
            "total": 0,
            "correct": 0,
            "wrong": 0,
            "blank": 0,
            "pct": 0,
        }

    for ans in answers or []:
        code = str(ans.get("tymm_skill_code") or "").strip().upper()
        if code not in buckets:
            q_tr = str(ans.get("question_tr") or ans.get("question") or "")
            info = classify_question_tymm(q_tr, str(ans.get("difficulty") or "orta"), level)
            code = info["tymm_skill_code"]
        b = buckets[code]
        b["total"] += 1
        st = str(ans.get("status") or "blank").lower()
        if st == "correct":
            b["correct"] += 1
        elif st == "wrong":
            b["wrong"] += 1
        else:
            b["blank"] += 1

    active_skills = []
    for code in ("MAB1", "MAB2", "MAB3", "MAB4", "MAB5"):
        b = buckets[code]
        if b["total"] > 0:
            b["pct"] = round((b["correct"] / b["total"]) * 100)
            active_skills.append(b)

    strongest = max(active_skills, key=lambda x: (x["pct"], x["correct"])) if active_skills else None
    weakest = min(active_skills, key=lambda x: (x["pct"], -x["total"])) if active_skills else None

    # TYMM Eğilimler & Sosyal-Duygusal Öğrenme (Öz Düzenleme, Sorgulama, Azim)
    total_q = max(1, len(answers or []))
    avg_sec = round(duration_sec / total_q) if duration_sec > 0 else 0
    dispositions: List[str] = []

    if strongest:
        dispositions.append(
            f"Güçlü Alan Becerisi: {strongest['code']} ({strongest['name']}) — %{strongest['pct']} ({strongest['correct']}/{strongest['total']})."
        )
    if weakest and (not strongest or weakest["code"] != strongest["code"]):
        dispositions.append(
            f"Öncelikli Gelişim Becerisi: {weakest['code']} ({weakest['name']}) — %{weakest['pct']} ({weakest['correct']}/{weakest['total']}). Günlük yaşam bağlamlı hedefli çalışma önerilir."
        )

    if avg_sec > 0:
        if avg_sec < 12:
            dispositions.append(
                f"Öz Düzenleme & Özen Eğilimi: Soru başı {avg_sec} sn ile çok hızlı ilerledin; TYMM sorgulayıcı okuma alışkanlığı için kök ifadeyi bir kez daha kontrol etmek başarıyı artırır."
            )
        elif avg_sec <= 75:
            dispositions.append(
                f"Öz Düzenleme & Denge Eğilimi: Soru başı ortalama {avg_sec} sn ile dengeli ve bilinçli bir problem çözme temposu sergiledin."
            )
        else:
            dispositions.append(
                f"Azim ve Sabır Eğilimi: Sorular üzerinde derinlemesine düşündün (ort. {avg_sec} sn/soru); zaman planlaması alıştırmalarıyla hızını güçlendirebilirsin."
            )

    if score_pct >= 75:
        dispositions.append("Değer ve Sorumluluk Notu: Yüksek akademik sorumluluk ve üst düzey kavramsal kavrayış sergilenmiştir.")
    elif score_pct >= 50:
        dispositions.append("Gelişim Odaklılık Notu: Temel kavramlar oturmuş durumda; beceri temelli transfer soruları ile üst düzeye geçiş çok yakın.")
    else:
        dispositions.append("Bütüncül Destek Notu: Öğrenme eksikleri erken aşamada tespit edildi; somut modeller ve adım adım rehberlik ile hızlı ilerleme sağlanabilir.")

    lvl_status = get_level_tymm_status(level)
    return {
        "framework": "MEB Türkiye Yüzyılı Maarif Modeli (TYMM)",
        "level_badge": lvl_status["badge"],
        "level_detail": lvl_status["detail"],
        "skills": active_skills,
        "strongest": strongest,
        "weakest": weakest,
        "dispositions": dispositions,
    }
