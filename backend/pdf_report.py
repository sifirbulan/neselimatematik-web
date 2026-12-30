from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
from typing import Any, Dict, List, Optional

from fpdf import FPDF
from fpdf.enums import Align, XPos, YPos
from fpdf.fonts import FontFace

try:
    from backend.tymm_engine import classify_question_tymm, compute_tymm_profile
except ImportError:
    from tymm_engine import classify_question_tymm, compute_tymm_profile

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"
FONTS_DIR = BASE_DIR / "fonts"
LOGO_PATH = FRONTEND_DIR / "logo-nav.png"
TR_TZ = timezone(timedelta(hours=3))

NAVY = (21, 58, 99)
RED_BRAND = (179, 18, 23)
SLATE = (71, 85, 105)
MUTED = (100, 116, 139)
BORDER = (217, 228, 240)
WHITE = (255, 255, 255)

GREEN_TXT = (21, 128, 61)
GREEN_BG = (240, 253, 244)
GREEN_BD = (134, 239, 172)

RED_TXT = (185, 28, 28)
RED_BG = (254, 242, 242)
RED_BD = (252, 165, 165)

GRAY_TXT = (71, 85, 105)
GRAY_BG = (248, 250, 252)
GRAY_BD = (203, 213, 225)

BLUE_BG = (239, 246, 255)
BLUE_BD = (147, 197, 253)

SYMBOL_REPLACEMENTS = {
    "✅": "[Doğru]",
    "❌": "[Yanlış]",
    "⚪": "[Boş]",
    "✔": "✓",
    "✖": "×",
    "→": "->",
    "←": "<-",
    "•": "-",
    "\u200b": "",
    "\ufe0f": "",
    "\u200d": "",
}


def clean_pdf_text(value: Any) -> str:
    """DejaVuSans ile güvenli metin üretir; renkli emojileri temizler."""
    text = "" if value is None else str(value)
    for src, dst in SYMBOL_REPLACEMENTS.items():
        text = text.replace(src, dst)
    # BMP dışı (renkli emoji vb.) ve kontrol karakterlerini temizle
    cleaned_chars = []
    for ch in text:
        code = ord(ch)
        if ch in ("\n", "\t"):
            cleaned_chars.append(" " if ch == "\t" else "\n")
        elif 32 <= code <= 0xFFFF:
            cleaned_chars.append(ch)
    result = "".join(cleaned_chars)
    result = re.sub(r"[ \t]+", " ", result)
    return result.strip()


def build_safe_pdf_filename(student_name: str, level: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    raw_name = (student_name or "ogrenci").translate(tr_map).lower()
    raw_level = (level or "sinav").translate(tr_map).lower()
    slug_name = re.sub(r"[^a-z0-9]+", "-", raw_name).strip("-")[:32] or "ogrenci"
    slug_level = re.sub(r"[^a-z0-9]+", "-", raw_level).strip("-")[:24] or "sinav"
    return f"neseli-matematik-sonuc-{slug_name}-{slug_level}.pdf"


def format_duration_tr(seconds: int) -> str:
    sec = max(0, int(seconds or 0))
    mins, rem = divmod(sec, 60)
    if mins > 0:
        return f"{mins} dk {rem} sn"
    return f"{rem} sn"


def format_net_tr(net_val: float) -> str:
    return f"{float(net_val):.2f}".rstrip("0").rstrip(".")


def penalty_rule_tr(penalty_divisor: int) -> str:
    if penalty_divisor == 0:
        return "Yanlışlar doğruyu götürmez (İlkokul)"
    if penalty_divisor == 3:
        return "3 yanlış 1 doğruyu götürür (Ortaokul)"
    if penalty_divisor == 4:
        return "4 yanlış 1 doğruyu götürür (Lise / Sınav)"
    return f"{penalty_divisor} yanlış 1 doğruyu götürür"


def _resolve_font_paths() -> tuple[Optional[Path], Optional[Path]]:
    candidates = [
        (FONTS_DIR / "DejaVuSans.ttf", FONTS_DIR / "DejaVuSans-Bold.ttf"),
        (
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ),
    ]
    for reg, bold in candidates:
        if reg.exists():
            return reg, bold if bold.exists() else reg
    return None, None


class ExamReportPDF(FPDF):
    def __init__(self) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=16)
        self.set_margins(12, 12, 12)
        self.alias_nb_pages()

        reg_path, bold_path = _resolve_font_paths()
        if reg_path is not None:
            self.add_font("NesSans", "", str(reg_path))
            self.add_font("NesSans", "B", str(bold_path or reg_path))
            self.font_family_name = "NesSans"
        else:
            self.font_family_name = "Helvetica"

    def footer(self) -> None:
        self.set_y(-12)
        self.set_draw_color(*BORDER)
        self.line(12, self.get_y(), 198, self.get_y())
        self.ln(1.5)
        self.set_font(self.font_family_name, "", 8)
        self.set_text_color(*MUTED)
        self.cell(
            130,
            5,
            "Neş'eli Matematik • Neden Eğitim Şart? • WhatsApp: +90 505 707 41 71",
            new_x=XPos.RIGHT,
            new_y=YPos.TOP,
        )
        self.cell(
            0,
            5,
            f"Sayfa {self.page_no()} / {{nb}}",
            align="R",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )


def _compute_difficulty_stats(answers: List[Dict[str, Any]], provided: Optional[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
    if isinstance(provided, dict):
        out = {}
        valid = False
        for key in ("kolay", "orta", "zor"):
            item = provided.get(key) or {}
            tot = int(item.get("total", 0) or 0)
            cor = int(item.get("correct", 0) or 0)
            out[key] = {"total": max(0, tot), "correct": max(0, min(tot, cor))}
            if tot > 0:
                valid = True
        if valid:
            return out

    stats = {
        "kolay": {"total": 0, "correct": 0},
        "orta": {"total": 0, "correct": 0},
        "zor": {"total": 0, "correct": 0},
    }
    for ans in answers:
        diff = str(ans.get("difficulty") or "orta").lower()
        if diff not in stats:
            diff = "orta"
        stats[diff]["total"] += 1
        if str(ans.get("status") or "").lower() == "correct":
            stats[diff]["correct"] += 1
    return stats


def _build_default_advice(score_pct: int, diff_stats: Dict[str, Dict[str, int]], wrong_count: int, blank_count: int, penalty_divisor: int) -> List[str]:
    tips: List[str] = []
    if score_pct < 25:
        tips.append("Şirin Grubu: Temel kavramlardan başlayarak günde 15-20 dakikalık düzenli tekrar ve çözümlü örneklerle sağlam temel oluşturabilirsin.")
    elif score_pct < 50:
        tips.append("Neş'eli Grubu: Konu eksiğini kapatıp her gün kısa (10-15 soruluk) karma pratik testlerle netlerini hızla yükseltebilirsin.")
    elif score_pct < 75:
        tips.append("Tatlı Grubu: Genel düzeyin iyi! Yanlış yaptığın soruları inceleyip eksik alt başlıklara odaklanarak Zirve Grubu'na geçebilirsin.")
    else:
        tips.append("Zirve Grubu: Harika bir performans! Süreli karma denemelerle hızını ve dikkatini koruyarak zirvedeki yerini pekiştirebilirsin.")

    for key, label, threshold, msg in (
        ("kolay", "Kolay", 70, "İşlem hatasını azaltmak için dört işlem ve temel kavramları kısa tekrarlarla güçlendir."),
        ("orta", "Orta", 60, "Problem kurma ve günlük hayat sorularında adım adım çözüm pratiği yap."),
        ("zor", "Zor", 55, "İleri düzey yeni nesil ve mantık sorularına ekstra zaman ayırarak fark yaratabilirsin."),
    ):
        tot = diff_stats[key]["total"]
        cor = diff_stats[key]["correct"]
        if tot > 0:
            pct = round((cor / tot) * 100)
            if pct < threshold:
                tips.append(f"{label} sorularda başarı %{pct} ({cor}/{tot}). {msg}")
                break

    if penalty_divisor > 0 and wrong_count >= penalty_divisor:
        lost = format_net_tr(wrong_count / penalty_divisor)
        tips.append(f"{penalty_divisor} yanlış 1 doğruyu götürdüğü için {wrong_count} yanlış toplam {lost} net kaybına yol açtı.")
    elif penalty_divisor == 0 and blank_count > 0:
        tips.append(f"İlkokul testinde yanlışlar doğruyu götürmez; boş bırakılan {blank_count} soruda tahmin yürütülebilir.")
    return tips


def generate_exam_result_pdf(
    report_data: Dict[str, Any],
    include_contact: bool = False,
    translate_fn: Optional[Any] = None,
) -> bytes:
    """Sınav sonucunu kurumsal tasarımlı A4 PDF byte dizisi olarak üretir."""
    pdf = ExamReportPDF()
    ff = pdf.font_family_name
    pdf.add_page()

    raw_lang = str(report_data.get("lang") or "tr").strip().lower()
    # DejaVuSans Latin (tr/en/ku/de) ve Arapça (ar) destekler; zh için ikili PDF'te İngilizceye düş (tarayıcı yazdırma tam Çince)
    pdf_lang = "en" if raw_lang == "zh" else (raw_lang if raw_lang in {"tr", "en", "ku", "de", "ar"} else "tr")

    student_name = clean_pdf_text(report_data.get("student_name") or "Öğrenci")
    org_name = clean_pdf_text(report_data.get("org_name") or "")
    level_label = clean_pdf_text(report_data.get("level_label") or report_data.get("level") or "-")
    group_name = clean_pdf_text(report_data.get("group_name") or "-")
    support = clean_pdf_text(report_data.get("support") or "-")
    student_email = clean_pdf_text(report_data.get("email") or "") if include_contact else ""
    student_phone = clean_pdf_text(report_data.get("phone") or "") if include_contact else ""

    answers: List[Dict[str, Any]] = list(report_data.get("answers") or [])
    correct_count = int(report_data.get("correct_count", 0) or 0)
    wrong_count = int(report_data.get("wrong_count", 0) or 0)
    blank_count = int(report_data.get("blank_count", 0) or 0)
    total_questions = int(report_data.get("total_questions", 0) or 0)
    if total_questions <= 0:
        total_questions = max(len(answers), correct_count + wrong_count + blank_count, 1)

    penalty_divisor = int(report_data.get("penalty_divisor", 0) or 0)
    net_raw = report_data.get("net_score")
    if net_raw is None:
        penalty = (wrong_count / penalty_divisor) if penalty_divisor > 0 else 0.0
        net_val = max(0.0, correct_count - penalty)
    else:
        net_val = float(net_raw)
    net_text = format_net_tr(net_val)

    score_pct = report_data.get("score_pct")
    if score_pct is None:
        score_pct = round((net_val / max(1, total_questions)) * 100)
    score_pct = max(0, min(100, int(score_pct)))

    duration_sec = int(report_data.get("duration_sec", 0) or 0)
    created_at_str = clean_pdf_text(report_data.get("created_at_label") or "")
    if not created_at_str:
        created_at_str = datetime.now(TR_TZ).strftime("%d.%m.%Y %H:%M")

    diff_stats = _compute_difficulty_stats(answers, report_data.get("difficulty_stats"))
    tymm_profile = (
        compute_tymm_profile(
            answers=answers,
            level=str(report_data.get("level") or ""),
            duration_sec=duration_sec,
            score_pct=score_pct,
        )
        if answers
        else {"skills": [], "dispositions": [], "level_badge": "", "level_detail": ""}
    )
    raw_advice = report_data.get("advice")
    tips = [clean_pdf_text(t) for t in (raw_advice or []) if clean_pdf_text(t)]
    if not tips:
        tips = _build_default_advice(score_pct, diff_stats, wrong_count, blank_count, penalty_divisor)

    brand_tr = "Neş'eli Matematik"
    subtitle_tr = "Kurumsal Sınav Analiz Raporu • Neş'eli Matematik Altyapısı" if org_name else "Detaylı Sınav Sonuç ve Analiz Raporu"
    pen_tr = penalty_rule_tr(penalty_divisor)

    static_tr_keys = [
        brand_tr, subtitle_tr, pen_tr,
        "Tarih", "Süre", "Takviye Talebi", "Öğrenci", "Seviye", "Seviye Grubu",
        "Başarı Yüzdesi", "E-posta", "WhatsApp / Tel", "Doğru", "Yanlış", "Boş",
        "Net Puan", "Grup", "Zorluk Düzeyine Göre Başarı", "Kolay", "Orta", "Zor",
        "Türkiye Yüzyılı Maarif Modeli (TYMM) Alan Becerileri Karnesi",
        "TYMM Bütüncül Eğilim ve Süreç Değerlendirmesi:",
        "Uzman Değerlendirme ve Çalışma Önerileri",
        "Cevap Anahtarı Özeti", "Soru Bazlı Detaylı Analiz",
        "Zorluk/TYMM", "Soru", "Öğrenci Cevabı", "Doğru Cevap", "Durum",
    ]
    tmap: Dict[str, str] = {}
    if pdf_lang != "tr" and translate_fn:
        batch_pool: List[str] = list(static_tr_keys)
        if tymm_profile.get("level_badge"):
            batch_pool.append(str(tymm_profile["level_badge"]))
        if tymm_profile.get("level_detail"):
            batch_pool.append(str(tymm_profile["level_detail"]))
        for sk in tymm_profile.get("skills") or []:
            batch_pool.append(str(sk["short"]))
        for dline in (tymm_profile.get("dispositions") or [])[:4]:
            batch_pool.append(str(dline))
        for tip in tips[:6]:
            batch_pool.append(str(tip))
        if support and support != "-":
            batch_pool.append(support)
        try:
            tmap = translate_fn(batch_pool, pdf_lang) or {}
        except Exception:
            tmap = {}

    def tx(s: str) -> str:
        return clean_pdf_text(tmap.get(s, s))

    # 1. Header (Logo + Marka + Meta)
    header_y = pdf.get_y()
    logo_offset = 0.0
    if LOGO_PATH.exists():
        try:
            pdf.image(str(LOGO_PATH), x=12, y=header_y, h=14)
            logo_offset = 18.0
        except Exception:
            logo_offset = 0.0

    pdf.set_xy(12 + logo_offset, header_y + 0.5)
    pdf.set_font(ff, "B", 15 if org_name else 16)
    pdf.set_text_color(*NAVY)
    pdf.cell(102, 7, org_name if org_name else tx(brand_tr), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_xy(12 + logo_offset, header_y + 7.5)
    pdf.set_font(ff, "", 9.2)
    pdf.set_text_color(*SLATE)
    pdf.cell(105, 5, tx(subtitle_tr))

    pdf.set_xy(126, header_y + 0.5)
    pdf.set_font(ff, "", 8.5)
    pdf.set_text_color(*SLATE)
    pdf.cell(72, 4.5, f"{tx('Tarih')}: {created_at_str}", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_xy(126, header_y + 5.5)
    pdf.cell(72, 4.5, f"{tx('Süre')}: {format_duration_tr(duration_sec)}", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_xy(126, header_y + 10.5)
    pdf.cell(72, 4.5, f"{tx('Takviye Talebi')}: {tx(support)}", align="R")

    pdf.set_y(header_y + 17)
    pdf.set_draw_color(*RED_BRAND)
    pdf.set_line_width(0.8)
    pdf.line(12, pdf.get_y(), 198, pdf.get_y())
    pdf.set_line_width(0.2)
    pdf.ln(4)

    # 2. Öğrenci Bilgi Kartı
    info_y = pdf.get_y()
    box_h = 19 if include_contact and (student_email or student_phone) else 13
    pdf.set_fill_color(*BLUE_BG)
    pdf.set_draw_color(*BLUE_BD)
    pdf.rect(12, info_y, 186, box_h, style="DF")

    pdf.set_xy(15, info_y + 2.2)
    pdf.set_font(ff, "B", 9.5)
    pdf.set_text_color(*NAVY)
    pdf.cell(92, 4.5, f"{tx('Öğrenci')}: {student_name}")
    pdf.cell(88, 4.5, f"{tx('Seviye')}: {level_label}", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_xy(15, info_y + 7.2)
    pdf.set_font(ff, "", 8.8)
    pdf.set_text_color(*SLATE)
    pdf.cell(92, 4.5, f"{tx('Seviye Grubu')}: {group_name}")
    pdf.cell(88, 4.5, f"{tx('Başarı Yüzdesi')}: %{score_pct} ({net_text} / {total_questions} Net)", align="R")

    if include_contact and (student_email or student_phone):
        pdf.set_xy(15, info_y + 12.2)
        pdf.set_font(ff, "", 8.5)
        pdf.set_text_color(*NAVY)
        contact_line = " | ".join(
            part for part in (
                f"{tx('E-posta')}: {student_email}" if student_email else "",
                f"{tx('WhatsApp / Tel')}: {student_phone}" if student_phone else "",
            )
            if part
        )
        pdf.cell(180, 4.5, contact_line)

    pdf.set_y(info_y + box_h + 4)

    # 3. 4 KPI Kartı (Doğru, Yanlış, Boş, Net)
    card_y = pdf.get_y()
    card_w = 44.25
    gap = 3.0
    cards = [
        (str(correct_count), tx("Doğru"), GREEN_BG, GREEN_BD, GREEN_TXT),
        (str(wrong_count), tx("Yanlış"), RED_BG, RED_BD, RED_TXT),
        (str(blank_count), tx("Boş"), GRAY_BG, GRAY_BD, GRAY_TXT),
        (net_text, tx("Net Puan"), BLUE_BG, BLUE_BD, NAVY),
    ]
    for idx, (val, lbl, bg, bd, txt_col) in enumerate(cards):
        cx = 12 + idx * (card_w + gap)
        pdf.set_fill_color(*bg)
        pdf.set_draw_color(*bd)
        pdf.rect(cx, card_y, card_w, 17, style="DF")
        pdf.set_xy(cx, card_y + 2.2)
        pdf.set_font(ff, "B", 15)
        pdf.set_text_color(*txt_col)
        pdf.cell(card_w, 7, val, align="C")
        pdf.set_xy(cx, card_y + 10.2)
        pdf.set_font(ff, "", 8.5)
        pdf.set_text_color(*SLATE)
        pdf.cell(card_w, 4.5, lbl, align="C")

    pdf.set_y(card_y + 20)

    # 4. Lacivert Özet Şeridi
    bar_y = pdf.get_y()
    pdf.set_fill_color(*NAVY)
    pdf.set_draw_color(*NAVY)
    pdf.rect(12, bar_y, 186, 8.5, style="DF")
    pdf.set_xy(15, bar_y + 1.8)
    pdf.set_font(ff, "B", 8.5)
    pdf.set_text_color(*WHITE)
    pdf.cell(62, 5, f"{tx('Grup')}: {group_name}")
    pdf.cell(52, 5, f"Net: {net_text} / {total_questions} (%{score_pct})", align="C")
    pdf.cell(66, 5, tx(pen_tr), align="R")
    pdf.set_y(bar_y + 12)

    # 5. Zorluk Dağılımı
    has_diff = any(diff_stats[k]["total"] > 0 for k in ("kolay", "orta", "zor"))
    if has_diff:
        pdf.set_font(ff, "B", 10.5)
        pdf.set_text_color(*NAVY)
        pdf.cell(0, 6, tx("Zorluk Düzeyine Göre Başarı"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(1)

        row_specs = [
            (tx("Kolay"), diff_stats["kolay"], (22, 163, 74)),
            (tx("Orta"), diff_stats["orta"], (217, 119, 6)),
            (tx("Zor"), diff_stats["zor"], (220, 38, 38)),
        ]
        for lbl, st, bar_col in row_specs:
            tot = st["total"]
            cor = st["correct"]
            pct = round((cor / tot) * 100) if tot > 0 else 0
            ry = pdf.get_y()
            pdf.set_font(ff, "B", 8.5)
            pdf.set_text_color(*NAVY)
            pdf.set_xy(12, ry)
            pdf.cell(22, 5.5, lbl)

            bar_x = 36
            bar_w = 122
            pdf.set_fill_color(226, 232, 240)
            pdf.rect(bar_x, ry + 1.0, bar_w, 3.6, style="F")
            if pct > 0:
                pdf.set_fill_color(*bar_col)
                pdf.rect(bar_x, ry + 1.0, max(2.0, bar_w * (pct / 100.0)), 3.6, style="F")

            pdf.set_xy(161, ry)
            pdf.set_font(ff, "", 8.5)
            pdf.set_text_color(*SLATE)
            pdf.cell(37, 5.5, f"%{pct}  ({cor} / {tot})", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(3)

    # 5B. Türkiye Yüzyılı Maarif Modeli (TYMM) Alan Becerileri Karnesi (MAB1-MAB5)
    if answers:
        tymm_skills = tymm_profile.get("skills") or []
        if tymm_skills:
            if pdf.get_y() > 222:
                pdf.add_page()
            pdf.set_font(ff, "B", 10.5)
            pdf.set_text_color(*NAVY)
            pdf.cell(0, 6, tx("Türkiye Yüzyılı Maarif Modeli (TYMM) Alan Becerileri Karnesi"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

            pdf.set_font(ff, "", 8)
            pdf.set_text_color(*SLATE)
            pdf.cell(0, 4.5, clean_pdf_text(f"{tx(tymm_profile['level_badge'])} • {tx(tymm_profile['level_detail'])}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(1.5)

            skill_rgb = {
                "MAB1": (29, 78, 216),
                "MAB2": (21, 128, 61),
                "MAB3": (124, 58, 237),
                "MAB4": (217, 119, 6),
                "MAB5": (15, 118, 110),
            }
            for sk in tymm_skills:
                ry = pdf.get_y()
                if ry > 270:
                    pdf.add_page()
                    ry = pdf.get_y()
                pct = int(sk["pct"])
                cor = int(sk["correct"])
                tot = int(sk["total"])
                col = skill_rgb.get(sk["code"], NAVY)

                pdf.set_xy(12, ry)
                pdf.set_font(ff, "B", 8.2)
                pdf.set_text_color(*col)
                pdf.cell(52, 5.5, clean_pdf_text(f"{sk['code']} • {tx(sk['short'])}"))

                bar_x = 66
                bar_w = 94
                pdf.set_fill_color(226, 232, 240)
                pdf.rect(bar_x, ry + 1.1, bar_w, 3.4, style="F")
                if pct > 0:
                    pdf.set_fill_color(*col)
                    pdf.rect(bar_x, ry + 1.1, max(2.0, bar_w * (pct / 100.0)), 3.4, style="F")

                pdf.set_xy(162, ry)
                pdf.set_font(ff, "", 8.2)
                pdf.set_text_color(*SLATE)
                pdf.cell(36, 5.5, f"%{pct}  ({cor} / {tot})", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

            dispositions = tymm_profile.get("dispositions") or []
            if dispositions:
                pdf.ln(1.5)
                pdf.set_font(ff, "B", 8.5)
                pdf.set_text_color(*NAVY)
                pdf.cell(0, 5, tx("TYMM Bütüncül Eğilim ve Süreç Değerlendirmesi:"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
                pdf.set_font(ff, "", 8.2)
                pdf.set_text_color(30, 58, 95)
                for disp_line in dispositions[:4]:
                    pdf.set_x(14)
                    pdf.multi_cell(182, 4.3, f"- {tx(disp_line)}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(3)

    # 6. Kişiselleştirilmiş Öneriler
    if tips:
        pdf.set_font(ff, "B", 10.5)
        pdf.set_text_color(*NAVY)
        pdf.cell(0, 6, tx("Uzman Değerlendirme ve Çalışma Önerileri"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font(ff, "", 8.5)
        pdf.set_text_color(30, 58, 95)
        for tip in tips[:6]:
            pdf.set_x(14)
            pdf.multi_cell(182, 4.6, f"- {tx(tip)}", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(3)

    # 7. Cevap Anahtarı Özeti
    if answers:
        pdf.set_font(ff, "B", 10.5)
        pdf.set_text_color(*NAVY)
        pdf.cell(0, 6, tx("Cevap Anahtarı Özeti"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(1)

        chip_w = 18.0
        chip_h = 6.2
        chip_gap = 1.6
        max_x = 198.0
        cx = 12.0
        cy = pdf.get_y()
        for idx, ans in enumerate(answers, start=1):
            if cx + chip_w > max_x:
                cx = 12.0
                cy += chip_h + 1.5
                if cy > 268:
                    pdf.add_page()
                    cy = pdf.get_y()
            status = str(ans.get("status") or "blank").lower()
            correct_letter = clean_pdf_text(ans.get("correct_letter") or "-")
            if status == "correct":
                bg, bd, col, mark = GREEN_BG, GREEN_BD, GREEN_TXT, "✓"
            elif status == "wrong":
                bg, bd, col, mark = RED_BG, RED_BD, RED_TXT, "✗"
            else:
                bg, bd, col, mark = GRAY_BG, GRAY_BD, GRAY_TXT, "-"
            pdf.set_fill_color(*bg)
            pdf.set_draw_color(*bd)
            pdf.rect(cx, cy, chip_w, chip_h, style="DF")
            pdf.set_xy(cx, cy + 0.8)
            pdf.set_font(ff, "B", 7.8)
            pdf.set_text_color(*col)
            pdf.cell(chip_w, 4.6, f"{idx}:{correct_letter} ({mark})", align="C")
            cx += chip_w + chip_gap

        pdf.set_y(cy + chip_h + 5)

    # 8. Soru Bazlı Detaylı Analiz Tablosu
    if answers:
        if pdf.get_y() > 240:
            pdf.add_page()
        pdf.set_font(ff, "B", 10.5)
        pdf.set_text_color(*NAVY)
        pdf.cell(0, 6, tx("Soru Bazlı Detaylı Analiz"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(1)

        headings_style = FontFace(emphasis="BOLD", color=WHITE, fill_color=NAVY, size_pt=8)
        pdf.set_font(ff, "", 8)
        pdf.set_text_color(*NAVY)
        pdf.set_draw_color(*BORDER)

        diff_map = {"kolay": tx("Kolay"), "orta": tx("Orta"), "zor": tx("Zor")}
        status_map = {
            "correct": (tx("Doğru"), GREEN_TXT, GREEN_BG),
            "wrong": (tx("Yanlış"), RED_TXT, RED_BG),
            "blank": (tx("Boş"), GRAY_TXT, GRAY_BG),
        }

        with pdf.table(
            col_widths=(9, 16, 81, 32, 32, 16),
            text_align=(Align.C, Align.C, Align.L, Align.L, Align.L, Align.C),
            headings_style=headings_style,
            line_height=4.4,
            padding=1.6,
            first_row_as_headings=True,
            repeat_headings=1,
            borders_layout="ALL",
        ) as table:
            header_row = table.row()
            for heading in ("#", tx("Zorluk/TYMM"), tx("Soru"), tx("Öğrenci Cevabı"), tx("Doğru Cevap"), tx("Durum")):
                header_row.cell(heading)

            for idx, ans in enumerate(answers, start=1):
                status = str(ans.get("status") or "blank").lower()
                st_label, st_color, st_bg = status_map.get(status, (tx("Boş"), GRAY_TXT, GRAY_BG))
                diff_lbl = diff_map.get(str(ans.get("difficulty") or "orta").lower(), tx("Orta"))
                m_code = str(ans.get("tymm_skill_code") or "").strip().upper()
                if m_code not in ("MAB1", "MAB2", "MAB3", "MAB4", "MAB5"):
                    m_info = classify_question_tymm(
                        str(ans.get("question_tr") or ans.get("question") or ""),
                        str(ans.get("difficulty") or "orta"),
                        str(report_data.get("level") or ""),
                    )
                    m_code = m_info["tymm_skill_code"]
                q_text = clean_pdf_text(ans.get("question") or "-")
                scratch_note = clean_pdf_text(ans.get("scratch_note") or "")
                if scratch_note:
                    q_text = f"{q_text}\n[{scratch_note[:140]}]"

                c_letter = clean_pdf_text(ans.get("chosen_letter") or "-")
                c_text = clean_pdf_text(ans.get("chosen_text") or "")
                if status == "blank":
                    user_disp = tx("Boş")
                elif c_text and c_letter and c_letter != "-":
                    user_disp = f"{c_letter}) {c_text}"
                else:
                    user_disp = c_text or c_letter or "-"

                r_letter = clean_pdf_text(ans.get("correct_letter") or "")
                r_text = clean_pdf_text(ans.get("correct_answer") or "")
                right_disp = f"{r_letter}) {r_text}" if (r_letter and r_text) else (r_text or r_letter or "-")

                row = table.row()
                row.cell(str(idx))
                row.cell(f"{diff_lbl}\n{m_code}")
                row.cell(q_text)
                row.cell(user_disp)
                row.cell(right_disp)
                row.cell(st_label, style=FontFace(emphasis="BOLD", color=st_color, fill_color=st_bg, size_pt=8))

    out = pdf.output()
    return bytes(out)
