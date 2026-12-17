from failure_classifier import (classify_failure, annotate_failures, extract_root_cause, FAILURE_GROUPS, ALL_SUBTYPES, SUBTYPE_TO_GROUP, UNKNOWN_SUBTYPE, filter_failures, detect_failure_filter)
import base64, io, os, re, sys
from html import escape
from datetime import date
import streamlit as st
import pandas as pd
import plotly.express as px
import importlib
import db as _db_mod
if not hasattr(_db_mod, "update_action_status") or not hasattr(_db_mod, "save_workflow"):
    importlib.reload(_db_mod)
from db import (
    db, get_complaint, complaints, communications, audit_history, add_contact,
    calculate_nlp_priority, update_manufacturer_report, delete_complaints,
    get_complaints_cache_token, save_investigation, actions, add_action,
    update_action_status, format_tr_datetime, get_workflow, save_workflow,
    STATUSES, VALIDITIES, ACTION_TYPES, WORKFLOW_DEPARTMENTS,
)
from utils import (
    mark_email_complaint_viewed,
    email_complaint_states,
    analyze_with_llm_json,
    classify_validity,
    _classify_validity_cached,
    register_turkish_pdf_fonts,
    split_pdf_text_chunks,
    sanitize_pdf_filename,
    get_pdf_logger,
)
from nlp_engine import (
    get_semantic_cosine_scores,
    has_affirmative_match,
    _NO_PATIENT_HARM_RE,
    _CLINICAL_RULES,
    _TECHNICAL_RULES,
    describe_nlp_score,
    format_nlp_score,
)
from services.ai_service import translate_and_cache_complaint
from services.mail_service import load_local_env

from model_registry import get_model_numbers, resolve_record_model
from theme import is_dark_mode, apply_plotly_theme, get_nlp_badge_colors


@st.cache_data(ttl=300, show_spinner=False)
def _get_annotated_pool_cached(token, saved_models_tuple):
    all_data = annotate_failures(complaints())
    if all_data.empty:
        return all_data
    prods = all_data["product"].fillna("").astype(str).tolist()
    fnds = all_data["findings"].fillna("").astype(str).tolist()
    plans = all_data["action_plan"].fillna("").astype(str).tolist()
    mvals = all_data["validity"].fillna("").astype(str).tolist() if "validity" in all_data.columns else [""] * len(all_data)
    all_data["Model_Kodu"] = [extract_model_code(pr, fn, saved_models_tuple) for pr, fn in zip(prods, fnds)]
    all_data["Hata_Nedeni"] = all_data["Alt Arıza Türü"]
    all_data["Şikâyet Doğruluğu"] = [_classify_validity_cached(pl, fn, mv) for pl, fn, mv in zip(plans, fnds, mvals)]
    return all_data


def _load_similarity_pools(cid: int, curr_model: str, curr_cause: str, saved_models: list):
    all_data = _get_annotated_pool_cached(get_complaints_cache_token(), tuple(saved_models))
    exact_match_df = same_model_df = same_cause_df = past_data = pd.DataFrame()
    if not all_data.empty:
        past_data = all_data[all_data["id"] != int(cid)]
        if not past_data.empty:
            same_model_df = past_data[past_data["Model_Kodu"] == curr_model]
            same_cause_df = past_data[past_data["Hata_Nedeni"] == curr_cause]
            exact_match_df = past_data[(past_data["Model_Kodu"] == curr_model) & (past_data["Hata_Nedeni"] == curr_cause)]
    return past_data, same_model_df, same_cause_df, exact_match_df


def get_saved_models():
    return get_model_numbers(include_inactive=True)


def extract_model_code(product_str, findings_str, saved_models):
    return resolve_record_model({"product": product_str, "findings": findings_str}, saved_models)


def map_engineering_action(row):
    atype = str(row.get("action_type") or "").strip()
    if atype == "Değişim":
        return "Rulman / Parça Değişimi"
    if atype == "İade":
        return "Hurda / İade İşlemi"
    sol = str(row.get("action_plan") or row.get("Üretilen Çözüm") or "").lower()
    row_val = str(row.get("Şikâyet Doğruluğu") or "")
    if any(k in sol for k in ["not returned", "was not received", "no evaluation was performed", "no conclusion can be drawn", "iade edilmedi"]):
        return "Cihaz İade Edilmedi"
    if row_val == "Şikâyet Yanlış" or any(k in sol for k in ["no defect found", "no fault found", "within specification", "met specification", "operated as intended", "meets specification"]):
        return "Fonksiyon Testi / Tolerans İçi"
    if any(k in sol for k in ["discarded", "scrapped", "disposed", "beyond repair", "not repairable", "hurda", "imha"]):
        return "Hurda / Kullanım Dışı Ayırma"
    if any(k in sol for k in ["replaced", "replacement", "new bearing", "değiştirildi", "parça değişimi", "yenilendi"]):
        return "Rulman / Parça Değişimi"
    if any(k in sol for k in ["repaired", "rework", "overhaul", "refurbish", "serviced", "onarım", "tamir"]):
        return "Yetkili Servis Onarımı"
    if any(k in sol for k in ["cleaned", "lubricat", "autoclave", "steriliz", "bakım", "yağlama"]):
        return "Bakım & Yağlama"
    if not sol or "henüz girilmemiş" in sol or sol.strip() in ["-", "çözüm bekleniyor", "teknik servis incelemesi / çözüm bekleniyor"]:
        return "Aksiyon Belirtilmemiş"
    if any(k in sol for k in ["product analysis", "evaluation determined", "evaluation of the device", "tested", "visual inspection", "laboratory"]):
        return "Laboratuvar Arıza Tespiti"
    return "Teknik Servis İncelemesi"


def extract_damaged_part(row):
    combined = " ".join([
        str(row.get("action_plan") or ""),
        str(row.get("Alt Arıza Türü") or row.get("Hata_Nedeni") or ""),
        str(row.get("Ek Bulgular") or ""),
    ]).lower()
    for keys, val in [
        (["bearing", "rulman", "bilye"], "Rulman Grubu (Bearing)"),
        (["collet", "chuck", "pens", "tool lock", "uch kilitleme", "uç kilitleme", "tutma kaybı", "stuck"], "Pens / Uç Kilidi (Collet)"),
        (["distal tube", "bent leg", "outer tube", "housing", "tüp / gövde", "eğilmesi", "deformasyonu"], "Dış Tüp / Gövde (Housing)"),
        (["bur ", "broken bur", "detached tip", "blade", "kesici uç", "frez"], "Kesici Uç / Ataşman"),
        (["rotor", "shaft", "gear", "vane", "impeller", "mil / dişli"], "Rotor / Mil & Dişli"),
        (["cable", "cord", "wire", "connector", "pin", "kablo", "konnektör"], "Güç Kablosu / Konnektör"),
        (["stator", "coil", "motor", "short circuit", "sargı"], "Motor / Stator Grubu"),
        (["seal", "o-ring", "corrosion", "rust", "pitting", "korozyon", "oksit"], "Sızdırmazlık / Yüzey"),
    ]:
        if any(k in combined for k in keys):
            return val
    return "Belirtilmemiş / Genel"


_SIM_STOPWORDS = {
    "the", "and", "was", "for", "that", "with", "not", "device", "reported", "product",
    "analysis", "evaluation", "determined", "attachment", "during", "procedure", "patient",
    "had", "impact", "this", "from", "were", "have", "been", "could", "issue", "bir", "ve",
    "ile", "için", "olan", "olarak", "cihaz", "ürün", "şikayet",
}


def _tokenize_tech_keywords(text_str: str) -> set:
    words = re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9]{4,}", str(text_str or "").lower())
    return {w for w in words if w not in _SIM_STOPWORDS}


def _highlight_diff_text(raw_text: str, shared_tokens: set, unique_tokens: set) -> str:
    """Metni güvenli şekilde HTML-escape eder; ortak teknik terimleri yumuşak mavi, farklı terimleri yumuşak krem ile vurgular."""
    src = str(raw_text or "").strip() or "Belirtilmemiş"
    parts = re.split(r"([a-zA-ZçğıöşüÇĞİÖŞÜ0-9]{4,})", src)
    out = []
    for piece in parts:
        if not piece:
            continue
        esc_p = escape(piece).replace("\n", "<br>")
        low = piece.lower()
        if len(low) >= 4 and low not in _SIM_STOPWORDS:
            if low in shared_tokens:
                out.append(f'<mark class="k360-hl-shared">{esc_p}</mark>')
                continue
            if low in unique_tokens:
                out.append(f'<mark class="k360-hl-unique">{esc_p}</mark>')
                continue
        out.append(esc_p)
    return "".join(out)


def compute_similarity_scores(pool_df: pd.DataFrame, target_row: dict, curr_model: str, curr_group: str, curr_cause: str, auto_prio: str, curr_validity: str) -> pd.Series:
    """Çok boyutlu mühendislik + çift dilli TF-IDF anlamsal benzerlik skoru (0-100)."""
    if pool_df.empty:
        return pd.Series(dtype=int)

    target_part = extract_damaged_part({
        "action_plan": target_row.get("action_plan"),
        "Alt Arıza Türü": curr_cause,
        "Ek Bulgular": "",
    })
    curr_family = curr_model.split("-")[0] if "-" in str(curr_model) else str(curr_model)[:3]

    cache_tok = get_complaints_cache_token()
    corpus_df = _get_annotated_pool_cached(cache_tok, tuple(get_saved_models()))
    cids = [int(x) for x in pool_df["id"].tolist()]
    sem_scores = get_semantic_cosine_scores(
        corpus_df if not corpus_df.empty else pool_df,
        target_row,
        cids,
        cache_tok,
    )

    models = pool_df["Model_Kodu"].fillna("").astype(str).tolist()
    groups = pool_df["Arıza Grubu"].fillna("").astype(str).tolist() if "Arıza Grubu" in pool_df.columns else [""] * len(pool_df)
    causes = pool_df["Hata_Nedeni"].fillna("").astype(str).tolist()
    extras = pool_df["Ek Bulgular"].fillna("").astype(str).tolist() if "Ek Bulgular" in pool_df.columns else [""] * len(pool_df)
    prios = pool_df["priority"].fillna("").astype(str).tolist() if "priority" in pool_df.columns else [""] * len(pool_df)
    vals = pool_df["Şikâyet Doğruluğu"].fillna("").astype(str).tolist() if "Şikâyet Doğruluğu" in pool_df.columns else [""] * len(pool_df)
    descs = pool_df["description"].fillna("").astype(str).tolist() if "description" in pool_df.columns else [""] * len(pool_df)
    plans = pool_df["action_plan"].fillna("").astype(str).tolist() if "action_plan" in pool_df.columns else [""] * len(pool_df)

    target_tokens = _tokenize_tech_keywords(
        f"{target_row.get('description') or ''} {target_row.get('action_plan') or ''}"
    )
    target_extra_set = {
        x.strip().lower()
        for x in str(classify_failure(target_row).to_record().get("Ek Bulgular") or "").split(";")
        if x.strip() and x.strip() != "Yok"
    }

    scores = []
    for row_id, m, g, c, ex, pr, vl, ds, pl in zip(cids, models, groups, causes, extras, prios, vals, descs, plans):
        s = 0.0
        if m == curr_model:
            s += 30.0
        elif curr_family and m.startswith(curr_family):
            s += 12.0

        if c == curr_cause and curr_cause != UNKNOWN_SUBTYPE:
            s += 30.0
        elif g == curr_group and curr_group != "Sınıflandırılamayan":
            s += 16.0

        ex_set = {x.strip().lower() for x in ex.split(";") if x.strip() and x.strip() != "Yok"}
        if target_extra_set and ex_set:
            j_ex = len(target_extra_set & ex_set) / max(1, len(target_extra_set | ex_set))
            s += 6.0 * j_ex
        elif not target_extra_set and not ex_set and c == curr_cause:
            s += 3.0

        cand_part = extract_damaged_part({"action_plan": pl, "Alt Arıza Türü": c, "Ek Bulgular": ex})
        if target_part != "Belirtilmemiş / Genel" and cand_part == target_part:
            s += 4.0

        cos_sim = sem_scores.get(row_id)
        if cos_sim is not None:
            s += min(24.0, (cos_sim ** 0.72) * 28.0)
        elif target_tokens:
            cand_tokens = _tokenize_tech_keywords(f"{ds} {pl}")
            if cand_tokens:
                j_txt = len(target_tokens & cand_tokens) / max(1, len(target_tokens | cand_tokens))
                s += min(24.0, j_txt * 42.0)

        if pr == auto_prio:
            s += 3.0
        if vl == curr_validity:
            s += 3.0

        scores.append(int(round(min(100.0, max(5.0, s)))))

    return pd.Series(scores, index=pool_df.index)


def sync_complaint_priority(d: dict, preserve_priority: bool = False):
    combined_desc = f"{d.get('description') or ''} {d.get('tr_description') or ''}".strip()
    combined_plan = f"{d.get('action_plan') or ''} {d.get('tr_action_plan') or ''}".strip()
    comp_val = classify_validity(d)
    s_score, p_rank, auto_prio, p_reason = calculate_nlp_priority(
        combined_desc,
        d.get("findings") or "",
        d.get("requested") or "",
        bool(d.get("urgent_return")),
        action_plan=combined_plan,
        validity=comp_val,
    )
    final_prio = (d.get("priority") or auto_prio) if preserve_priority else auto_prio
    cid = d.get("id")
    if cid and (
        d.get("sentiment_score") != s_score
        or d.get("priority_rank") != p_rank
        or d.get("priority") != final_prio
        or d.get("priority_reason") != p_reason
    ):
        try:
            with db() as conn:
                cols = [r[1] for r in conn.execute("PRAGMA table_info(complaints)").fetchall()]
                if "sentiment_score" not in cols: conn.execute("ALTER TABLE complaints ADD COLUMN sentiment_score REAL")
                if "priority_rank" not in cols: conn.execute("ALTER TABLE complaints ADD COLUMN priority_rank REAL")
                if "priority_reason" not in cols: conn.execute("ALTER TABLE complaints ADD COLUMN priority_reason TEXT")
                conn.execute(
                    "UPDATE complaints SET sentiment_score=?, priority_rank=?, priority_reason=?, priority=? WHERE id=?",
                    (s_score, p_rank, p_reason, final_prio, int(cid))
                )
                conn.commit()
            d["priority"] = final_prio
            d["sentiment_score"] = s_score
            d["priority_rank"] = p_rank
            d["priority_reason"] = p_reason
        except Exception:
            pass
    return s_score, p_rank, final_prio, p_reason


@st.cache_data(ttl=300, show_spinner=False)
def _build_fr66_pdf_cached(payload_items: tuple) -> bytes:
    form_data = dict(payload_items)
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    font_reg, font_bold, font_it = register_turkish_pdf_fonts()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=11*mm, rightMargin=11*mm, topMargin=9*mm, bottomMargin=9*mm)
    styles = getSampleStyleSheet()
    s_norm = ParagraphStyle("TRNorm", parent=styles["Normal"], fontName=font_reg, fontSize=8.3, leading=11.2, textColor=colors.HexColor("#0f172a"), wordWrap="CJK")
    s_bold = ParagraphStyle("TRBold", parent=styles["Normal"], fontName=font_bold, fontSize=8.3, leading=11.2, textColor=colors.HexColor("#0f172a"), wordWrap="CJK")
    s_sec = ParagraphStyle("TRSec", parent=styles["Normal"], fontName=font_bold, fontSize=8.8, leading=11.5, textColor=colors.HexColor("#1e293b"))
    s_title = ParagraphStyle("TRTitle", parent=styles["Normal"], fontName=font_bold, fontSize=11, leading=14, alignment=1, textColor=colors.HexColor("#0f172a"))
    s_small = ParagraphStyle("TRSmall", parent=styles["Normal"], fontName=font_reg, fontSize=7.5, leading=10.2, textColor=colors.HexColor("#334155"), wordWrap="CJK")

    def fd(key, default="-"):
        val = form_data.get(key, default)
        return val if val is not None and str(val).strip() != "" else default

    def esc(val):
        s = str(val if val is not None and str(val).strip() != "" else "-")
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")

    def P(val, style=s_norm):
        return Paragraph(esc(val), style)

    def PM(markup_str, style=s_norm):
        return Paragraph(markup_str, style)

    def LBL(label, val, style=s_norm):
        return Paragraph(f"<b>{esc(label)}</b> {esc(val)}", style)

    def chk(cond, label):
        return f"<b>[ X ] {esc(label)}</b>" if cond else f"[ &nbsp; ] {esc(label)}"

    border_col = colors.HexColor("#475569")
    sec_bg = colors.HexColor("#cbd5e1")
    lbl_bg = colors.HexColor("#f8fafc")
    elements = []

    hdr = Table([[
        PM("<b>KALİTE360</b><br/>Kalite Güvence ve Regülasyon", s_norm),
        PM("<b>MÜŞTERİ GERİ BİLDİRİM FORMU</b>", s_title),
        PM(f"<b>Doküman No:</b> FR-66R(06)-TR<br/><b>Tarih:</b> {esc(fd('report_date'))}", s_small)
    ]], colWidths=[52*mm, 84*mm, 52*mm])
    hdr.setStyle(TableStyle([
        ("GRID",(0,0),(-1,-1),0.7,border_col),
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("BACKGROUND",(0,0),(-1,-1),colors.HexColor("#f1f5f9")),
        ("PADDING",(0,0),(-1,-1),5)
    ]))
    elements.extend([hdr, Spacer(1, 2.2*mm)])

    t1 = Table([
        [PM("<b>1. MÜŞTERİ BİLGİLERİ</b>", s_sec), "", "", ""],
        [PM("<b>Müşteri Adı :</b>", s_bold), P(fd("customer_name")), PM("<b>Müşteri Kodu :</b>", s_bold), P(fd("customer_code"))],
        [PM("<b>Geri Bildirimi İleten :</b>", s_bold), P(fd("contact_person")), PM("<b>E-mail :</b>", s_bold), P(fd("email"))],
        [PM("<b>Telefon No :</b>", s_bold), P(fd("phone")), PM("<b>Adres :</b>", s_bold), P(fd("address"))]
    ], colWidths=[40*mm, 54*mm, 36*mm, 58*mm])
    t1.setStyle(TableStyle([
        ("SPAN",(0,0),(-1,0)), ("BACKGROUND",(0,0),(-1,0),sec_bg),
        ("BACKGROUND",(0,1),(0,-1),lbl_bg), ("BACKGROUND",(2,1),(2,-1),lbl_bg),
        ("GRID",(0,0),(-1,-1),0.6,border_col), ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("PADDING",(0,0),(-1,-1),3.5)
    ]))
    elements.extend([t1, Spacer(1, 2.2*mm)])

    t2 = Table([
        [PM("<b>2. ÜRÜN BİLGİLERİ</b>", s_sec), "", "", ""],
        [PM("<b>Ürün Kodu / Sınıfı :</b>", s_bold), P(fd("product_code_class")), PM("<b>Üretim Tarihi :</b>", s_bold), P(fd("mfg_date"))],
        [PM("<b>Ürün Lot / Seri No (MDR) :</b>", s_bold), P(fd("lot_serial_no")), "", ""]
    ], colWidths=[40*mm, 54*mm, 36*mm, 58*mm])
    t2.setStyle(TableStyle([
        ("SPAN",(0,0),(-1,0)), ("SPAN",(1,2),(3,2)), ("BACKGROUND",(0,0),(-1,0),sec_bg),
        ("BACKGROUND",(0,1),(0,-1),lbl_bg), ("BACKGROUND",(2,1),(2,1),lbl_bg),
        ("GRID",(0,0),(-1,-1),0.6,border_col), ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("PADDING",(0,0),(-1,-1),3.5)
    ]))
    elements.extend([t2, Spacer(1, 2.2*mm)])

    fb = fd("feedback_channel", "Yazılı")
    fb_line = f"{chk(fb=='Yazılı','Yazılı')} &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; {chk(fb=='Sözlü','Sözlü')} &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; {chk(fb=='Diğer','Diğer')}"
    prob_chunks = split_pdf_text_chunks(fd("problem_definition"), max_chars=1200)
    t3_rows = [[PM("<b>3. GERİ BİLDİRİM TANIMI / PROBLEM AÇIKLAMASI</b>", s_sec), ""]]
    for pch in prob_chunks:
        t3_rows.append([P(pch), ""])
    meta_r_start = len(t3_rows)
    t3_rows.extend([
        [PM("<i>Geri Bildirim Numarası Regülasyon ve Kalite Güvence Departmanı tarafından atanacaktır.</i>", s_small), LBL("Geri Bildirim No (MŞ):", fd("ms_no"))],
        [PM(f"<b>Geri Bildirim Şekli:</b> &nbsp;&nbsp; {fb_line}", s_norm), ""],
        [LBL("Geri Bildirim Alınma Tarihi:", fd("received_date")), LBL("Geri Bildirimi Alan Personel:", fd("received_by"))],
    ])
    t3_style = [
        ("SPAN", (0, 0), (1, 0)),
        ("SPAN", (0, meta_r_start + 1), (1, meta_r_start + 1)),
        ("BACKGROUND", (0, 0), (1, 0), sec_bg),
        ("BACKGROUND", (0, meta_r_start), (1, meta_r_start + 2), lbl_bg),
        ("BOX", (0, 0), (-1, -1), 0.6, border_col),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, border_col),
        ("LINEBELOW", (0, meta_r_start - 1), (-1, meta_r_start - 1), 0.6, border_col),
        ("GRID", (0, meta_r_start), (-1, -1), 0.6, border_col),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]
    for r_i in range(1, meta_r_start):
        t3_style.append(("SPAN", (0, r_i), (1, r_i)))
        if r_i < meta_r_start - 1:
            t3_style.append(("BOTTOMPADDING", (0, r_i), (1, r_i), 1.5))
        if r_i > 1:
            t3_style.append(("TOPPADDING", (0, r_i), (1, r_i), 1.5))
    t3 = Table(t3_rows, colWidths=[94*mm, 94*mm], repeatRows=1)
    t3.setStyle(TableStyle(t3_style))
    elements.extend([t3, Spacer(1, 2.2*mm)])

    ev = fd("event_type_tr", "Arıza")
    t4 = Table([
        [PM("<b>4. OLAY TÜRÜ</b>", s_sec), "", "", ""],
        [PM(chk(ev=="Ölüm","Ölüm"), s_norm), PM(chk(ev=="Yaralanma","Yaralanma"), s_norm), PM(chk(ev=="Arıza","Arıza"), s_norm), PM(chk(ev=="Diğer","Diğer"), s_norm)]
    ], colWidths=[47*mm]*4)
    t4.setStyle(TableStyle([
        ("SPAN",(0,0),(-1,0)), ("BACKGROUND",(0,0),(-1,0),sec_bg),
        ("GRID",(0,0),(-1,-1),0.6,border_col), ("ALIGN",(0,1),(-1,1),"CENTER"), ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("PADDING",(0,0),(-1,-1),3.5)
    ]))
    elements.extend([t4, Spacer(1, 2.2*mm)])

    mdr_ok = (fd("mdr_required") == "Evet")
    mdr_chunks = split_pdf_text_chunks(fd("mdr_explanation"), max_chars=1200)
    t5_rows = [
        [PM("<b>5. RAPORLAMA (MDR) KARARI</b>", s_sec), "", ""],
        [PM("21 CFR 803 / 2017/745/EU uyarınca kullanıcının/hastanın ciddi yaralanmasına veya ölümüne sebep olma potansiyeline sahip olaylar için <b>MDR raporlama gerekliliklerine uygun mu?</b>", s_small), "", ""],
        [PM(f"{chk(mdr_ok,'Evet')} &nbsp;&nbsp;&nbsp;&nbsp; {chk(not mdr_ok,'Hayır')}", s_norm), LBL("Raporlama Ülkesi:", fd("mdr_country")), LBL("Atanan Numara:", fd("mdr_number"))],
    ]
    mdr_r_start = len(t5_rows)
    for m_idx, m_ch in enumerate(mdr_chunks):
        cell_p = LBL("MDR Karar Açıklaması:", m_ch) if m_idx == 0 else P(m_ch)
        t5_rows.append([cell_p, "", ""])
    mdr_r_end = len(t5_rows) - 1
    t5_rows.append([LBL("Değerlendiren Ad Soyad / Tarih:", fd("mdr_person_date")), "", ""])
    t5_style = [
        ("SPAN", (0, 0), (2, 0)),
        ("SPAN", (0, 1), (2, 1)),
        ("SPAN", (0, mdr_r_end + 1), (2, mdr_r_end + 1)),
        ("BACKGROUND", (0, 0), (2, 0), sec_bg),
        ("BACKGROUND", (0, 2), (2, 2), lbl_bg),
        ("BOX", (0, 0), (-1, -1), 0.6, border_col),
        ("GRID", (0, 0), (-1, 2), 0.6, border_col),
        ("LINEABOVE", (0, mdr_r_end + 1), (-1, mdr_r_end + 1), 0.6, border_col),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 3.5),
    ]
    for r_i in range(mdr_r_start, mdr_r_end + 1):
        t5_style.append(("SPAN", (0, r_i), (2, r_i)))
    t5 = Table(t5_rows, colWidths=[54*mm, 68*mm, 66*mm], repeatRows=1)
    t5.setStyle(TableStyle(t5_style))
    elements.extend([t5, Spacer(1, 2.2*mm)])

    sim_ok = (fd("has_similar") == "Evet")
    eval_chunks = split_pdf_text_chunks(fd("initial_eval"), max_chars=1200)
    inv_chunks = split_pdf_text_chunks(fd("problem_investigation"), max_chars=1200)
    t6_rows = [
        [PM("<b>6. ŞİKÂYETİN SORUŞTURULMASI</b>", s_sec), ""],
        [PM(f"<b>Daha önce benzer şikâyet alındı mı?</b> &nbsp;&nbsp; {chk(sim_ok,'Evet')} &nbsp;&nbsp; {chk(not sim_ok,'Hayır')}", s_norm), LBL("Evet ise MŞ No:", fd("similar_ms_no"))],
    ]
    ev_r_start = len(t6_rows)
    for e_idx, e_ch in enumerate(eval_chunks):
        p_ev = PM(f"<b>İlk Değerlendirme (Üretici / Teknik Servis Bulgusu):</b><br/>{esc(e_ch)}", s_small) if e_idx == 0 else P(e_ch, s_small)
        t6_rows.append([p_ev, ""])
    ev_r_end = len(t6_rows) - 1

    inv_r_start = len(t6_rows)
    for i_idx, i_ch in enumerate(inv_chunks):
        p_inv = PM(f"<b>Problem Başlığı:</b> {esc(fd('problem_title'))}<br/><b>Problem Açıklaması (Kök Neden ve Öncelik Analizi):</b><br/>{esc(i_ch)}", s_norm) if i_idx == 0 else P(i_ch, s_norm)
        t6_rows.append([p_inv, ""])
    inv_r_end = len(t6_rows) - 1
    t6_rows.append([LBL("Sorumlu (Ad Soyad - İmza):", fd("investigator")), LBL("Soruşturma Tarihi:", fd("investigation_date"))])
    foot_r6 = len(t6_rows) - 1

    t6_style = [
        ("SPAN", (0, 0), (1, 0)),
        ("BACKGROUND", (0, 0), (1, 0), sec_bg),
        ("BACKGROUND", (0, foot_r6), (1, foot_r6), lbl_bg),
        ("BOX", (0, 0), (-1, -1), 0.6, border_col),
        ("GRID", (0, 0), (-1, 1), 0.6, border_col),
        ("LINEBELOW", (0, ev_r_end), (-1, ev_r_end), 0.6, border_col),
        ("GRID", (0, foot_r6), (-1, foot_r6), 0.6, border_col),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 3.5),
    ]
    for r_i in range(ev_r_start, inv_r_end + 1):
        t6_style.append(("SPAN", (0, r_i), (1, r_i)))
    t6 = Table(t6_rows, colWidths=[94*mm, 94*mm], repeatRows=1)
    t6.setStyle(TableStyle(t6_style))
    elements.extend([t6, Spacer(1, 2.2*mm)])

    prev_dof, req_dof = (fd("prev_dof_opened") == "Evet"), (fd("dof_required") == "Evet")
    act_chunks = split_pdf_text_chunks(fd("action_activity"), max_chars=1200)
    t7_rows = [[PM("<b>7. AKSİYON BELİRLEME ve KARAR</b>", s_sec), ""]]
    for a_idx, a_ch in enumerate(act_chunks):
        p_act = PM(f"<b>Faaliyet / Alınan Mühendislik Aksiyonu:</b><br/>{esc(a_ch)}", s_norm) if a_idx == 0 else P(a_ch, s_norm)
        t7_rows.append([p_act, ""])
    act_r_end = len(t7_rows) - 1
    t7_rows.extend([
        [PM(f"<b>Benzer şikâyet için önceki DÖF açıldı mı?</b> &nbsp;&nbsp; {chk(prev_dof,'Evet')} &nbsp;&nbsp; {chk(not prev_dof,'Hayır')}", s_norm), LBL("Önceki DÖF No:", fd("prev_dof_no"))],
        [PM(f"<b>Yeni DÖF açılması gerekli mi?</b> &nbsp;&nbsp; {chk(req_dof,'Evet')} &nbsp;&nbsp; {chk(not req_dof,'Hayır')}", s_norm), LBL("Yeni DÖF No:", fd("new_dof_no"))],
        [LBL("Hayır ise açıklaması:", fd("dof_no_reason")), ""],
        [LBL("Onaylayan (Ad Soyad - İmza):", fd("approver")), LBL("Onay Tarihi:", fd("approval_date"))],
    ])
    t7_style = [
        ("SPAN", (0, 0), (1, 0)),
        ("SPAN", (0, act_r_end + 3), (1, act_r_end + 3)),
        ("BACKGROUND", (0, 0), (1, 0), sec_bg),
        ("BACKGROUND", (0, act_r_end + 4), (1, act_r_end + 4), lbl_bg),
        ("BOX", (0, 0), (-1, -1), 0.6, border_col),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, border_col),
        ("GRID", (0, act_r_end + 1), (-1, -1), 0.6, border_col),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 3.5),
    ]
    for r_i in range(1, act_r_end + 1):
        t7_style.append(("SPAN", (0, r_i), (1, r_i)))
    t7 = Table(t7_rows, colWidths=[112*mm, 76*mm], repeatRows=1)
    t7.setStyle(TableStyle(t7_style))
    elements.extend([t7, Spacer(1, 2.2*mm)])

    cl_chunks = split_pdf_text_chunks(fd("closure_comments"), max_chars=1200)
    t8_rows = [[PM("<b>8. KAPATMA</b>", s_sec), ""]]
    for c_idx, c_ch in enumerate(cl_chunks):
        p_cl = PM(f"<b>Kapatma Yorumları:</b><br/>{esc(c_ch)}", s_norm) if c_idx == 0 else P(c_ch, s_norm)
        t8_rows.append([p_cl, ""])
    cl_r_end = len(t8_rows) - 1
    t8_rows.extend([
        [LBL("Kapatan Ad Soyad:", fd("closed_by")), LBL("Kapatma Tarihi:", fd("closure_date"))],
        [LBL("Kalite Yönetim Sistemleri Müdürü (Ad Soyad - İmza):", fd("qm_manager")), LBL("Onay Tarihi:", fd("qm_date"))],
    ])
    t8_style = [
        ("SPAN", (0, 0), (1, 0)),
        ("BACKGROUND", (0, 0), (1, 0), sec_bg),
        ("BACKGROUND", (0, cl_r_end + 1), (1, cl_r_end + 2), lbl_bg),
        ("BOX", (0, 0), (-1, -1), 0.6, border_col),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, border_col),
        ("GRID", (0, cl_r_end + 1), (-1, -1), 0.6, border_col),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING", (0, 0), (-1, -1), 3.5),
    ]
    for r_i in range(1, cl_r_end + 1):
        t8_style.append(("SPAN", (0, r_i), (1, r_i)))
    t8 = Table(t8_rows, colWidths=[112*mm, 76*mm], repeatRows=1)
    t8.setStyle(TableStyle(t8_style))
    elements.append(t8)

    doc.build(elements)
    pdf_bytes = buf.getvalue()
    buf.close()
    return pdf_bytes


def build_fr66_pdf(form_data: dict) -> bytes:
    """FR-66R(06)-TR Müşteri Geri Bildirim Formu'nu önbellekli PDF olarak üretir."""
    payload_items = tuple(sorted((str(k), str(v if v is not None else "")) for k, v in form_data.items()))
    return _build_fr66_pdf_cached(payload_items)


_SD_BACK_URI = "data:image/svg+xml;base64," + base64.b64encode(
    b"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#1d4ed8' stroke-width='2.3' stroke-linecap='round' stroke-linejoin='round'><path d='M19 12H5'/><path d='m12 19-7-7 7-7'/></svg>"
).decode("ascii")
_SD_PREV_URI = "data:image/svg+xml;base64," + base64.b64encode(
    b"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#4338ca' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'><polyline points='9 14 4 9 9 4'/><path d='M20 20v-7a4 4 0 0 0-4-4H4'/></svg>"
).decode("ascii")
_SD_TRASH_URI = "data:image/svg+xml;base64," + base64.b64encode(
    b"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#dc2626' stroke-width='2.1' stroke-linecap='round' stroke-linejoin='round'><path d='M3 6h18'/><path d='M8 6V4a1.5 1.5 0 0 1 1.5-1.5h5A1.5 1.5 0 0 1 16 4v2'/><path d='M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6'/><path d='M10 11v6M14 11v6'/></svg>"
).decode("ascii")

DETAIL_CSS = ("""
<style>
.block-container:has(.k360-detail-marker) [role="radiogroup"] strong {
    font-size: 0.94rem !important;
    font-weight: 800 !important;
    color: #0b356b !important;
}
.block-container:has(.k360-detail-marker) { padding-top: 1.15rem !important; padding-bottom: 2.5rem !important; }
.block-container:has(.k360-detail-marker) [data-testid="stHeaderActionElements"] { display: none !important; }
[data-testid="stAppViewContainer"]:has(.k360-detail-marker) {
    background:
        radial-gradient(ellipse 68% 48% at 88% 4%, rgba(203, 224, 252, 0.48) 0%, rgba(230, 241, 254, 0.18) 52%, transparent 78%),
        linear-gradient(180deg, #f4f8fe 0%, #eff5fd 100%) !important;
}
[data-testid="stAppViewContainer"]:has(.k360-detail-marker) [data-testid="stTextInput"] [data-baseweb="input"],
[data-testid="stAppViewContainer"]:has(.k360-detail-marker) [data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stAppViewContainer"]:has(.k360-detail-marker) [data-testid="stDateInput"] [data-baseweb="input"],
[data-testid="stAppViewContainer"]:has(.k360-detail-marker) [data-testid="stTextArea"] textarea {
    background-color: #f3f7fd !important;
    border: 1px solid #dce6f5 !important;
    border-radius: 10px !important;
    box-shadow: none !important;
}
[data-testid="stAppViewContainer"]:has(.k360-detail-marker) [data-testid="stDataFrame"] {
    --gdg-bg-header: #e8f1fd !important;
    --gdg-text-header: #0d264a !important;
    --gdg-bg-cell: #ffffff !important;
    --gdg-border-color: #e7eff9 !important;
    border: 1px solid #dfeaf8 !important;
    border-radius: 12px !important;
    overflow: hidden !important;
}
.k360-subtab-card {
    background: #ffffff; border: 1px solid #dbe7f7; border-radius: 18px;
    padding: 20px 22px; box-shadow: 0 8px 26px rgba(15, 52, 108, 0.05); margin-bottom: 16px;
}
[data-testid="stAppViewContainer"]:has(.k360-detail-marker) [data-testid="stVerticalBlockBorderWrapper"],
[class*="st-key-sd_card_"],
.st-key-sim_table_wrap {
    background: #ffffff !important;
    border: 1px solid #dbe7f7 !important;
    border-radius: 18px !important;
    padding: 18px 20px 16px 20px !important;
    box-shadow: 0 8px 24px rgba(15, 52, 108, 0.05) !important;
    margin-bottom: 14px !important;
    overflow: visible !important;
}
[data-testid="stAppViewContainer"]:has(.k360-detail-marker) [data-testid="stForm"] {
    background: #ffffff !important;
    border-color: #dbe7f7 !important;
    border-radius: 16px !important;
}

/* Alt Sekme Başlık Satırı ve Hover (i) Rehber İkonu */
.k360-sec-hdr-row {
    display: flex; align-items: center; gap: 8px; margin-bottom: 12px; flex-wrap: wrap;
}
.k360-hover-info {
    position: relative; display: inline-flex; align-items: center; z-index: 999; vertical-align: middle;
}
.k360-hover-icon {
    width: 21px; height: 21px; border-radius: 50%;
    background: rgba(37, 99, 235, 0.12); border: 1.5px solid rgba(37, 99, 235, 0.42);
    color: #1d4ed8; font-size: 12.5px; font-weight: 800; font-family: Georgia, serif;
    display: inline-flex; align-items: center; justify-content: center;
    cursor: pointer; transition: all 0.16s ease; user-select: none;
}
.k360-hover-info:hover .k360-hover-icon {
    background: #2563eb; color: #ffffff; border-color: #1d4ed8; transform: scale(1.06);
}
.k360-hover-tip {
    visibility: hidden; opacity: 0; width: min(390px, 82vw);
    background: #0f172a; color: #f8fafc; text-align: left;
    border-radius: 12px; padding: 12px 15px;
    position: absolute; top: calc(100% + 8px); left: 0; z-index: 99999;
    font-size: 12.5px; font-weight: 400; line-height: 1.52;
    box-shadow: 0 16px 36px rgba(15, 23, 42, 0.34);
    border: 1px solid rgba(148, 163, 184, 0.30);
    transition: opacity 0.16s ease, visibility 0.16s ease;
    pointer-events: none;
}
.k360-hover-tip strong.tip-h {
    color: #38bdf8; display: block; font-size: 13px; font-weight: 700; margin-bottom: 4px;
}
.k360-hover-info:hover .k360-hover-tip { visibility: visible; opacity: 1; }

/* Üst Aksiyon Çubuğu */
.st-key-sd_back_btn_wrap button {
    border-radius: 12px !important; min-height: 42px !important;
    background: linear-gradient(180deg, #ffffff 0%, #eff6ff 100%) !important;
    border: 1.5px solid #93c5fd !important; color: #1d4ed8 !important;
    box-shadow: 0 3px 10px rgba(37, 99, 235, 0.08) !important;
    transition: all 0.16s ease !important;
}
.st-key-sd_back_btn_wrap button:hover {
    background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%) !important;
    border-color: #3b82f6 !important; transform: translateX(-2px) !important;
    box-shadow: 0 6px 16px rgba(37, 99, 235, 0.16) !important;
}
.st-key-sd_back_btn_wrap button p {
    color: #1d4ed8 !important; font-weight: 750 !important; font-size: 13.5px !important;
    display: inline-flex !important; align-items: center !important; gap: 8px !important; margin: 0 !important;
}
.st-key-sd_back_btn_wrap button p::before {
    content: ""; display: inline-block; width: 16px; height: 16px;
    background-image: url("__SD_BACK_URI__"); background-size: contain; background-repeat: no-repeat; background-position: center;
}

.st-key-sd_prev_btn_wrap button {
    border-radius: 12px !important; min-height: 42px !important;
    background: linear-gradient(180deg, #ffffff 0%, #eef2ff 100%) !important;
    border: 1.5px solid #a5b4fc !important; color: #4338ca !important;
    box-shadow: 0 3px 10px rgba(67, 56, 202, 0.08) !important;
    transition: all 0.16s ease !important;
}
.st-key-sd_prev_btn_wrap button:hover { background: #e0e7ff !important; border-color: #6366f1 !important; }
.st-key-sd_prev_btn_wrap button p {
    color: #4338ca !important; font-weight: 750 !important; font-size: 13px !important;
    display: inline-flex !important; align-items: center !important; gap: 7px !important; margin: 0 !important;
}
.st-key-sd_prev_btn_wrap button p::before {
    content: ""; display: inline-block; width: 15px; height: 15px;
    background-image: url("__SD_PREV_URI__"); background-size: contain; background-repeat: no-repeat; background-position: center;
}

.st-key-sd_del_btn_wrap [data-testid="stPopover"] > div > button {
    border-radius: 12px !important; min-height: 42px !important;
    border: 1.5px solid #f87171 !important;
    background: linear-gradient(180deg, #fffafa 0%, #fef2f2 100%) !important;
    color: #dc2626 !important;
    box-shadow: 0 3px 10px rgba(220, 38, 38, 0.08) !important;
    transition: all 0.16s ease !important;
}
.st-key-sd_del_btn_wrap [data-testid="stPopover"] > div > button:hover {
    background: #fee2e2 !important; border-color: #dc2626 !important;
    box-shadow: 0 6px 16px rgba(220, 38, 38, 0.16) !important; transform: translateY(-1px) !important;
}
.st-key-sd_del_btn_wrap [data-testid="stPopover"] > div > button p {
    color: #dc2626 !important; font-weight: 750 !important; font-size: 13.5px !important;
    display: inline-flex !important; align-items: center !important; gap: 7px !important; margin: 0 !important;
}
.st-key-sd_del_btn_wrap [data-testid="stPopover"] > div > button p::before {
    content: ""; display: inline-block; width: 16px; height: 16px;
    background-image: url("__SD_TRASH_URI__"); background-size: contain; background-repeat: no-repeat; background-position: center;
}

.k360-detail-marker { display: none; }
.k360-eyebrow { color: #64748b; font-size: .72rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; margin-bottom: .55rem; }

/* Hızlı (Lazy) Üst 7'li Sekme Barı — Sadece Aktif Sekme Çalışır */
.st-key-k360_sd_tab_bar {
    background: linear-gradient(90deg, #f8fbff 0%, #eef5fd 68%, #e1effc 100%) !important;
    border: 1px solid #dbe7f5 !important;
    border-radius: 14px !important;
    padding: 4px 12px 0 12px !important;
    margin-bottom: 16px !important;
    box-shadow: 0 3px 12px rgba(15, 38, 74, 0.04) !important;
    box-sizing: border-box !important;
    overflow-x: auto !important;
    overflow-y: hidden !important;
}
.st-key-k360_sd_tab_bar [data-testid="stHorizontalBlock"] {
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 6px !important;
}
.st-key-k360_sd_tab_bar [data-testid="stColumn"],
.st-key-k360_sd_tab_bar [data-testid="column"] {
    min-width: fit-content !important;
}
.st-key-k360_sd_tab_bar button[kind="secondary"],
.st-key-k360_sd_tab_bar button[kind="primary"] {
    background: transparent !important;
    border: none !important;
    border-bottom: 3px solid transparent !important;
    border-radius: 0 !important;
    padding: 9px 6px 10px 6px !important;
    min-height: 0 !important;
    box-shadow: none !important;
    white-space: nowrap !important;
    transition: color 0.15s ease, border-color 0.15s ease !important;
}
.st-key-k360_sd_tab_bar button[kind="secondary"] p {
    font-size: 0.84rem !important;
    font-weight: 600 !important;
    color: #475569 !important;
    margin: 0 !important;
}
.st-key-k360_sd_tab_bar button[kind="secondary"]:hover {
    background: transparent !important;
    border-color: transparent !important;
}
.st-key-k360_sd_tab_bar button[kind="secondary"]:hover p {
    color: #155eef !important;
}
.st-key-k360_sd_tab_bar button[kind="primary"],
.st-key-k360_sd_tab_bar button[kind="primary"]:hover {
    background: transparent !important;
    border: none !important;
    border-bottom: 3px solid #155eef !important;
    border-radius: 0 !important;
    box-shadow: none !important;
}
.st-key-k360_sd_tab_bar button[kind="primary"] p {
    font-size: 0.84rem !important;
    font-weight: 750 !important;
    color: #155eef !important;
    margin: 0 !important;
}
.k360-sd-tab-badge-cell {
    display: flex; align-items: center; justify-content: flex-end; padding-bottom: 4px;
}

/* Sağ Üst SK-No ve Durum Rozetleri */
.k360-top-meta-wrap {
    display: flex; align-items: center; justify-content: flex-end; gap: 8px; min-height: 42px; flex-wrap: wrap;
}
.k360-meta-pill {
    display: inline-flex; align-items: center; gap: 7px;
    padding: 7px 13px; border-radius: 11px; font-size: 12.5px; font-weight: 650; line-height: 1.2;
    box-shadow: 0 2px 8px rgba(15, 38, 74, 0.045);
}
.k360-meta-pill.closed { background: #ecfdf5; border: 1px solid #a7f3d0; color: #065f46; }
.k360-meta-pill.open { background: #eff6ff; border: 1px solid #bfdbfe; color: #1e40af; }
.k360-meta-pill.owner { background: #ffffff; border: 1px solid #cfe0f5; color: #1e3a5f; }
.k360-meta-pill strong { font-weight: 800; }
.k360-sk-pill {
    display: inline-flex; align-items: center; gap: 7px;
    background: #ffffff; border: 1px solid #cfe0f5; border-radius: 999px;
    padding: 5px 12px; font-size: 11.8px; font-weight: 750; color: #1e3a5f;
    box-shadow: 0 2px 6px rgba(15, 38, 74, 0.06); white-space: nowrap;
}
.k360-sk-dot { width: 8px; height: 8px; border-radius: 50%; background: #10b981; display: inline-block; }
.k360-sk-dot.open { background: #3b82f6; }
"""
    .replace("__SD_BACK_URI__", _SD_BACK_URI)
    .replace("__SD_PREV_URI__", _SD_PREV_URI)
    .replace("__SD_TRASH_URI__", _SD_TRASH_URI)
) + """

/* Kurumsal Detay Kartları */
.k360-v2-grid-top {
    display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.06fr);
    gap: 18px; align-items: stretch; margin-bottom: 18px;
}
.k360-v2-grid-bot {
    display: grid; grid-template-columns: minmax(0, 0.94fr) minmax(0, 1.06fr);
    gap: 18px; align-items: stretch; margin-bottom: 16px;
}
.k360-v2-card {
    background: #ffffff;
    border: 1px solid #dfe9f5;
    border-radius: 18px;
    box-shadow: 0 8px 26px rgba(15, 38, 74, 0.06);
    overflow: visible;
    display: flex; flex-direction: column;
    position: relative;
}
.k360-v2-card.soft-wave {
    background:
        radial-gradient(120% 90% at 96% 8%, rgba(219, 234, 254, 0.55) 0%, rgba(239, 246, 255, 0.2) 42%, #ffffff 72%);
}

/* Kart 1: Ürün ve Kayıt Bilgileri */
.k360-pcard-hdr { display: flex; align-items: center; gap: 13px; padding: 20px 22px 14px 22px; }
.k360-navy-circle {
    width: 44px; height: 44px; border-radius: 50%;
    background: linear-gradient(135deg, #0b356b 0%, #16519f 100%);
    color: #ffffff; display: inline-flex; align-items: center; justify-content: center;
    flex-shrink: 0; box-shadow: 0 4px 12px rgba(11, 53, 107, 0.22);
}
.k360-navy-circle svg { width: 22px; height: 22px; }
.k360-hdr-t { font-size: 1.08rem; font-weight: 800; color: #0f172a; margin: 0; line-height: 1.22; letter-spacing: -0.015em; }
.k360-hdr-s { font-size: 0.78rem; color: #64748b; margin: 2px 0 0 0; font-weight: 500; }

.k360-pcard-body {
    padding: 4px 22px 20px 22px;
    display: flex; flex-direction: column; gap: 14px; flex: 1; justify-content: space-between;
}
.k360-item-row { display: flex; align-items: center; gap: 12px; min-width: 0; }
.k360-ic-tile {
    width: 36px; height: 36px; border-radius: 10px;
    background: #eaf2fd; border: 1px solid #d4e4fa; color: #1d63c6;
    display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.k360-ic-tile svg { width: 18px; height: 18px; }
.k360-item-lbl { font-size: 0.75rem; color: #64748b; font-weight: 500; margin-bottom: 2px; }
.k360-item-val { font-size: 0.92rem; color: #0f172a; font-weight: 750; line-height: 1.3; overflow-wrap: anywhere; }

/* Kart 2: Olay ve Öncelik Değerlendirmesi */
.k360-ecard-banner {
    background: linear-gradient(135deg, #092c5e 0%, #124891 58%, #1d62bd 100%);
    border-radius: 17px 17px 0 0;
    padding: 16px 20px;
    display: flex; align-items: center; justify-content: space-between; gap: 10px 12px;
    flex-wrap: wrap; color: #ffffff;
}
.k360-ecard-hdr-l { display: flex; align-items: center; gap: 12px; }
.k360-glass-ic {
    width: 40px; height: 40px; border-radius: 11px;
    background: rgba(255, 255, 255, 0.14); border: 1px solid rgba(255, 255, 255, 0.24);
    display: inline-flex; align-items: center; justify-content: center; color: #7dd3fc; flex-shrink: 0;
}
.k360-glass-ic svg { width: 21px; height: 21px; }
.k360-ecard-t { font-size: 1.05rem; font-weight: 800; color: #ffffff !important; margin: 0; line-height: 1.22; }
.k360-ecard-s { font-size: 0.76rem; color: #cbd5e1 !important; margin: 2px 0 0 0; }

.k360-prio-pill {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 5px 12px; border-radius: 999px; font-size: 0.76rem; font-weight: 750; white-space: nowrap;
}
.k360-prio-pill.kritik { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }
.k360-prio-pill.yuksek { background: #fde68a; color: #78350f; border: 1px solid #fcd34d; }
.k360-prio-pill.orta { background: #fef3c7; color: #92400e; border: 1px solid #fde68a; }
.k360-prio-pill.dusuk { background: #dcfce7; color: #166534; border: 1px solid #86efac; }

.k360-ecard-body { padding: 16px 22px 16px 22px; display: flex; flex-direction: column; gap: 13px; flex: 1; justify-content: space-between; }
.k360-ecard-mid { display: grid; grid-template-columns: minmax(0, 1.15fr) auto; gap: 16px; align-items: center; }
.k360-ecard-left { display: flex; flex-direction: column; gap: 13px; padding-right: 12px; border-right: 1px solid #e2e8f0; }
.k360-ring-wrap { display: flex; align-items: center; gap: 12px; padding-left: 4px; }
.k360-ring-meta-lbl { font-size: 0.78rem; color: #64748b; font-weight: 600; margin-bottom: 2px; }
.k360-ring-meta-val { font-size: 1.45rem; font-weight: 850; color: #0f172a; line-height: 1.1; }
.k360-ring-meta-val span { font-size: 0.85rem; font-weight: 500; color: #64748b; }

.k360-bar-track { height: 7px; border-radius: 999px; background: #e2e8f0; overflow: hidden; }
.k360-bar-fill { height: 100%; border-radius: inherit; background: linear-gradient(90deg, #1d63dc 0%, #38bdf8 100%); }

/* NLP Göstergesi ve -1 / 0 / +1 Ölçek Alanı */
.k360-nlp-panel {
    background: #f8fbff; border: 1px solid #dce7f5; border-radius: 12px;
    padding: 10px 13px; display: flex; flex-direction: column; gap: 8px;
}
.k360-nlp-top-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.k360-nlp-main-left { display: inline-flex; align-items: center; gap: 7px; flex-wrap: wrap; min-width: 0; }
.k360-nlp-score-badge {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 3px 10px; border-radius: 8px; font-size: 0.80rem; font-weight: 800;
    letter-spacing: -0.01em; white-space: nowrap;
}
.k360-nlp-scale-tag {
    display: inline-flex; align-items: center; padding: 2.5px 8.5px;
    border-radius: 999px; font-size: 0.73rem; font-weight: 750; white-space: nowrap;
}
.k360-nlp-reason-txt { font-size: 0.79rem; color: #1e293b; font-weight: 650; line-height: 1.35; }
.k360-nlp-src-wrap { display: inline-flex; align-items: center; gap: 6px; flex-shrink: 0; }
.k360-nlp-source-pill {
    display: inline-flex; align-items: center; gap: 4px;
    background: #eef4fc; border: 1px solid #d4e3f6; color: #334e73;
    border-radius: 6px; padding: 2px 7px; font-size: 0.69rem; font-weight: 700; white-space: nowrap;
}
.k360-nlp-tip-right .k360-hover-tip {
    left: auto; right: 0; top: auto; bottom: calc(100% + 9px); width: min(410px, 84vw);
}
.k360-nlp-meter-wrap { display: flex; flex-direction: column; gap: 3px; }
.k360-nlp-meter-track {
    position: relative; height: 7px; border-radius: 999px;
    background: linear-gradient(90deg, #dc2626 0%, #f87171 28%, #94a3b8 50%, #4ade80 72%, #16a34a 100%);
    margin: 3px 0 2px 0;
}
.k360-nlp-meter-zero {
    position: absolute; left: 50%; top: -3px; bottom: -3px; width: 2px;
    background: #475569; transform: translateX(-50%); border-radius: 2px;
}
.k360-nlp-meter-dot {
    position: absolute; top: 50%; width: 13px; height: 13px; border-radius: 50%;
    border: 2.2px solid #ffffff; box-shadow: 0 1px 5px rgba(15, 23, 42, 0.35);
    transform: translate(-50%, -50%); z-index: 2;
}
.k360-nlp-meter-labels { display: flex; align-items: center; justify-content: space-between; font-size: 0.68rem; font-weight: 700; line-height: 1.1; }
.k360-nlp-explain-box { font-size: 0.74rem; color: #334155; line-height: 1.46; border-top: 1px solid #e4edf8; padding-top: 6px; }
.k360-nlp-explain-box strong { color: #0f294d; font-weight: 750; }

/* Raporlama Formu */
[class*="st-key-sd_card_t6"] [data-testid="stHorizontalBlock"] { align-items: center !important; gap: 16px !important; }
[class*="st-key-sd_card_t6"] [data-testid="stDownloadButton"] { display: flex !important; justify-content: flex-end !important; width: 100% !important; margin-left: 0 !important; }
[class*="st-key-sd_card_t6"] [data-testid="stDownloadButton"] button {
    width: auto !important; max-width: 100% !important; min-height: 44px !important;
    padding: 8px 18px !important; border-radius: 11px !important; font-weight: 700 !important; white-space: nowrap !important;
}
[class*="st-key-sd_rp_bot_dl"] [data-testid="stDownloadButton"] { display: flex !important; justify-content: flex-end !important; }
[class*="st-key-sd_rp_bot_dl"] [data-testid="stDownloadButton"] button {
    width: auto !important; min-width: 240px !important; min-height: 44px !important;
    padding: 8px 20px !important; border-radius: 11px !important; font-weight: 700 !important;
}
@media (max-width: 1180px) {
    [class*="st-key-sd_card_t6"] [data-testid="stDownloadButton"],
    [class*="st-key-sd_rp_bot_dl"] [data-testid="stDownloadButton"] { justify-content: flex-start !important; }
    [class*="st-key-sd_card_t6"] [data-testid="stDownloadButton"] button,
    [class*="st-key-sd_rp_bot_dl"] [data-testid="stDownloadButton"] button { width: 100% !important; white-space: normal !important; }
}
.k360-rp-meta-strip { display: flex; align-items: center; gap: 7px 10px; flex-wrap: wrap; margin-top: 8px; }
.k360-rp-chip {
    display: inline-flex; align-items: center; gap: 5px;
    background: #f4f8fe; border: 1px solid #d6e4f7; border-radius: 8px;
    padding: 4px 10px; font-size: 0.78rem; color: #334e73; font-weight: 600;
}
.k360-rp-chip strong { color: #0b2447; font-weight: 800; }
.k360-rp-sec-title {
    font-size: 0.78rem; font-weight: 800; color: #1d4ed8;
    text-transform: uppercase; letter-spacing: 0.04em;
    margin: 10px 0 8px 0; padding-bottom: 4px; border-bottom: 1px solid #e6effa;
}

/* Kart 3: Arıza Sınıflandırması */
.k360-fcard-hdr { display: flex; align-items: center; gap: 12px; padding: 18px 22px 12px 22px; }
.k360-layer-ic {
    width: 40px; height: 40px; border-radius: 11px; background: #eaf2fd; color: #0b4a99;
    display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.k360-layer-ic svg { width: 22px; height: 22px; }
.k360-fcard-rows { padding: 2px 20px 18px 20px; display: flex; flex-direction: column; gap: 8px; flex: 1; justify-content: center; }
.k360-frow {
    display: grid; grid-template-columns: 30px minmax(110px, 152px) minmax(0, 1fr);
    align-items: center; gap: 10px; background: #f5f8fc; border: 1px solid #e6eef8;
    border-radius: 11px; padding: 8px 12px;
}
.k360-frow-ic { width: 26px; height: 26px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }
.k360-frow-ic svg { width: 15px; height: 15px; }
.k360-frow-ic.blue { background: #dbeafe; color: #1d4ed8; }
.k360-frow-ic.indigo { background: #e0e7ff; color: #4338ca; }
.k360-frow-ic.purple { background: #ede9fe; color: #6d28d9; }
.k360-frow-ic.green { background: #dcfce7; color: #15803d; }
.k360-frow-ic.amber { background: #fef3c7; color: #b45309; }
.k360-frow-lbl { font-size: 0.78rem; color: #475569; font-weight: 600; }
.k360-frow-val { font-size: 0.84rem; color: #0f172a; font-weight: 750; line-height: 1.35; overflow-wrap: anywhere; }

/* Kart 4: NLP Analiz Sonuçları */
.k360-ncard-banner {
    background: linear-gradient(135deg, #4338ca 0%, #5b46e5 55%, #7c5dfa 100%);
    border-radius: 17px 17px 0 0; padding: 16px 20px 15px 20px;
    display: flex; flex-direction: column; align-items: stretch; gap: 12px; color: #ffffff;
}
.k360-ncard-banner-top { display: flex; align-items: center; justify-content: space-between; gap: 10px 12px; flex-wrap: wrap; width: 100%; }
.k360-ai-chip-ic {
    width: 40px; height: 40px; border-radius: 11px;
    background: rgba(255, 255, 255, 0.16); border: 1px solid rgba(255, 255, 255, 0.28);
    display: inline-flex; align-items: center; justify-content: center; color: #ffffff;
    font-size: 0.78rem; font-weight: 900; flex-shrink: 0;
}
.k360-ai-chip-ic svg { width: 22px; height: 22px; }
.k360-done-pill {
    display: inline-flex; align-items: center; gap: 5px;
    background: rgba(255, 255, 255, 0.94); color: #4338ca;
    padding: 5px 12px; border-radius: 999px; font-size: 0.75rem; font-weight: 750; white-space: nowrap;
}
.k360-ncard-body { padding: 15px 20px 18px 20px; display: flex; flex-direction: column; gap: 12px; flex: 1; justify-content: space-between; }
.k360-ncard-scale-box {
    background: rgba(255, 255, 255, 0.97); border: 1px solid rgba(255, 255, 255, 0.72);
    border-radius: 12px; padding: 9px 13px 8px 13px;
    display: flex; flex-direction: column; gap: 6px;
    box-shadow: 0 4px 14px rgba(30, 27, 75, 0.16); color: #0f172a; width: 100%; box-sizing: border-box;
}
.k360-nlp-triples { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; align-items: center; }
.k360-ntile { display: flex; align-items: center; gap: 9px; min-width: 0; padding-right: 8px; border-right: 1px solid #e2e8f0; }
.k360-ntile:last-child { border-right: none; padding-right: 0; }
.k360-ntile-ic { width: 34px; height: 34px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }
.k360-ntile-ic svg { width: 17px; height: 17px; }
.k360-ntile-ic.green { background: #dcfce7; color: #16a34a; }
.k360-ntile-ic.rose { background: #fee2e2; color: #dc2626; }
.k360-ntile-ic.blue { background: #dbeafe; color: #2563eb; }
.k360-ntile-ic.amber { background: #fef3c7; color: #d97706; }
.k360-ntile-ic.gray { background: #f1f5f9; color: #475569; }
.k360-ntile-lbl { font-size: 0.72rem; color: #64748b; font-weight: 600; margin-bottom: 3px; white-space: nowrap; }
.k360-ntile-tag {
    display: inline-block; padding: 2.5px 8.5px; border-radius: 7px;
    font-size: 0.74rem; font-weight: 750; line-height: 1.3; max-width: 100%;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.k360-ntile-tag.rose { background: #fee2e2; color: #b91c1c; border: 1px solid #fecaca; }
.k360-ntile-tag.blue { background: #dbeafe; color: #1d4ed8; }
.k360-ntile-tag.green { background: #dcfce7; color: #15803d; border: 1px solid #bbf7d0; }
.k360-ntile-tag.amber { background: #fef3c7; color: #b45309; }
.k360-ntile-tag.gray { background: #f1f5f9; color: #475569; border: 1px solid #cbd5e1; }

.k360-nlp-highlights {
    position: relative; overflow: hidden;
    background: linear-gradient(135deg, #f3f5fc 0%, #eef2ff 100%);
    border: 1px solid #dce3f9; border-radius: 13px; padding: 13px 16px;
}
.k360-nlp-hl-title { display: flex; align-items: center; gap: 7px; font-size: 0.86rem; font-weight: 800; color: #1e293b; margin-bottom: 7px; position: relative; z-index: 2; }
.k360-nlp-hl-list { margin: 0; padding-left: 18px; font-size: 0.80rem; color: #334155; line-height: 1.58; position: relative; z-index: 2; max-width: 86%; }
.k360-nlp-hl-list li + li { margin-top: 3px; }
.k360-nlp-mesh { position: absolute; right: -8px; bottom: -10px; width: 125px; height: 110px; opacity: 0.35; pointer-events: none; z-index: 1; }

/* Metin Kartları ve Genel Butonlar */
.k360-card { border: 1px solid #dfe9f5; border-radius: 15px; padding: 20px 24px; margin: 4px 0 16px; background: #ffffff; box-shadow: 0 4px 14px rgba(15, 38, 74, 0.04); min-width: 0; }
.k360-card h3 { font-size: 1rem; font-weight: 750; letter-spacing: -.015em; padding: 0; margin: 0 0 12px; color: #0b4a99; }
.k360-narrative.solution h3 { color: #0f766e; }
.block-container:has(.k360-detail-marker) [data-testid="stHeading"] :is(h2, h3, h4, h5) { color: #0369a1; }
.k360-note { color: #64748b; font-size: .79rem; line-height: 1.65; margin-top: 10px; overflow-wrap: anywhere; }
.k360-narrative { border-left: 4px solid #1d63c6; }
.k360-narrative.solution { border-left-color: #0d9488; }
.k360-text { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.8; font-size: .9rem; color: #1e293b; }
.block-container:has(.k360-detail-marker) button[kind="primary"] { background: #155eef; border-color: #155eef; color: white; border-radius: 9px; }
.block-container:has(.k360-detail-marker) button[kind="primary"]:hover { background: #0f4bc4; border-color: #0f4bc4; }
.block-container:has(.k360-detail-marker) [data-testid="stForm"] { border-radius: 12px; }

/* Tarihçe ve Benzerlik */
.k360-sim-dna-banner {
    background: linear-gradient(135deg, #092c5e 0%, #124891 58%, #1d62bd 100%);
    border: 1px solid #0c3973; border-radius: 18px; padding: 18px 22px;
    color: #ffffff; box-shadow: 0 8px 24px rgba(9, 44, 94, 0.14); margin-bottom: 14px;
}
.k360-sim-dna-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
.k360-sim-dna-ic {
    width: 42px; height: 42px; border-radius: 11px;
    background: rgba(255, 255, 255, 0.14); border: 1px solid rgba(255, 255, 255, 0.24);
    display: inline-flex; align-items: center; justify-content: center; color: #7dd3fc; flex-shrink: 0;
}
.k360-sim-dna-ic svg { width: 21px; height: 21px; }
.k360-sim-dna-title { font-size: 1.08rem; font-weight: 800; color: #ffffff !important; margin: 0; line-height: 1.22; }
.k360-sim-dna-sub { font-size: 0.79rem; color: #cbd5e1 !important; margin: 2px 0 0 0; font-weight: 500; }
.k360-sim-capa-pill { display: inline-flex; align-items: center; gap: 6px; padding: 6px 13px; border-radius: 999px; font-size: 0.75rem; font-weight: 750; }
.k360-sim-capa-pill.warn { background: #fef3c7; color: #92400e; border: 1px solid #fde68a; }
.k360-sim-capa-pill.ok { background: #dcfce7; color: #166534; border: 1px solid #86efac; }
.k360-sim-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.k360-sim-chip { background: rgba(255, 255, 255, 0.13); border: 1px solid rgba(255, 255, 255, 0.24); border-radius: 10px; padding: 5px 12px; font-size: 0.79rem; color: #dbeafe; }
.k360-sim-chip strong { color: #ffffff; font-weight: 750; margin-left: 4px; }

.st-key-sim_scope_bar button {
    border-radius: 14px !important; min-height: 62px !important; padding: 10px 16px !important;
    text-align: left !important; justify-content: flex-start !important; transition: all 0.16s ease !important;
}
.st-key-sim_scope_bar button[kind="secondary"] {
    background: #ffffff !important; border: 1px solid #dde7f4 !important; color: #354e6e !important;
    box-shadow: 0 2px 8px rgba(15, 38, 74, 0.03) !important;
}
.st-key-sim_scope_bar button[kind="secondary"]:hover { background: #f6faff !important; border-color: #accaf0 !important; }
.st-key-sim_scope_bar button[kind="primary"] {
    background: linear-gradient(135deg, #e8f2fe 0%, #f3f8ff 100%) !important;
    border: 1.5px solid #5695e8 !important; color: #14396b !important;
    box-shadow: 0 4px 14px rgba(59, 130, 246, 0.10) !important;
}
.st-key-sim_scope_bar button p { font-size: 0.84rem !important; line-height: 1.38 !important; margin: 0 !important; color: inherit !important; }

.k360-sim-kpi-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin: 12px 0 16px 0; }
.k360-sim-kpi {
    background: #ffffff; border: 1px solid #e1ebf6; border-radius: 16px; padding: 15px 17px;
    box-shadow: 0 4px 16px rgba(15, 38, 74, 0.038); display: flex; align-items: flex-start; gap: 12px;
}
.k360-sim-kpi-ic { width: 40px; height: 40px; flex: 0 0 40px; border-radius: 11px; display: inline-flex; align-items: center; justify-content: center; }
.k360-sim-kpi-ic svg { width: 20px; height: 20px; }
.k360-sim-kpi-ic.blue { background: #e8f2fe; color: #2563eb; }
.k360-sim-kpi-ic.emerald { background: #e8f7ef; color: #1f8a58; }
.k360-sim-kpi-ic.indigo { background: #edf1fd; color: #4a66c9; }
.k360-sim-kpi-lbl { font-size: 0.72rem; font-weight: 700; color: #687f9d; text-transform: uppercase; letter-spacing: 0.03em; margin-bottom: 3px; }
.k360-sim-kpi-val { font-size: 1.28rem; font-weight: 800; color: #163256; line-height: 1.18; overflow-wrap: anywhere; }
.k360-sim-kpi-val.compact { font-size: 0.96rem; line-height: 1.28; }
.k360-sim-kpi-sub { font-size: 0.74rem; color: #5b7290; margin-top: 4px; font-weight: 500; }

.k360-sim-decision-card {
    background: #ffffff; border: 1px solid #dbe7f7; border-radius: 18px;
    box-shadow: 0 8px 26px rgba(15, 38, 74, 0.06); overflow: hidden; margin-bottom: 16px;
}
.k360-sim-dec-hdr {
    background: linear-gradient(135deg, #092c5e 0%, #124891 58%, #1d62bd 100%);
    padding: 16px 20px; display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; color: #ffffff;
}
.k360-sim-dec-ic {
    width: 40px; height: 40px; border-radius: 11px;
    background: rgba(255, 255, 255, 0.14); border: 1px solid rgba(255, 255, 255, 0.24);
    display: inline-flex; align-items: center; justify-content: center; color: #7dd3fc; flex-shrink: 0;
}
.k360-sim-dec-ic svg { width: 20px; height: 20px; }
.k360-sim-dec-t { font-size: 1.04rem; font-weight: 800; color: #ffffff !important; margin: 0; line-height: 1.22; }
.k360-sim-dec-s { font-size: 0.76rem; color: #cbd5e1 !important; margin: 2px 0 0 0; }
.k360-sim-dec-badge {
    display: inline-flex; align-items: center; gap: 5px;
    background: #fef3c7; color: #92400e; border: 1px solid #fde68a;
    padding: 5px 12px; border-radius: 999px; font-size: 0.75rem; font-weight: 750;
}
.k360-sim-decision-body { padding: 15px 20px 17px 20px; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 11px 16px; }
.k360-sim-insight-item {
    display: flex; align-items: flex-start; gap: 10px;
    background: #f8fbfe; border: 1px solid #e6eff9; border-left: 3px solid #6da2e8;
    border-radius: 11px; padding: 11px 14px; font-size: 0.82rem; color: #274060; line-height: 1.52;
}
.k360-sim-chart-t { font-size: 0.94rem; font-weight: 800; color: #163256; margin: 0; }
.k360-sim-chart-s { font-size: 0.75rem; color: #647b99; margin: 2px 0 0 0; }
.st-key-sim_table_wrap [data-testid="stDataFrame"] {
    --gdg-bg-header: #eaf2fc !important; --gdg-bg-header-has-focus: #dfecfb !important;
    --gdg-text-header: #163256 !important; --gdg-bg-cell: #ffffff !important;
    --gdg-bg-cell-medium: #f9fbff !important; --gdg-border-color: #e8eff8 !important;
    --gdg-accent-color: #3b82f6 !important; border: 1px solid #dfeaf7 !important;
    border-radius: 12px !important; overflow: hidden !important;
}

/* Diff Karşılaştırma Paneli */
.st-key-sim_diff_panel_card {
    background: #ffffff !important; border: 1.5px solid #c9ddf4 !important;
    border-radius: 18px !important; padding: 16px 18px 18px 18px !important;
    box-shadow: 0 10px 30px rgba(24, 58, 104, 0.08) !important;
}
.k360-diff-hdr {
    background: linear-gradient(135deg, #edf4fc 0%, #f5f9ff 60%, #eaf4f2 100%);
    border: 1px solid #d5e4f5; border-radius: 14px; padding: 13px 16px; margin-bottom: 12px;
}
.k360-diff-hdr-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.k360-diff-title { font-size: 0.96rem; font-weight: 800; color: #153154; margin: 0; }
.k360-diff-sub { font-size: 0.74rem; color: #5b7290; margin-top: 2px; }
.k360-diff-vs-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
.k360-diff-case-pill { display: inline-flex; align-items: center; gap: 6px; padding: 5px 11px; border-radius: 9px; font-size: 0.78rem; font-weight: 750; }
.k360-diff-case-pill.curr { background: #e8f2fe; color: #18498f; border: 1px solid #c7ddf8; }
.k360-diff-case-pill.cand { background: #e8f7f0; color: #166544; border: 1px solid #bfe4d1; }
.k360-diff-score-pill {
    display: inline-flex; align-items: center; gap: 4px;
    background: #ffffff; color: #1d4ed8; border: 1px solid #c8dcf6;
    padding: 4px 10px; border-radius: 999px; font-size: 0.75rem; font-weight: 800;
}
.k360-diff-tag-box { background: #f9fbfe; border: 1px solid #e4edf8; border-radius: 12px; padding: 10px 12px; margin-bottom: 12px; }
.k360-diff-tag-lbl { font-size: 0.72rem; font-weight: 700; color: #566e8d; margin-bottom: 6px; text-transform: uppercase; letter-spacing: 0.02em; }
.k360-diff-tags { display: flex; flex-wrap: wrap; gap: 6px; }
.k360-dtag { display: inline-block; padding: 3px 9px; border-radius: 7px; font-size: 0.74rem; font-weight: 600; }
.k360-dtag.same { background: #eaf7f0; color: #1b6944; border: 1px solid #c5e7d4; }
.k360-dtag.diff { background: #fef6e7; color: #8c550b; border: 1px solid #f3dcab; }
.k360-diff-matrix {
    width: 100%; table-layout: fixed; border-collapse: separate; border-spacing: 0;
    border: 1px solid #e1ebf7; border-radius: 12px; overflow: hidden;
    font-size: 0.79rem; margin-bottom: 14px; box-sizing: border-box;
}
.k360-diff-matrix th { background: #eef4fc; color: #183458; font-weight: 750; padding: 8px 10px; text-align: left; border-bottom: 1px solid #dce8f6; }
.k360-diff-matrix td { padding: 8px 10px; border-bottom: 1px solid #edf2f9; color: #253d5e; vertical-align: top; overflow-wrap: anywhere; }
.k360-diff-matrix tr:last-child td { border-bottom: none; }
.k360-diff-matrix td.fld { font-weight: 700; color: #4e6585; width: 22%; background: #fbfdff; }
.k360-diff-matrix td.st-col { width: 13%; text-align: center; white-space: nowrap; }
.k360-m-badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.70rem; font-weight: 750; }
.k360-m-badge.same { background: #eaf7f0; color: #1b6944; }
.k360-m-badge.diff { background: #fef5e5; color: #94590c; }
.k360-diff-legend { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; font-size: 0.74rem; color: #566e8d; margin: 4px 0 8px 0; }
.k360-hl-shared { background: #dff0fe; color: #124275; padding: 1px 4px; border-radius: 4px; font-weight: 600; }
.k360-hl-unique { background: #fef4de; color: #7c4b09; padding: 1px 4px; border-radius: 4px; }
.k360-diff-text-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
.k360-diff-text-col { background: #fbfdff; border: 1px solid #e1ebf7; border-radius: 12px; padding: 11px 13px; max-height: 235px; overflow-y: auto; }
.k360-diff-text-col.cand { background: #fafdfb; border-color: #d8ece2; }
.k360-diff-col-hdr { font-size: 0.73rem; font-weight: 800; color: #365278; text-transform: uppercase; letter-spacing: 0.02em; margin-bottom: 6px; padding-bottom: 5px; border-bottom: 1px solid #e8f0fa; }
.k360-diff-text-col.cand .k360-diff-col-hdr { color: #1c6645; border-bottom-color: #dff0e7; }
.k360-diff-prose { font-size: 0.80rem; line-height: 1.62; color: #243b59; overflow-wrap: anywhere; }

/* İş Akışı ve Takip */
.k360-wf-id-bar {
    display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
    background: linear-gradient(90deg, #eaf3ff 0%, #f3f8ff 100%);
    border: 1px solid #cfe1f8; border-radius: 12px; padding: 11px 16px; margin: 6px 0 12px 0;
}
.k360-wf-id-left { display: inline-flex; align-items: center; gap: 10px; font-size: 0.90rem; font-weight: 750; color: #164994; }
.k360-wf-id-badge {
    display: inline-flex; align-items: center; justify-content: center;
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
    color: #ffffff; font-size: 0.70rem; font-weight: 800; padding: 3px 7px; border-radius: 6px; letter-spacing: 0.04em;
}
.k360-wf-state-pill { display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px; border-radius: 999px; font-size: 0.76rem; font-weight: 750; }
.k360-wf-state-pill.active { background: #ecfdf5; border: 1px solid #a7f3d0; color: #065f46; }
.k360-wf-state-pill.idle { background: #fef3c7; border: 1px solid #fde68a; color: #92400e; }
.k360-wf-summary-line { font-size: 0.88rem; color: #1e3a5f; margin: 4px 0 14px 0; line-height: 1.5; }
.k360-wf-kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 12px; }
.k360-wf-kpi { background: #f8fbff; border: 1px solid #dfeaf8; border-radius: 13px; padding: 13px 15px; }
.k360-wf-kpi-lbl { font-size: 0.74rem; font-weight: 700; color: #647b99; text-transform: uppercase; letter-spacing: 0.02em; margin-bottom: 4px; }
.k360-wf-kpi-val { font-size: 1.24rem; font-weight: 800; color: #0b2447; line-height: 1.2; overflow-wrap: anywhere; }
.k360-wf-kpi-sub { font-size: 0.74rem; color: #5b7290; margin-top: 3px; font-weight: 500; }
.k360-wf-timestamps { font-size: 0.78rem; color: #64748b; padding-top: 6px; border-top: 1px solid #ebf1fa; }
.k360-wf-open-box {
    background: linear-gradient(135deg, #f8fbff 0%, #eff6ff 100%);
    border: 1.5px dashed #93c5fd; border-radius: 14px; padding: 18px 20px; margin-bottom: 12px;
}
.k360-wf-open-title { font-size: 0.98rem; font-weight: 800; color: #0b2447; margin: 0 0 4px 0; }
.k360-wf-open-sub { font-size: 0.84rem; color: #475569; margin: 0; line-height: 1.5; }
.st-key-sd_card_wf_form label[data-baseweb="checkbox"]:has(input:checked) > div:first-child {
    background-color: #2563eb !important; border-color: #2563eb !important;
}

@media (max-width: 1120px) {
    .k360-v2-grid-top, .k360-v2-grid-bot { grid-template-columns: 1fr; }
    .k360-sim-kpi-grid { grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); }
    .k360-sim-decision-body, .k360-diff-text-grid { grid-template-columns: 1fr; }
    .k360-wf-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 980px) {
    .k360-ecard-mid { grid-template-columns: 1fr; }
    .k360-ecard-left { border-right: none; padding-right: 0; border-bottom: 1px solid #e2e8f0; padding-bottom: 12px; }
    .k360-nlp-triples { grid-template-columns: 1fr; }
    .k360-ntile { border-right: none; padding-bottom: 6px; border-bottom: 1px solid #e2e8f0; }
    .k360-frow { grid-template-columns: 28px minmax(100px, 130px) minmax(0, 1fr); }
    .k360-nlp-hl-list { max-width: 100%; }
}
.k360-verify-result-box {
    background-color: #eff6ff;
    border: 1px solid #cfe1f8;
    border-left: 4px solid #2563eb;
    padding: 15px 18px;
    border-radius: 12px;
    font-size: 14.5px;
    color: #163256;
    line-height: 1.6;
}
</style>
"""


def _detail_value(value):
    """Escape record values before inserting them in presentation HTML."""
    return escape(str(value if value is not None and str(value).strip() else "Belirtilmemiş"))


def _detail_text(title, text, solution=False):
    variant = " solution" if solution else ""
    st.markdown(
        f'<section class="k360-card k360-narrative{variant}"><h3>{escape(title)}</h3>'
        f'<div class="k360-text">{_detail_value(text)}</div></section>',
        unsafe_allow_html=True,
    )


def render_complaint_reporting_panel(
    d: dict,
    user: dict,
    exact_match_df: pd.DataFrame = None,
    same_model_df: pd.DataFrame = None,
    key_prefix: str = "detail",
):
    """Mevcut build_fr66_pdf motorunu değiştirmeden Raporlama başlığı altında sade ve hızlı PDF rapor arayüzü sunar."""
    cid = int(d.get("id"))
    wf = get_workflow(cid)
    s_score, p_rank, auto_prio, p_reason = sync_complaint_priority(d, preserve_priority=bool(wf))
    nlp_meta = describe_nlp_score(s_score)
    nlp_bg, nlp_fg, nlp_bd = get_nlp_badge_colors(nlp_meta)

    raw_desc = str(d.get("description") or "FDA vaka metni belirtilmemiş.")
    raw_plan_db = str(d.get("action_plan") or "").strip()
    is_report_empty = (not raw_plan_db) or (raw_plan_db == "Üretici inceleme/servis raporu henüz girilmemiş.")
    raw_plan = "Üretici inceleme/servis raporu henüz girilmemiş." if is_report_empty else raw_plan_db

    tr_desc_val = str(d.get("tr_description") or "").strip()
    tr_plan_val = str(d.get("tr_action_plan") or "").strip()
    disp_desc = tr_desc_val if tr_desc_val else raw_desc
    disp_plan = tr_plan_val if tr_plan_val else raw_plan

    raw_prod = str(d.get("product") or "")
    mfr_match = re.search(r"\[(.*?)\]", raw_prod)
    if mfr_match:
        clean_product = re.sub(r"\s*\[.*?\]", "", raw_prod).strip()
    elif "Üretici:" in str(d.get("findings") or ""):
        clean_product = raw_prod
    else:
        clean_product = raw_prod or "Midas Rex EM800"

    findings_text = str(d.get("findings") or "")
    if "Olay Türü:" in findings_text:
        event_type = findings_text.split("Olay Türü:")[1].split("|")[0].strip()
    elif auto_prio == "Kritik" or bool(d.get("urgent_return")):
        event_type = "Serious Injury"
    else:
        event_type = "Malfunction"

    saved_models = get_saved_models()
    curr_model = extract_model_code(d.get("product"), d.get("findings"), saved_models)
    current_failure = classify_failure(d)
    curr_cause = current_failure.subtype
    curr_validity = classify_validity(d)

    if exact_match_df is None or same_model_df is None:
        _, same_model_df, _, exact_match_df = _load_similarity_pools(cid, curr_model, curr_cause, saved_models)

    ref_pool = exact_match_df if not exact_match_df.empty else same_model_df
    has_sim_default = "Evet" if not ref_pool.empty else "Hayır"
    if not ref_pool.empty:
        sim_ms_default = f"{', '.join(ref_pool['complaint_no'].head(3).astype(str).tolist())} (Toplam {len(ref_pool)} benzer kayıt)"
        conf_pct = (len(ref_pool[ref_pool["Şikâyet Doğruluğu"] == "Şikâyet Doğru"]) / len(ref_pool) * 100)
        ref_records = ref_pool.to_dict("records")
        ref_actions = pd.Series([map_engineering_action(r) for r in ref_records])
        valid_act = ref_actions[~ref_actions.isin(["Cihaz İade Edilmedi", "Aksiyon Belirtilmemiş"])]
        rec_action = valid_act.mode()[0] if not valid_act.empty else "Teknik Servis İncelemesi"
        ref_parts = pd.Series([extract_damaged_part(r) for r in ref_records])
        valid_prt = ref_parts[ref_parts != "Belirtilmemiş / Genel"]
        rec_part = valid_prt.mode()[0] if not valid_prt.empty else "Motor / Mekanik Grup"
    else:
        sim_ms_default, conf_pct, rec_action, rec_part = "-", 0.0, map_engineering_action(d), extract_damaged_part(d)

    ev_tr_default = "Ölüm" if "death" in event_type.lower() else ("Yaralanma" if "injury" in event_type.lower() else "Arıza")
    mdr_req_default = "Evet" if (d.get("order_no") or ev_tr_default in ["Ölüm", "Yaralanma"]) else "Hayır"
    dof_req_default = "Evet" if (len(exact_match_df) >= 10 and conf_pct >= 50) else "Hayır"
    today_str, rec_date_str = date.today().strftime("%d.%m.%Y"), str(d.get("created_at") or "")[:10]
    prod_default = clean_product if curr_model in clean_product.upper() else f"{clean_product} ({curr_model})"
    user_full_name = str((user or {}).get("full_name") or "Kalite Sorumlusu")
    c_no_str = str(d.get("complaint_no") or f"SK-{cid}")

    with st.container(key=f"sd_card_t6_{key_prefix}_{cid}"):
        hdr_col_l, hdr_col_r = st.columns([3.65, 1.15], gap="medium")
        with hdr_col_l:
            st.markdown(
                '<div class="k360-sec-hdr-row" style="margin-bottom:2px;">'
                '<span class="k360-sim-chart-t" style="font-size:1.08rem;">Raporlama — Müşteri Geri Bildirim ve Soruşturma Raporu</span>'
                '<span class="k360-hover-info"><span class="k360-hover-icon">i</span>'
                '<span class="k360-hover-tip"><strong class="tip-h">Rapor Oluşturma &amp; PDF Alma</strong>'
                'Rapor alanları seçili şikâyetin ve benzer vakaların analiz sonuçlarıyla otomatik doldurulmuştur. '
                'Sağdaki butonla doğrudan <b>PDF Raporunu</b> indirebilir veya aşağıdaki form alanlarını düzenleyip güncelleyebilirsiniz.'
                '</span></span></div>'
                '<div class="k360-sim-chart-s">Kayıt verileri ve teknik soruşturma bulgularından otomatik hazırlanan kurumsal PDF raporu</div>'
                '<div class="k360-rp-meta-strip">'
                f'<span class="k360-rp-chip">Kayıt No: <strong>{_detail_value(c_no_str)}</strong></span>'
                f'<span class="k360-rp-chip">Model: <strong>{_detail_value(curr_model)}</strong></span>'
                f'<span class="k360-rp-chip">Doğrulama: <strong>{_detail_value(curr_validity)}</strong></span>'
                f'<span class="k360-rp-chip">Öncelik: <strong>{_detail_value(auto_prio)} ({p_rank:.1f}/100)</strong></span>'
                f'<span class="k360-rp-chip" style="background:{nlp_bg};border-color:{nlp_bd};color:{nlp_fg};">'
                f'NLP: <strong style="color:{nlp_fg};">{nlp_meta["formatted"]} ({escape(nlp_meta["label"])})</strong></span>'
                '</div>',
                unsafe_allow_html=True,
            )
        with hdr_col_r:
            top_pdf_slot = st.empty()

    with st.form(f"fr66_form_{key_prefix}_{cid}"):
        st.markdown('<div class="k360-rp-sec-title" style="margin-top:0;">1. Müşteri ve İletişim Bilgileri</div>', unsafe_allow_html=True)
        c1_1, c1_2, c1_3 = st.columns(3)
        f_cust_name = c1_1.text_input("Müşteri Adı", value=str(d.get("customer") or "FDA MAUDE Bildirimi"))
        f_cust_code = c1_2.text_input("Müşteri Kodu", value=f"MK-{cid:04d}")
        f_contact = c1_3.text_input("Geri Bildirimi İleten", value=str(d.get("contact") or "Klinik / Hastane Yetkilisi"))
        c1_4, c1_5, c1_6 = st.columns(3)
        f_phone = c1_4.text_input("Telefon No", value=str(d.get("phone") or "-"))
        f_email = c1_5.text_input("E-mail", value=str(d.get("email") or "-"))
        f_address = c1_6.text_input("Adres", value="Sağlık Kurumu / Klinik Saha Bildirimi")

        st.markdown('<div class="k360-rp-sec-title">2. Ürün ve Geri Bildirim Tanımı</div>', unsafe_allow_html=True)
        c2_1, c2_2, c2_3 = st.columns(3)
        f_prod_class = c2_1.text_input("Ürün Kodu / Sınıfı", value=prod_default)
        f_lot_serial = c2_2.text_input("Lot / Seri No (MDR No)", value=str(d.get("order_no") or "-"))
        f_mfg_date = c2_3.text_input("Üretim Tarihi", value="Belirtilmemiş")
        f_prob_def = st.text_area("Problem Açıklaması", value=disp_desc, height=90)
        c3_1, c3_2, c3_3, c3_4 = st.columns(4)
        f_ms_no = c3_1.text_input("Geri Bildirim No", value=c_no_str)
        f_fb_channel = c3_2.selectbox("Geri Bildirim Şekli", ["Yazılı", "Sözlü", "Diğer"])
        f_rec_date = c3_3.text_input("Alınma Tarihi", value=rec_date_str)
        f_rec_by = c3_4.text_input("Alan Personel", value=user_full_name)

        st.markdown('<div class="k360-rp-sec-title">3. Olay Türü ve MDR Değerlendirmesi</div>', unsafe_allow_html=True)
        c4_1, c4_2, c4_3, c4_4 = st.columns(4)
        ev_opts = ["Ölüm", "Yaralanma", "Arıza", "Diğer"]
        f_ev_type = c4_1.selectbox("Olay Türü", ev_opts, index=ev_opts.index(ev_tr_default))
        f_mdr_req = c4_2.selectbox("MDR Uygun mu?", ["Evet", "Hayır"], index=0 if mdr_req_default == "Evet" else 1)
        f_mdr_country = c4_3.text_input("Ülke", value="ABD (FDA) / AB (MDR)")
        f_mdr_num = c4_4.text_input("MDR No", value=str(d.get("order_no") or "-"))
        c5_1, c5_2 = st.columns([3, 1])
        f_mdr_exp = c5_1.text_area("MDR Açıklaması", value=f"Olay türü '{ev_tr_default}' ve NLP skoru {format_nlp_score(s_score)} olarak değerlendirilmiştir.", height=65)
        f_mdr_person = c5_2.text_input("Değerlendiren", value=f"{user_full_name} - {today_str}")

        st.markdown('<div class="k360-rp-sec-title">4. Şikâyetin Soruşturulması ve DÖF Kararı</div>', unsafe_allow_html=True)
        c6_1, c6_2 = st.columns([1, 2])
        f_has_sim = c6_1.selectbox("Benzer şikâyet?", ["Evet", "Hayır"], index=0 if has_sim_default == "Evet" else 1)
        f_sim_ms_no = c6_2.text_input("Benzer MŞ No", value=sim_ms_default)
        f_init_eval = st.text_area("İlk Değerlendirme", value=disp_plan, height=80)
        f_prob_title = st.text_input("Problem Başlığı", value=f"{curr_model} Cihazda {curr_cause} ({rec_part})")
        f_prob_inv = st.text_area("Soruşturma Detayı", value=f"Vaka '{curr_validity}' olarak sınıflandırılmıştır. Dinamik Öncelik: {auto_prio} ({p_rank}/100, NLP: {format_nlp_score(s_score)} - {p_reason}).", height=75)
        c6_3, c6_4 = st.columns(2)
        f_investigator = c6_3.text_input("Sorumlu", value=user_full_name)
        f_inv_date = c6_4.text_input("Soruşturma Tarihi", value=today_str)
        f_act_activity = st.text_area("Faaliyet / Aksiyon", value=f"Önerilen Aksiyon: {rec_action} ({rec_part}).", height=65)
        c7_1, c7_2, c7_3, c7_4 = st.columns(4)
        f_prev_dof = c7_1.selectbox("Önceki DÖF?", ["Evet", "Hayır"], index=0 if dof_req_default == "Evet" else 1)
        f_prev_dof_no = c7_2.text_input("Önceki DÖF No", value=f"DÖF-2026-{curr_model}" if dof_req_default == "Evet" else "-")
        f_dof_req = c7_3.selectbox("Yeni DÖF?", ["Evet", "Hayır"], index=0 if dof_req_default == "Evet" else 1)
        f_new_dof_no = c7_4.text_input("Yeni DÖF No", value=f"DÖF-2026-{cid:04d}" if dof_req_default == "Evet" else "-")
        f_dof_reason = st.text_input("Hayır ise açıklaması", value="-" if dof_req_default == "Evet" else "Tekil servis kapsamında çözümlenmiştir.")

        st.markdown('<div class="k360-rp-sec-title">5. Kapatma ve Onay Bilgileri</div>', unsafe_allow_html=True)
        c7_5, c7_6 = st.columns(2)
        f_approver = c7_5.text_input("Onaylayan", value="Kalite Güvence Yöneticisi")
        f_app_date = c7_6.text_input("Onay Tarihi", value=today_str)
        f_closure_comm = st.text_area("Kapatma Yorumları", value=f"{c_no_str} kaydı '{curr_validity}' durumu ve '{rec_action}' aksiyonu ile kapatılmıştır.", height=65)
        c8_1, c8_2, c8_3, c8_4 = st.columns(4)
        f_closed_by = c8_1.text_input("Kapatan", value=user_full_name)
        f_closure_date = c8_2.text_input("Kapatma Tarihi", value=today_str)
        f_qm_manager = c8_3.text_input("KYS Müdürü", value="KYS Müdürü")
        f_qm_date = c8_4.text_input("KYS Tarihi", value=today_str)
        save_form_btn = st.form_submit_button("Rapor Bilgilerini Güncelle ve PDF Hazırla", type="primary", use_container_width=True)

    form_payload = {
        "report_date": today_str, "customer_name": f_cust_name, "customer_code": f_cust_code,
        "contact_person": f_contact, "phone": f_phone, "email": f_email, "address": f_address,
        "product_code_class": f_prod_class, "lot_serial_no": f_lot_serial, "mfg_date": f_mfg_date,
        "problem_definition": f_prob_def, "ms_no": f_ms_no, "feedback_channel": f_fb_channel,
        "received_date": f_rec_date, "received_by": f_rec_by, "event_type_tr": f_ev_type,
        "mdr_required": f_mdr_req, "mdr_country": f_mdr_country, "mdr_number": f_mdr_num,
        "mdr_explanation": f_mdr_exp, "mdr_person_date": f_mdr_person, "has_similar": f_has_sim,
        "similar_ms_no": f_sim_ms_no, "initial_eval": f_init_eval, "problem_title": f_prob_title,
        "problem_investigation": f_prob_inv, "investigator": f_investigator,
        "investigation_date": f_inv_date, "action_activity": f_act_activity,
        "prev_dof_opened": f_prev_dof, "prev_dof_no": f_prev_dof_no, "dof_required": f_dof_req,
        "new_dof_no": f_new_dof_no, "dof_no_reason": f_dof_reason, "approver": f_approver,
        "approval_date": f_app_date, "closure_comments": f_closure_comm, "closed_by": f_closed_by,
        "closure_date": f_closure_date, "qm_manager": f_qm_manager, "qm_date": f_qm_date,
    }
    if save_form_btn:
        st.success("Rapor bilgileri güncellendi. Güncel PDF raporunu tüm cihazlardan indirebilirsiniz.")
    try:
        pdf_bytes = build_fr66_pdf(form_payload)
        st.session_state[f"fr66_pdf_mem_{key_prefix}_{cid}"] = pdf_bytes
        pdf_filename = sanitize_pdf_filename(c_no_str, prefix="Rapor")
        dl_label = f"📄 PDF Raporu İndir ({pdf_filename})"
        top_pdf_slot.download_button(
            dl_label,
            data=pdf_bytes,
            file_name=pdf_filename,
            mime="application/pdf",
            type="primary",
            use_container_width=True,
            key=f"btn_dl_pdf_top_{key_prefix}_{cid}",
        )
        with st.container(key=f"sd_rp_bot_dl_{key_prefix}_{cid}"):
            st.download_button(
                dl_label,
                data=pdf_bytes,
                file_name=pdf_filename,
                mime="application/pdf",
                type="primary",
                use_container_width=True,
                key=f"btn_dl_pdf_bot_{key_prefix}_{cid}",
            )
    except Exception:
        get_pdf_logger().exception("FR-66 PDF raporu oluşturulurken hata oluştu (complaint_id=%s, complaint_no=%s)", cid, c_no_str)
        st.error(
            "PDF raporu şu anda oluşturulamadı. Lütfen rapor alanlarını kontrol edip tekrar deneyin. "
            "Sorun devam ederse sistem yöneticisiyle iletişime geçin."
        )


def render(user):
    st.markdown(DETAIL_CSS, unsafe_allow_html=True)
    st.markdown('<span class="k360-detail-marker"></span>', unsafe_allow_html=True)

    cid = st.session_state.get("detail_id")
    d = get_complaint(cid) if cid else None

    user_role = (user or {}).get("role", "")
    can_manage_quality = user_role in ("Yönetici", "Kalite")

    # Üst Geri Dönüş, Önceki Karşılaştırılan Kayda Dönüş, Şikâyet Rozeti ve Kayıt Silme Barı
    ret_id = st.session_state.get("compare_return_id")
    ret_no = st.session_state.get("compare_return_no")
    has_ret = bool(ret_id and cid and int(ret_id) != int(cid))
    if has_ret:
        col_back, col_ret_prev, col_meta_mid, col_del_single = st.columns([1.22, 1.38, 2.25, 1.0])
    else:
        col_back, col_meta_mid, col_del_single = st.columns([1.28, 3.55, 1.05])
    with col_back:
        with st.container(key="sd_back_btn_wrap"):
            if st.button("Şikâyet Listesine Dön", key="btn_back_to_complaint_list", type="secondary", use_container_width=True):
                st.session_state["page_nav"] = "Şikâyet Listesi"
                st.rerun()
    if has_ret:
        with col_ret_prev:
            with st.container(key="sd_prev_btn_wrap"):
                if st.button(f"Önceki Kayda Dön ({ret_no})", key="btn_return_prev_compared", type="secondary", use_container_width=True):
                    target_back = int(ret_id)
                    st.session_state["compare_return_id"] = None
                    st.session_state["compare_return_no"] = None
                    st.session_state.detail_id = target_back
                    st.rerun()
    if d:
        is_closed = str(d.get("status") or "") == "Kapalı"
        dot_cls = "k360-sk-dot" if is_closed else "k360-sk-dot open"
        status_pill_cls = "closed" if is_closed else "open"
        user_badge_svg = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#2563eb" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>'
        with col_meta_mid:
            st.markdown(
                f'<div class="k360-top-meta-wrap">'
                f'<span class="k360-meta-pill {status_pill_cls}"><span class="{dot_cls}"></span>Durum: <strong>{_detail_value(d.get("status"))}</strong></span>'
                f'<span class="k360-meta-pill owner">{user_badge_svg}Sorumlu: <strong>{_detail_value(d.get("owner"))}</strong></span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        if can_manage_quality:
            with col_del_single:
                with st.container(key="sd_del_btn_wrap"):
                    with st.popover("Bu Kaydı Sil", use_container_width=True):
                        st.markdown(f"**{escape(str(d.get('complaint_no') or cid))}** numaralı şikâyet kaydı kalıcı olarak silinecek.")
                        if st.button("Onayla ve Sil", type="primary", use_container_width=True, key=f"btn_del_detail_{cid}"):
                            delete_complaints([int(cid)], user=(user or {}).get("username", ""))
                            st.session_state.detail_id = None
                            st.session_state["complaint_deleted_msg"] = f"{d.get('complaint_no') or cid} numaralı şikâyet kaydı silindi."
                            st.session_state["page_nav"] = "Şikâyet Listesi"
                            st.rerun()

    if not d:
        st.title("Şikâyet Detayı", anchor=False)
        st.info("Şikâyet Listesi ekranından bir kayıt seçip detayını açabilirsiniz.")
        return

    # Yeni bir şikâyet kaydı açıldığında varsayılan olarak Genel Bilgiler sekmesini göster
    if st.session_state.get("_sd_last_cid") != int(cid):
        st.session_state["_sd_last_cid"] = int(cid)
        st.session_state["sd_active_tab"] = "genel"

    mark_email_complaint_viewed(cid)
    if int(cid) in email_complaint_states():
        st.success("Gmail üzerinden gelen şikâyet · Detay ekranı açıldı")

    wf = get_workflow(int(cid))
    s_score, p_rank, auto_prio, p_reason = sync_complaint_priority(d, preserve_priority=bool(wf))

    raw_desc = str(d.get("description") or "FDA vaka metni belirtilmemiş.")
    raw_plan_db = str(d.get("action_plan") or "").strip()
    is_report_empty = (not raw_plan_db) or (raw_plan_db == "Üretici inceleme/servis raporu henüz girilmemiş.")
    raw_plan = "Üretici inceleme/servis raporu henüz girilmemiş." if is_report_empty else raw_plan_db

    tr_desc_val, tr_plan_val = str(d.get("tr_description") or "").strip(), str(d.get("tr_action_plan") or "").strip()
    disp_desc, disp_plan = (tr_desc_val if tr_desc_val else raw_desc), (tr_plan_val if tr_plan_val else raw_plan)

    raw_prod = str(d.get("product") or "")
    mfr_match = re.search(r'\[(.*?)\]', raw_prod)
    if mfr_match:
        manufacturer, clean_product = mfr_match.group(1).strip(), re.sub(r'\s*\[.*?\]', '', raw_prod).strip()
    elif "Üretici:" in str(d.get("findings") or ""):
        manufacturer, clean_product = d["findings"].split("Üretici:")[1].split("|")[0].strip(), raw_prod
    else:
        manufacturer, clean_product = "MDT Powered Surgical Solutions (Medtronic)", raw_prod or "Midas Rex EM800"

    findings_text = str(d.get("findings") or "")
    if "Olay Türü:" in findings_text: event_type = findings_text.split("Olay Türü:")[1].split("|")[0].strip()
    elif auto_prio == "Kritik" or bool(d.get("urgent_return")): event_type = "Serious Injury"
    else: event_type = "Malfunction"

    saved_models = get_saved_models()
    curr_model = extract_model_code(d.get("product"), d.get("findings"), saved_models)
    current_failure = classify_failure(d)
    curr_cause = current_failure.subtype
    curr_group = current_failure.group
    curr_validity = classify_validity(d)

    # Hızlı (Lazy) 7 Sekme Seçici — Yalnızca Aktif Sekme Çalıştırılır
    tab_defs = [
        ("genel", "Genel Bilgiler", ":material/home:"),
        ("dogruluk", "Doğruluk Analizi", ":material/bar_chart:"),
        ("iletisim", "İletişim Takibi", ":material/assignment_ind:"),
        ("wf", "İş Akışı ve Takip", ":material/account_tree:"),
        ("audit", "İşlem Geçmişi", ":material/settings:"),
        ("benzerlik", "Tarihçe ve Benzerlik", ":material/sell:"),
        ("rapor", "Raporlama", ":material/description:"),
    ]
    active_sd_tab = st.session_state.get("sd_active_tab", "genel")
    if active_sd_tab not in {k for k, _, _ in tab_defs}:
        active_sd_tab = "genel"

    with st.container(key="k360_sd_tab_bar"):
        t_cols = st.columns([1.05, 1.25, 1.15, 1.25, 1.10, 1.40, 0.92, 1.35], gap="small")
        for col_ui, (t_key, t_lbl, t_ico) in zip(t_cols[:7], tab_defs):
            if col_ui.button(
                f"{t_ico} {t_lbl}",
                key=f"btn_sd_tab_{t_key}",
                type="primary" if active_sd_tab == t_key else "secondary",
            ):
                st.session_state["sd_active_tab"] = t_key
                st.rerun()
        t_cols[7].markdown(
            f'<div class="k360-sd-tab-badge-cell"><span class="k360-sk-pill"><span class="{dot_cls}"></span>{_detail_value(d.get("complaint_no"))}</span></div>',
            unsafe_allow_html=True,
        )

    # =========================================================================
    # SEKME 1: GENEL BİLGİLER
    # =========================================================================
    if active_sd_tab == "genel":
        raw_desc_only = str(d.get("description") or "")
        raw_plan_only = str(d.get("action_plan") or "")
        has_translation = bool(tr_desc_val or tr_plan_val)
        if has_affirmative_match(raw_desc_only, _CLINICAL_RULES[1][0]):
            health_effect = "Dural Yırtık / Sinir Kökü Etkisi (1417)" if has_translation else "Dural Tear / Nerve Root Impact (1417)"
        elif has_affirmative_match(raw_desc_only, _CLINICAL_RULES[2][0]):
            health_effect = "Klinik Hasta/Doku Etkisi Bildirildi (1930)" if has_translation else "Reported Clinical Patient Impact (1930)"
        elif _NO_PATIENT_HARM_RE.search(f"{raw_desc_only} {raw_plan_only}"):
            health_effect = "Klinik Belirti Yok / Hasta Zararı Yok (4582)" if has_translation else "No Clinical Signs / No Patient Harm (4582)"
        elif has_affirmative_match(f"{raw_desc_only} {raw_plan_only}", _TECHNICAL_RULES[1][0]):
            health_effect = "Termal Maruziyet Riski / Yetersiz Bilgi (4580)" if has_translation else "Thermal Exposure Risk / Insufficient Info (4580)"
        else:
            health_effect = "Yetersiz Klinik Bilgi (4580)" if has_translation else "Insufficient Information (4580)"

        event_label = (
            "Ciddi Yaralanma (Serious Injury)" if "injury" in event_type.lower()
            else ("Ölüm (Death)" if "death" in event_type.lower() else "Cihaz Arızası (Malfunction)")
        )

        score_percent = min(100.0, max(0.0, float(p_rank)))
        ring_circumference = 226.2
        ring_dash = round(ring_circumference * (score_percent / 100.0), 2)

        prio_cls = {
            "Kritik": "kritik",
            "Yüksek": "yuksek",
            "Orta": "orta",
            "Düşük": "dusuk",
        }.get(auto_prio, "orta")

        svg_cube = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.3 7 12 12 20.7 7"/><line x1="12" y1="22" x2="12" y2="12"/></svg>'
        svg_doc = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/></svg>'
        svg_barcode = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M3 5v14M7 5v14M11 5v14M15 5v14M18 5v14M21 5v14"/></svg>'
        svg_trend = '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20V14M9 20V10M14 20V12M19 20V6"/><path d="M4 11l5-4 4 2 6-5"/></svg>'
        svg_warn = '<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor"><path d="M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z"/></svg>'
        svg_alert_c = '<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2zm1 15h-2v-2h2zm0-4h-2V7h2z"/></svg>'
        svg_heart = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8l1 1.1L12 21.2l7.8-7.7 1-1.1a5.5 5.5 0 0 0 0-7.8z"/><polyline points="7 12 10 12 11.5 9.5 13.5 14.5 15 12 17 12"/></svg>'
        svg_layers = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 12 12 17 22 12"/><polyline points="2 17 12 22 22 17"/></svg>'
        svg_gear = '<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M19.14 12.94c.04-.3.06-.61.06-.94s-.02-.64-.07-.94l2.03-1.58a.5.5 0 0 0 .12-.61l-1.92-3.32a.5.5 0 0 0-.59-.22l-2.39.96a7.03 7.03 0 0 0-1.62-.94l-.36-2.54a.48.48 0 0 0-.48-.41h-3.84a.48.48 0 0 0-.48.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96a.5.5 0 0 0-.59.22L2.74 8.87a.5.5 0 0 0 .12.61l2.03 1.58c-.05.3-.07.62-.07.94s.02.64.07.94l-2.03 1.58a.5.5 0 0 0-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.48-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32a.5.5 0 0 0-.12-.61l-2.03-1.58zM12 15.6A3.6 3.6 0 1 1 12 8.4a3.6 3.6 0 0 1 0 7.2z"/></svg>'
        svg_wrench = '<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M22.7 19l-9.1-9.1c.9-2.3.4-5-1.5-6.9-2-2-5-2.4-7.4-1.3L9 6 6 9 1.6 4.7C.4 7.1.9 10.1 2.9 12.1c1.9 1.9 4.6 2.4 6.9 1.5l9.1 9.1c.4.4 1 .4 1.4 0l2.3-2.3c.5-.4.5-1.1.1-1.4z"/></svg>'
        svg_shield = '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2L4 5v6.09c0 5.05 3.41 9.76 8 10.91 4.59-1.15 8-5.86 8-10.91V5l-8-3zm-1.1 13.5L7.4 12l1.4-1.4 2.1 2.1 4.8-4.8 1.4 1.4-6.2 6.2z"/></svg>'
        svg_target = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/></svg>'
        svg_chip = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 15h3M1 9h3M1 15h3"/></svg>'
        svg_tag = '<svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M21.41 11.58l-9-9A2 2 0 0 0 11 2H4a2 2 0 0 0-2 2v7a2 2 0 0 0 .59 1.42l9 9a2 2 0 0 0 2.82 0l7-7a2 2 0 0 0 0-2.84zM6.5 8A1.5 1.5 0 1 1 8 6.5 1.5 1.5 0 0 1 6.5 8z"/></svg>'
        svg_face = '<svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2zm-3.5 7a1.5 1.5 0 1 1-1.5 1.5A1.5 1.5 0 0 1 8.5 9zm7 0a1.5 1.5 0 1 1-1.5 1.5A1.5 1.5 0 0 1 15.5 9zm-3.5 8.5a5.5 5.5 0 0 1-4.8-2.8l1.5-.9a3.8 3.8 0 0 0 6.6 0l1.5.9a5.5 5.5 0 0 1-4.8 2.8z"/></svg>'
        svg_bulb = '<svg width="16" height="16" viewBox="0 0 24 24" fill="#f59e0b"><path d="M9 21h6v-1H9v1zm3-19a7 7 0 0 0-4 12.74V17a1 1 0 0 0 1 1h6a1 1 0 0 0 1-1v-2.26A7 7 0 0 0 12 2z"/></svg>'
        svg_mesh = '<svg class="k360-nlp-mesh" width="125" height="110" viewBox="0 0 140 120" fill="none"><g stroke="#4f46e5" stroke-width="1"><line x1="25" y1="85" x2="60" y2="45"/><line x1="60" y1="45" x2="105" y2="30"/><line x1="60" y1="45" x2="95" y2="75"/><line x1="25" y1="85" x2="70" y2="98"/><line x1="70" y1="98" x2="95" y2="75"/><line x1="95" y1="75" x2="128" y2="55"/><line x1="105" y1="30" x2="128" y2="55"/><line x1="70" y1="98" x2="122" y2="95"/><line x1="95" y1="75" x2="122" y2="95"/></g><g fill="#3b82f6"><circle cx="25" cy="85" r="3.5"/><circle cx="60" cy="45" r="4.5"/><circle cx="105" cy="30" r="4"/><circle cx="95" cy="75" r="4.5"/><circle cx="70" cy="98" r="3.5"/><circle cx="128" cy="55" r="3.5"/><circle cx="122" cy="95" r="4"/></g></svg>'

        nlp_meta = describe_nlp_score(s_score)
        nlp_bg, nlp_fg, nlp_bd = get_nlp_badge_colors(nlp_meta)
        ring_track_hex = "#344354" if is_dark_mode() else "#e2e8f0"
        ring_val_hex = "#F1F5F9" if is_dark_mode() else "#0f172a"
        ring_sub_hex = "#A8B5C5" if is_dark_mode() else "#64748b"
        raw_reason_str = str(p_reason or "Standart teknik bildirim").strip()
        reason_disp = (raw_reason_str[:1].upper() + raw_reason_str[1:]) if raw_reason_str else "Standart teknik bildirim"
        p_delta = nlp_meta["priority_delta"]
        if nlp_meta["score"] < -0.02:
            nlp_contrib_html = (
                f'<strong>Öncelik Katkısı:</strong> Şikâyet metninden elde edilen risk/şiddet ifadeleri, '
                f'50 puanlık baz öncelik referansını <strong>+{abs(p_delta):.1f} puan</strong> artırmıştır '
                f'({p_rank:.1f}/100 · {_detail_value(auto_prio)}).'
            )
        elif nlp_meta["score"] > 0.02:
            nlp_contrib_html = (
                f'<strong>Öncelik Katkısı:</strong> Şikâyet metnindeki koruyucu bağlam, '
                f'50 puanlık baz öncelik referansını <strong>-{abs(p_delta):.1f} puan</strong> yumuşatmıştır '
                f'({p_rank:.1f}/100 · {_detail_value(auto_prio)}).'
            )
        else:
            nlp_contrib_html = (
                f'<strong>Öncelik Katkısı:</strong> Şikâyet metnindeki ifadeler nötr dengededir; '
                f'50 puanlık baz referansta ek sapma (<strong>0.0 puan</strong>) oluşturmamıştır '
                f'({p_rank:.1f}/100 · {_detail_value(auto_prio)}).'
            )

        nlp_tip_html = (
            '<span class="k360-hover-info k360-nlp-tip-right"><span class="k360-hover-icon">i</span>'
            '<span class="k360-hover-tip">'
            '<strong class="tip-h">NLP Skoru ve Öncelik Değerlendirmesine Katkısı</strong>'
            '<b>Kaynak:</b> Şikâyet metni ve teknik bulgu ifadelerinin doğal dil işleme (NLP) motoruyla analizinden elde edilir.<br>'
            '<b>Ölçek (-1 / 0 / +1):</b> <span style="color:#f87171;font-weight:700;">-1 Negatif</span> · '
            '<span style="color:#cbd5e1;font-weight:700;">0 Nötr</span> · '
            '<span style="color:#4ade80;font-weight:700;">+1 Pozitif</span><br>'
            f'<b>Bu Kaydın Değeri:</b> <b>{nlp_meta["formatted"]}</b> ({escape(nlp_meta["label"])}) — {_detail_value(reason_disp)}<br>'
            '<b>Önceliğe Etkisi:</b> Negatif risk ifadeleri öncelik puanını 50 baz referansından yukarı taşırken, koruyucu ifadeler (ör. hasta zararı yok, kullanım öncesi tespit) aşağı yönlü dengeler.<br>'
            '<b>Önemli Not:</b> NLP skoru ile öncelik skoru birbirinden farklı kavramlardır. Pozitif NLP skoru şikâyetin önemsiz, negatif olması ise tek başına yüksek öncelikli olduğu anlamına gelmez.'
            '</span></span>'
        )

        top_grid_html = (
            '<div class="k360-v2-grid-top">'
            '<section class="k360-v2-card soft-wave">'
            f'<div class="k360-pcard-hdr"><span class="k360-navy-circle">{svg_cube}</span>'
            '<div><h3 class="k360-hdr-t">Ürün ve Kayıt Bilgileri</h3><p class="k360-hdr-s">Şikâyete ait temel bilgiler</p></div></div>'
            '<div class="k360-pcard-body">'
            f'<div class="k360-item-row"><span class="k360-ic-tile">{svg_cube}</span><div><div class="k360-item-lbl">Ürün</div><div class="k360-item-val">{_detail_value(clean_product)}</div></div></div>'
            f'<div class="k360-item-row"><span class="k360-ic-tile">{svg_doc}</span><div><div class="k360-item-lbl">Üretici Firma</div><div class="k360-item-val">{_detail_value(manufacturer)}</div></div></div>'
            f'<div class="k360-item-row"><span class="k360-ic-tile">{svg_barcode}</span><div><div class="k360-item-lbl">MDR Rapor No</div><div class="k360-item-val">{_detail_value(d.get("order_no"))}</div></div></div>'
            '</div></section>'
            '<section class="k360-v2-card">'
            '<div class="k360-ecard-banner">'
            f'<div class="k360-ecard-hdr-l"><span class="k360-glass-ic">{svg_trend}</span>'
            '<div><h3 class="k360-ecard-t">Olay ve Öncelik Değerlendirmesi</h3><p class="k360-ecard-s">Şikâyetin durumu ve öncelik seviyesi</p></div></div>'
            f'<span class="k360-prio-pill {prio_cls}">{svg_warn} {_detail_value(auto_prio)} Öncelik</span>'
            '</div>'
            '<div class="k360-ecard-body">'
            '<div class="k360-ecard-mid">'
            '<div class="k360-ecard-left">'
            f'<div class="k360-item-row"><span class="k360-ic-tile">{svg_alert_c}</span><div><div class="k360-item-lbl">Raporlanan Olay Türü</div><div class="k360-item-val">{_detail_value(event_label)}</div></div></div>'
            f'<div class="k360-item-row"><span class="k360-ic-tile">{svg_heart}</span><div><div class="k360-item-lbl">Klinik Sağlık Etkisi</div><div class="k360-item-val">{_detail_value(health_effect)}</div></div></div>'
            '</div>'
            '<div class="k360-ring-wrap">'
            f'<svg width="88" height="88" viewBox="0 0 92 92" aria-label="Öncelik skoru">'
            '<defs><linearGradient id="k360RingGrad" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#1d63dc"/><stop offset="100%" stop-color="#38bdf8"/></linearGradient></defs>'
            f'<circle cx="46" cy="46" r="36" fill="none" stroke="{ring_track_hex}" stroke-width="7.5"/>'
            f'<circle cx="46" cy="46" r="36" fill="none" stroke="url(#k360RingGrad)" stroke-width="7.5" stroke-linecap="round" stroke-dasharray="{ring_dash} {ring_circumference}" transform="rotate(-90 46 46)"/>'
            f'<text x="46" y="45" text-anchor="middle" font-size="15.5" font-weight="800" fill="{ring_val_hex}">{p_rank:.1f}</text>'
            f'<text x="46" y="59" text-anchor="middle" font-size="9.5" font-weight="600" fill="{ring_sub_hex}">/ 100</text>'
            '</svg>'
            f'<div><div class="k360-ring-meta-lbl">Öncelik Skoru</div><div class="k360-ring-meta-val">{p_rank:.1f} <span>/ 100</span></div></div>'
            '</div></div>'
            f'<div class="k360-bar-track"><div class="k360-bar-fill" style="width:{score_percent}%"></div></div>'
            '<div class="k360-nlp-panel">'
            '<div class="k360-nlp-top-row">'
            '<div class="k360-nlp-main-left">'
            f'<span class="k360-nlp-score-badge" style="background:{nlp_bg};color:{nlp_fg};border:1px solid {nlp_bd};">✦ NLP {nlp_meta["formatted"]}</span>'
            f'<span class="k360-nlp-scale-tag" style="background:{nlp_bg};color:{nlp_fg};border:1px solid {nlp_bd};">{escape(nlp_meta["label"])}</span>'
            f'<span class="k360-nlp-reason-txt">• {_detail_value(reason_disp)}</span>'
            '</div>'
            f'<div class="k360-nlp-src-wrap"><span class="k360-nlp-source-pill">Şikâyet metninden</span>{nlp_tip_html}</div>'
            '</div>'
            f'<div class="k360-nlp-explain-box">{nlp_contrib_html} <span style="color:#64748b;">NLP skoru şikâyet metnindeki dil/ifade yönelimini ölçer; öncelik skorundan ayrı bir ölçüttür.</span></div>'
            '</div>'
            '</div></section>'
            '</div>'
        )
        st.markdown(top_grid_html, unsafe_allow_html=True)

        failure_info = current_failure.to_record()
        sentiment_lbl = f"{nlp_meta['formatted']} · {nlp_meta['label']}"
        nlp_fam_to_cls = {"red": "rose", "gray": "gray", "green": "green"}
        sentiment_tag_cls = nlp_fam_to_cls.get(nlp_meta["color_family"], "gray")
        sentiment_ic_cls = sentiment_tag_cls

        topic_lbl = curr_group if curr_group != "Sınıflandırılamayan" else (str(d.get("category") or "Genel Bildirim"))
        if curr_validity == "Şikâyet Doğru":
            val_short, val_cls = "Geçerli", "green"
        elif curr_validity == "Şikâyet Yanlış":
            val_short, val_cls = "Hata Yok", "amber"
        else:
            val_short, val_cls = "İncelemede", "blue"

        b_item1 = (
            f'İnceleme ve bildirim metinlerinde <b>"{_detail_value(curr_cause)}"</b> ({_detail_value(curr_group.lower())}) bulgusu tespit edildi.'
            if curr_cause != UNKNOWN_SUBTYPE
            else f'Bildirim metninde genel kalite/fonksiyon geri bildirimi ({_detail_value(p_reason)}) saptandı.'
        )
        if "4582" in health_effect or "hasta/personel zararı yok" in p_reason.lower():
            b_item2 = "Olayda hasta veya personel güvenliğini etkileyen klinik bir zarar bildirilmemiştir."
        elif "injury" in event_type.lower() or "death" in event_type.lower():
            b_item2 = f'Klinik sağlık etkisi açısından yüksek dikkat gerektiren durum mevcuttur ({_detail_value(health_effect)}).'
        else:
            b_item2 = f'Klinik etki ve aciliyet profili: <b>{_detail_value(health_effect)}</b>.'

        if curr_validity == "Şikâyet Doğru":
            b_item3 = "Üretici servis bulguları arızayı doğrulamaktadır; üretim veya kalite kontrol süreciyle ilgili olası problem değerlendirilmelidir."
        elif curr_validity == "Şikâyet Yanlış":
            b_item3 = "Üretici testlerinde cihazın şartnamelere uygun çalıştığı belirtilmiştir; saha kullanım/aksesuar koşulları gözden geçirilebilir."
        else:
            b_item3 = f'Kök neden durumu: <b>{_detail_value(current_failure.cause_status)}</b>. Fiziksel doğrulama süreci takip edilmelidir.'

        cause_stmt_short = current_failure.cause_statement or current_failure.cause_status or "Belirtilmemiş"
        if len(cause_stmt_short) > 165:
            cause_stmt_short = cause_stmt_short[:162].rstrip() + "..."

        bot_grid_html = (
            '<div class="k360-v2-grid-bot">'
            '<section class="k360-v2-card">'
            f'<div class="k360-fcard-hdr"><span class="k360-layer-ic">{svg_layers}</span>'
            '<div><h3 class="k360-hdr-t">Arıza Sınıflandırması</h3><p class="k360-hdr-s">Şikâyetin detaylı sınıflandırma bilgileri</p></div></div>'
            '<div class="k360-fcard-rows">'
            f'<div class="k360-frow"><span class="k360-frow-ic blue">{svg_gear}</span><span class="k360-frow-lbl">Ana Arıza Grubu</span><span class="k360-frow-val">{_detail_value(curr_group)}</span></div>'
            f'<div class="k360-frow"><span class="k360-frow-ic indigo">{svg_target}</span><span class="k360-frow-lbl">Birincil Alt Arıza</span><span class="k360-frow-val">{_detail_value(curr_cause)}</span></div>'
            f'<div class="k360-frow"><span class="k360-frow-ic purple">{svg_wrench}</span><span class="k360-frow-lbl">Ek Bulgular</span><span class="k360-frow-val">{_detail_value(failure_info["Ek Bulgular"])}</span></div>'
            f'<div class="k360-frow"><span class="k360-frow-ic green">{svg_shield}</span><span class="k360-frow-lbl">Birincil Etiketin Kaynağı</span><span class="k360-frow-val">{_detail_value(current_failure.source)}</span></div>'
            f'<div class="k360-frow"><span class="k360-frow-ic amber">{svg_doc}</span><span class="k360-frow-lbl">Rapordaki Neden Açıklaması</span><span class="k360-frow-val">{_detail_value(cause_stmt_short)}</span></div>'
            '</div></section>'
            '<section class="k360-v2-card">'
            '<div class="k360-ncard-banner">'
            '<div class="k360-ncard-banner-top">'
            f'<div class="k360-ecard-hdr-l"><span class="k360-ai-chip-ic">{svg_chip}</span>'
            '<div><h3 class="k360-ecard-t">NLP Analiz Sonuçları</h3><p class="k360-ecard-s">Şikâyet metni yapay zekâ ile analiz edildi</p></div></div>'
            '<span class="k360-done-pill">✓ Analiz Tamamlandı</span>'
            '</div>'
            '<div class="k360-ncard-scale-box">'
            '<div class="k360-nlp-top-row">'
            '<div class="k360-nlp-main-left">'
            f'<span class="k360-nlp-score-badge" style="background:{nlp_bg};color:{nlp_fg};border:1px solid {nlp_bd};">✦ NLP {nlp_meta["formatted"]}</span>'
            f'<span class="k360-nlp-scale-tag" style="background:{nlp_bg};color:{nlp_fg};border:1px solid {nlp_bd};">{escape(nlp_meta["label"])}</span>'
            f'<span class="k360-nlp-reason-txt">• {_detail_value(reason_disp)}</span>'
            '</div>'
            f'<div class="k360-nlp-src-wrap"><span class="k360-nlp-source-pill">Şikâyet metninden</span>{nlp_tip_html}</div>'
            '</div>'
            '<div class="k360-nlp-meter-wrap">'
            f'<div class="k360-nlp-meter-track"><span class="k360-nlp-meter-zero"></span><span class="k360-nlp-meter-dot" style="left:{nlp_meta["scale_pct"]}%;background:{nlp_meta["hex"]};" title="NLP Skoru: {nlp_meta["formatted"]} ({escape(nlp_meta["label"])})"></span></div>'
            '<div class="k360-nlp-meter-labels"><span style="color:#dc2626;">-1 Negatif</span><span style="color:#64748b;">0 Nötr</span><span style="color:#16a34a;">+1 Pozitif</span></div>'
            '</div>'
            '</div>'
            '</div>'
            '<div class="k360-ncard-body">'
            '<div class="k360-nlp-triples">'
            f'<div class="k360-ntile"><span class="k360-ntile-ic {sentiment_ic_cls}">{svg_face}</span><div style="min-width:0;"><div class="k360-ntile-lbl">NLP Metin Skoru</div><span class="k360-ntile-tag {sentiment_tag_cls}" title="{_detail_value(sentiment_lbl)}">{_detail_value(sentiment_lbl)}</span></div></div>'
            f'<div class="k360-ntile"><span class="k360-ntile-ic blue">{svg_tag}</span><div style="min-width:0;"><div class="k360-ntile-lbl">Konu Kategorisi</div><span class="k360-ntile-tag blue" title="{_detail_value(topic_lbl)}">{_detail_value(topic_lbl)}</span></div></div>'
            f'<div class="k360-ntile"><span class="k360-ntile-ic {val_cls}">{svg_shield}</span><div style="min-width:0;"><div class="k360-ntile-lbl">Şikâyet Geçerliliği</div><span class="k360-ntile-tag {val_cls}">{_detail_value(val_short)}</span></div></div>'
            '</div>'
            '<div class="k360-nlp-highlights">'
            f'<div class="k360-nlp-hl-title">{svg_bulb}<span>Öne Çıkan NLP Bulguları</span></div>'
            f'<ul class="k360-nlp-hl-list"><li>{b_item1}</li><li>{b_item2}</li><li>{b_item3}</li></ul>'
            f'{svg_mesh}'
            '</div></div></section>'
            '</div>'
        )
        st.markdown(bot_grid_html, unsafe_allow_html=True)

        st.caption("Bu alan arıza bulgularını sınıflandırır; kesin kök neden kanıtı değildir. Bildirim ile üretici raporunun kaynakları ayrı gösterilir.")
        with st.expander("Sınıflandırma dayanaklarını göster"):
            if not current_failure.findings:
                st.info("Belirli bir arızayı destekleyen metin bulunamadı.")
            for finding in current_failure.findings:
                _detail_text(f"{finding.subtype} — {finding.source}", finding.evidence)

        if not has_translation and (raw_desc != "FDA vaka metni belirtilmemiş." or raw_plan != "Üretici inceleme/servis raporu henüz girilmemiş."):
            col_btn, _ = st.columns([1, 2])
            with col_btn:
                if st.button("Orijinal Metinleri Türkçeye Çevir", type="primary", use_container_width=True):
                    with st.spinner("Medikal terminolojiyle Türkçeye çevriliyor..."):
                        t_desc, t_plan = translate_and_cache_complaint(int(cid), force_translate=True)
                        if not t_desc and not t_plan: st.error("Google Çeviri servisi yanıt vermedi.")
                        else: st.rerun()

        _detail_text("Müşteri şikâyeti", disp_desc)
        if has_translation and tr_desc_val and tr_desc_val != raw_desc:
            with st.expander("Orijinal İngilizce Metni Göster (Event Description)"): st.caption(raw_desc)

        if st.session_state.get(f"report_saved_msg_{cid}"):
            st.success(st.session_state.pop(f"report_saved_msg_{cid}"))

        edit_state_key = f"edit_mfr_report_{cid}"
        if edit_state_key not in st.session_state:
            st.session_state[edit_state_key] = False

        btn_label = "➕ Üretici Raporu Ekle" if is_report_empty else "✏️ Raporu Güncelle"
        col_sol_spacer, col_sol_btn = st.columns([3.8, 1.2])
        with col_sol_btn:
            if st.button(btn_label, key=f"btn_toggle_report_{cid}", type="primary" if is_report_empty else "secondary", use_container_width=True):
                st.session_state[edit_state_key] = not st.session_state[edit_state_key]
                st.rerun()

        _detail_text("Üretilen çözüm / Üretici incelemesi", disp_plan, solution=True)

        if st.session_state.get(edit_state_key):
            with st.form(f"form_mfr_report_{cid}"):
                st.markdown("##### 📝 Üretici İnceleme / Servis Raporu Girişi")
                default_report_val = "" if is_report_empty else disp_plan
                new_report_input = st.text_area(
                    "Üretilen Çözüm / Üretici İncelemesi Metni",
                    value=default_report_val,
                    height=150,
                    placeholder="Üretici inceleme bulgularını, yapılan servis/onarım işlemlerini veya kök neden açıklamasını buraya giriniz..."
                )
                f_col1, f_col2, _ = st.columns([1.2, 1.2, 3.6])
                save_report_btn = f_col1.form_submit_button("💾 Kaydet", type="primary", use_container_width=True)
                cancel_report_btn = f_col2.form_submit_button("İptal", use_container_width=True)

            if save_report_btn:
                if not new_report_input.strip():
                    st.warning("Lütfen kaydedilecek üretici raporu metnini giriniz.")
                else:
                    update_manufacturer_report(int(cid), new_report_input.strip(), user["username"])
                    st.session_state[edit_state_key] = False
                    st.session_state[f"report_saved_msg_{cid}"] = (
                        "Üretici raporu başarıyla eklendi ve işlem geçmişine kaydedildi."
                        if is_report_empty else
                        "Üretici raporu başarıyla güncellendi ve işlem geçmişine kaydedildi."
                    )
                    st.rerun()
            elif cancel_report_btn:
                st.session_state[edit_state_key] = False
                st.rerun()

        if has_translation and tr_plan_val and tr_plan_val != raw_plan:
            with st.expander("Orijinal İngilizce Metni Göster (Manufacturer Narrative)"): st.caption(raw_plan)

        if st.session_state.get(f"lifecycle_saved_msg_{cid}"):
            st.success(st.session_state.pop(f"lifecycle_saved_msg_{cid}"))

        if can_manage_quality:
            with st.expander("Kayıt Durumu, Kök Neden ve Açık DÖF / Aksiyon Yönetimi"):
                with st.form(f"form_lifecycle_{cid}"):
                    lc1, lc2, lc3, lc4 = st.columns(4)
                    curr_st = str(d.get("status") or "İncelemede")
                    st_idx = STATUSES.index(curr_st) if curr_st in STATUSES else 0
                    new_st = lc1.selectbox("Kayıt Durumu", STATUSES, index=st_idx)

                    curr_vl = str(d.get("validity") or "Değerlendirilmedi")
                    vl_idx = VALIDITIES.index(curr_vl) if curr_vl in VALIDITIES else 0
                    new_vl = lc2.selectbox(
                        "Doğrulama Kararı",
                        VALIDITIES,
                        index=vl_idx,
                        help="'Değerlendirilmedi' bırakılırsa metinden otomatik hesaplanır; manuel seçim yapılırsa öncelikli kabul edilir.",
                    )

                    curr_at = str(d.get("action_type") or "İnceleme gerekli")
                    at_idx = ACTION_TYPES.index(curr_at) if curr_at in ACTION_TYPES else 0
                    new_at = lc3.selectbox("Aksiyon Türü", ACTION_TYPES, index=at_idx)
                    new_owner = lc4.text_input("Sorumlu Birim / Kişi", value=str(d.get("owner") or "kalite"))

                    rc_col1, rc_col2 = st.columns(2)
                    new_rc = rc_col1.text_area("Kesinleşen Kök Neden (root_cause)", value=str(d.get("root_cause") or ""), height=85)
                    new_fnd = rc_col2.text_area("Teknik Bulgular / Notlar (findings)", value=str(d.get("findings") or ""), height=85)
                    new_urg = st.checkbox("Acil müşteri geri dönüşü gerekli", value=bool(d.get("urgent_return")))

                    if st.form_submit_button("İnceleme ve Durum Bilgilerini Güncelle", type="primary"):
                        save_investigation(
                            cid=int(cid),
                            findings=new_fnd.strip(),
                            root=new_rc.strip(),
                            atype=new_at,
                            plan=raw_plan_db,
                            validity=new_vl,
                            urgent=new_urg,
                            status=new_st,
                            user=user["username"],
                            owner=new_owner.strip() or "kalite",
                        )
                        st.session_state[f"lifecycle_saved_msg_{cid}"] = "Kayıt durumu ve kök neden bilgileri güncellendi."
                        st.rerun()

                act_df = actions(int(cid))
                st.divider()
                st.markdown("**Bu Şikâyete Bağlı DÖF ve Aksiyon Görevleri**")
                if not act_df.empty:
                    for _, a_row in act_df.iterrows():
                        aid = int(a_row["id"])
                        ac1, ac2, ac3 = st.columns([3.0, 1.3, 1.0])
                        act_sub_col = "#A8B5C5" if is_dark_mode() else "#64748b"
                        ac1.markdown(f"**#{aid} — {escape(str(a_row['title']))}**  \n<span style='font-size:12px;color:{act_sub_col};'>Sorumlu: {escape(str(a_row['assignee']))} · Termin: {escape(str(a_row['due_date']))}</span>", unsafe_allow_html=True)
                        act_statuses = ["Planlandı", "Devam Ediyor", "Tamamlandı", "İptal"]
                        curr_as = str(a_row.get("status") or "Planlandı")
                        if curr_as not in act_statuses:
                            act_statuses = [curr_as] + act_statuses
                        sel_as = ac2.selectbox("Durum", act_statuses, index=act_statuses.index(curr_as), key=f"act_st_sel_{aid}", label_visibility="collapsed")
                        if ac3.button("Güncelle", key=f"btn_upd_act_{aid}", use_container_width=True):
                            update_action_status(aid, sel_as, int(cid), user=user["username"])
                            st.session_state[f"lifecycle_saved_msg_{cid}"] = f"DÖF/Aksiyon #{aid} durumu '{sel_as}' olarak güncellendi."
                            st.rerun()
                else:
                    st.caption("Bu şikâyet için henüz açılmış bir DÖF / aksiyon görevi bulunmuyor.")

                with st.form(f"form_quick_add_act_{cid}", clear_on_submit=True):
                    qa1, qa2, qa3, qa4 = st.columns([2.2, 1.3, 1.1, 1.0])
                    q_title = qa1.text_input("Yeni Aksiyon / DÖF Başlığı", placeholder="Örn: Rulman tedarikçi lot kontrolü")
                    q_ass = qa2.text_input("Sorumlu", value="Kalite Güvence")
                    q_due = qa3.date_input("Termin", value=date.today())
                    if qa4.form_submit_button("Aksiyon Ekle", use_container_width=True):
                        if q_title.strip():
                            add_action(int(cid), q_title.strip(), q_ass.strip() or "Kalite", q_due.isoformat(), user["username"])
                            st.session_state[f"lifecycle_saved_msg_{cid}"] = "Yeni DÖF / aksiyon görevi eklendi."
                            st.rerun()

    # =========================================================================
    # SEKME 2: DOĞRULUK ANALİZİ
    # =========================================================================
    elif active_sd_tab == "dogruluk":
        with st.container(key="sd_card_t2"):
            st.markdown(
                '<div class="k360-sec-hdr-row">'
                '<span class="k360-sim-chart-t" style="font-size:1.08rem;">Müşteri Beyanı ve Üretici Raporu Doğruluk Analizi</span>'
                '<span class="k360-hover-info"><span class="k360-hover-icon">i</span>'
                '<span class="k360-hover-tip"><strong class="tip-h">Doğruluk Analizi Nasıl Çalışır?</strong>'
                'Sağdaki <b>Doğruluk Analizini Başlat</b> butonuna bastığınızda sistem, müşterinin bildirdiği semptom ile üreticinin teknik servis bulgularını karşılaştırarak şikâyetin doğrulanıp doğrulanmadığını açıklar.'
                '</span></span></div>',
                unsafe_allow_html=True,
            )
            col_cmp1, col_cmp2 = st.columns([3.2, 1.1])
            with col_cmp1:
                st.markdown(
                    f'<div class="k360-diff-text-grid" style="margin-bottom:4px;">'
                    f'<div class="k360-diff-text-col"><div class="k360-diff-col-hdr">Müşteri Şikâyeti (Özet)</div><div class="k360-diff-prose">{_detail_value(disp_desc[:260] + ("..." if len(disp_desc) > 260 else ""))}</div></div>'
                    f'<div class="k360-diff-text-col cand"><div class="k360-diff-col-hdr">Üretici Raporu (Özet)</div><div class="k360-diff-prose">{_detail_value(disp_plan[:260] + ("..." if len(disp_plan) > 260 else ""))}</div></div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            with col_cmp2:
                st.write("")
                if st.button("Doğruluk Analizini Başlat", type="primary", use_container_width=True, key=f"btn_verify_{cid}"):
                    with st.spinner("Analiz ediliyor..."):
                        sol_l, comp_l = str(d.get("action_plan") or "").lower(), str(d.get("description") or "").lower()
                        subject = "motor elceğinin aşırı ısınması" if any(k in comp_l for k in ["overheating","hot","ısın"]) else ("pens mekanizmasının kilitlenmesi" if any(k in comp_l for k in ["collet","stuck","pens"]) else ("cihaz kablo hasarı ve temassızlığı" if any(k in comp_l for k in ["cable","kablo"]) else ("rulman dağılması ve mekanik ses" if any(k in comp_l for k in ["bearing","rulman"]) else "motor fonksiyon kaybı ve ani durma")))
                        structured_data = analyze_with_llm_json(comp_l, sol_l)
                        if structured_data and isinstance(structured_data, dict) and "is_evaluated" in structured_data:
                            is_eval, is_def = structured_data.get("is_evaluated", True), structured_data.get("is_defect_confirmed", False)
                            temp, damages = structured_data.get("max_temperature_f"), structured_data.get("identified_damages_tr", [])
                            temp_str, dmg_str = (f" (ölçülen sıcaklık: {temp}°F)" if temp else ""), (", ".join(damages) if damages else "mekanik/elektriksel sapma")
                            if not is_eval: paragraph = "**İnceleme Yapılamadı (Sonuçsuz);** çünkü üretici inceleme raporunda cihazın fabrikaya fiziki olarak geri gönderilmediği tespit edilmiştir."
                            elif not is_def: paragraph = f"**Şikâyet Doğrulanamadı (Hata Yok);** çünkü üreticinin laboratuvar testlerinde cihazın teknik şartnamelere tam uyumlu çalıştığı görülmüş{temp_str}, bildirilen arıza tekrarlanamamıştır."
                            else: paragraph = f"**Şikâyet Doğru;** çünkü üretici teknik servis incelemesinde somut olarak {dmg_str} tespit edilmiş{temp_str}; arızalı bileşenler doğrulanarak kalite süreci işletilmiştir."
                            st.session_state[f"cmp_analysis_method_{cid}"] = "Analiz Metodu: LLM Yapılandırılmış Veri Çıkarımı (JSON)"
                        else:
                            if curr_validity == "Şikâyet Yanlış":
                                paragraph = f"**Şikâyet Doğrulanamadı (Hata Yok);** çünkü bildirilen {subject} arızasına karşılık üretici testlerinde cihazın şartnamelere uygun çalıştığı görülmüştür."
                            elif curr_validity == "Şikâyet Doğru":
                                paragraph = f"**Şikâyet Doğru;** çünkü bildirilen {subject} arızası veya ilişkili mekanik bulgular teknik servis incelemesinde somut olarak tespit edilmiş ve doğrulanmıştır."
                            else:
                                paragraph = "**İnceleme Yapılamadı (Sonuçsuz);** çünkü cihaz fabrikaya geri gönderilmediğinden veya inceleme raporu henüz tamamlanmadığından fiziki doğrulama yapılamamıştır."
                            st.session_state[f"cmp_analysis_method_{cid}"] = "Analiz Metodu: Negasyon Korumalı Kural & Karar Ağacı"
                        st.session_state[f"cmp_analysis_{cid}"] = paragraph

            if st.session_state.get(f"cmp_analysis_{cid}"):
                st.divider()
                if st.session_state.get(f"cmp_analysis_method_{cid}"):
                    st.caption(re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", st.session_state[f"cmp_analysis_method_{cid}"]).strip())
                st.markdown(f'<div class="k360-verify-result-box">{st.session_state[f"cmp_analysis_{cid}"]}</div>', unsafe_allow_html=True)

    # =========================================================================
    # SEKME 3: İLETİŞİM TAKİBİ
    # =========================================================================
    elif active_sd_tab == "iletisim":
        with st.container(key="sd_card_t3"):
            st.markdown(
                '<div class="k360-sec-hdr-row">'
                '<span class="k360-sim-chart-t" style="font-size:1.08rem;">Müşteri ve Klinik İletişim Takibi</span>'
                '<span class="k360-hover-info"><span class="k360-hover-icon">i</span>'
                '<span class="k360-hover-tip"><strong class="tip-h">İletişim Takibi Rehberi</strong>'
                'Bu şikâyetle ilgili yapılan telefon aramalarını, gönderilen bilgilendirme e-postalarını ve görüşme notlarını aşağıdaki formdan kayıt altına alabilirsiniz.'
                '</span></span></div>',
                unsafe_allow_html=True,
            )
            if d["urgent_return"]:
                st.error("ACİL GERİ DÖNÜŞ TALEBİ: Müşteri hizmetleri ilgili hastane / kurum ile öncelikli iletişime geçmelidir.")
            logs = communications(cid)
            if not logs.empty:
                logs_tr = logs.rename(columns={
                    "channel": "İletişim Kanalı",
                    "outcome": "Görüşme Sonucu",
                    "notes": "Görüşme Notu",
                    "created_by": "Kaydeden",
                    "created_at": "Tarih / Saat",
                })
                st.dataframe(logs_tr, use_container_width=True, hide_index=True)
            with st.form("contact"):
                ct1, ct2 = st.columns(2)
                channel = ct1.selectbox("İletişim Kanalı", ["Telefon", "E-posta", "SMS", "Diğer"])
                outcome = ct2.selectbox("Görüşme Sonucu", ["Bekliyor", "Arandı - ulaşıldı", "Arandı - ulaşılamadı", "E-posta gönderildi", "Müşteri yanıtı bekleniyor", "Tamamlandı"])
                notes = st.text_area("Görüşme Özeti / Notu", height=85, placeholder="Yapılan görüşmenin özetini veya müşteriye iletilen bilgiyi yazın...")
                if st.form_submit_button("İletişim Kaydını Ekle", type="primary"):
                    add_contact(cid, channel, outcome, notes, user["username"])
                    st.success("İletişim kaydı eklendi.")
                    st.rerun()

    # =========================================================================
    # SEKME 4: İŞ AKIŞI VE TAKİP
    # =========================================================================
    elif active_sd_tab == "wf":
        if st.session_state.get(f"wf_saved_msg_{cid}"):
            st.success(st.session_state.pop(f"wf_saved_msg_{cid}"))

        wf_is_opened = wf is not None
        wf_status = (wf.get("status") if wf_is_opened else None) or str(d.get("status") or "Yeni")
        wf_dept = (wf.get("department") if wf_is_opened else None) or "Atanmadı"
        wf_assignee = (wf.get("assignee") if wf_is_opened else "") or ""
        wf_prio = (wf.get("priority") if wf_is_opened else None) or auto_prio
        wf_due_iso = (wf.get("due_date") if wf_is_opened else "") or ""

        wf_due_disp = "Belirlenmedi"
        if wf_due_iso:
            try:
                wf_due_disp = date.fromisoformat(wf_due_iso[:10]).strftime("%d.%m.%Y")
            except Exception:
                wf_due_disp = wf_due_iso

        wf_opened_disp = format_tr_datetime(wf["opened_at"]) if (wf_is_opened and wf.get("opened_at")) else format_tr_datetime(d.get("created_at"))
        wf_updated_disp = format_tr_datetime(wf["updated_at"]) if (wf_is_opened and wf.get("updated_at")) else format_tr_datetime(d.get("updated_at") or d.get("created_at"))
        short_complaint_summary = f"{clean_product} — {disp_desc[:150]}{'...' if len(disp_desc) > 150 else ''}"

        with st.container(key="sd_card_wf_summary"):
            state_badge = (
                '<span class="k360-wf-state-pill active">● İş Akışı Aktif</span>'
                if wf_is_opened
                else '<span class="k360-wf-state-pill idle">● İş Akışı Açılmadı</span>'
            )
            st.markdown(
                '<div class="k360-sec-hdr-row" style="margin-bottom:4px;">'
                '<span class="k360-sim-chart-t" style="font-size:1.15rem;">Şikâyet İş Akışı ve Takip</span>'
                '<span class="k360-hover-info"><span class="k360-hover-icon">i</span>'
                '<span class="k360-hover-tip"><strong class="tip-h">İş Akışı ve Takip Rehberi</strong>'
                'Şikâyet sorumlusu, departman ataması, işlem durumu, hedef tarih ve çözüm notları kalıcı şikâyet numarası ile takip edilir. '
                'Kaydedilen her açma ve güncelleme işlemi otomatik olarak <b>İşlem Geçmişi</b> sekmesine işlenir.'
                '</span></span></div>'
                '<div class="k360-sim-chart-s" style="margin-bottom:10px;">Şikâyet sorumlusu, işlem durumu, hedef tarih ve işlem geçmişi kalıcı ID ile takip edilir.</div>'
                '<div class="k360-wf-id-bar">'
                f'<span class="k360-wf-id-left"><span class="k360-wf-id-badge">ID</span>Kalite360 Şikâyet No: {_detail_value(d.get("complaint_no"))}</span>'
                f'{state_badge}'
                '</div>'
                f'<div class="k360-wf-summary-line"><strong>Şikâyet:</strong> {_detail_value(short_complaint_summary)}</div>'
                '<div class="k360-wf-kpi-grid">'
                f'<div class="k360-wf-kpi"><div class="k360-wf-kpi-lbl">Durum</div><div class="k360-wf-kpi-val">{_detail_value(wf_status)}</div></div>'
                f'<div class="k360-wf-kpi"><div class="k360-wf-kpi-lbl">Departman</div><div class="k360-wf-kpi-val">{_detail_value(wf_dept)}</div>'
                f'<div class="k360-wf-kpi-sub">{("Atanan: " + _detail_value(wf_assignee)) if wf_assignee else "Personel atanmadı"}</div></div>'
                f'<div class="k360-wf-kpi"><div class="k360-wf-kpi-lbl">Öncelik</div><div class="k360-wf-kpi-val">{_detail_value(wf_prio)}</div></div>'
                f'<div class="k360-wf-kpi"><div class="k360-wf-kpi-lbl">Hedef Tarih</div><div class="k360-wf-kpi-val">{_detail_value(wf_due_disp)}</div></div>'
                '</div>'
                f'<div class="k360-wf-timestamps">Açılış: <strong>{escape(wf_opened_disp)}</strong> &nbsp;|&nbsp; Son güncelleme: <strong>{escape(wf_updated_disp)}</strong></div>',
                unsafe_allow_html=True,
            )

        open_panel_key = f"wf_open_panel_{cid}"
        if open_panel_key not in st.session_state:
            st.session_state[open_panel_key] = False

        if not wf_is_opened and not st.session_state[open_panel_key]:
            with st.container(key="sd_card_wf_open"):
                st.markdown(
                    '<div class="k360-wf-open-box">'
                    '<div class="k360-wf-open-title">İş Akışı Açma</div>'
                    '<p class="k360-wf-open-sub">Bu şikâyet kaydı için henüz aktif bir iş akışı başlatılmamıştır. '
                    'Sorumlu departman, atanan personel, hedef tamamlanma tarihi ve ilk aksiyon notunu tanımlayarak iş akışını başlatabilirsiniz.</p>'
                    '</div>',
                    unsafe_allow_html=True,
                )
                op_c1, _ = st.columns([1.4, 2.6])
                if op_c1.button("Bu Şikâyet İçin İş Akışı Aç", type="primary", use_container_width=True, key=f"btn_start_wf_{cid}"):
                    st.session_state[open_panel_key] = True
                    st.rerun()
        else:
            wf_ver_key = f"wf_form_ver_{cid}"
            if wf_ver_key not in st.session_state:
                st.session_state[wf_ver_key] = 0
            ver = st.session_state[wf_ver_key]

            form_heading = "İş Akışı Güncelle" if wf_is_opened else "Yeni İş Akışı Aç"
            submit_lbl = "Güncellemeyi Kaydet" if wf_is_opened else "İş Akışını Aç ve Kaydet"

            with st.container(key="sd_card_wf_form"):
                st.markdown(
                    f'<div class="k360-sec-hdr-row" style="margin-bottom:10px;">'
                    f'<span class="k360-sim-chart-t" style="font-size:1.08rem;">{form_heading}</span>'
                    '</div>',
                    unsafe_allow_html=True,
                )

                default_rec_by = (wf.get("recorded_by") if wf_is_opened else "") or str((user or {}).get("full_name") or (user or {}).get("username") or "")
                wf_in_recorder = st.text_input("İşlemi Kaydeden Personel", value=default_rec_by, placeholder="Ad Soyad", key=f"wf_rec_{cid}_{ver}")

                wf_c1, wf_c2 = st.columns(2, gap="medium")
                with wf_c1:
                    st_opts = list(STATUSES)
                    if wf_status not in st_opts:
                        st_opts = [wf_status] + st_opts
                    wf_in_status = st.selectbox("Şikâyet Durumu", options=st_opts, index=st_opts.index(wf_status), key=f"wf_status_{cid}_{ver}")

                    dept_opts = list(WORKFLOW_DEPARTMENTS)
                    if wf_dept not in dept_opts:
                        dept_opts = [wf_dept] + dept_opts
                    wf_in_dept = st.selectbox("Sorumlu Departman", options=dept_opts, index=dept_opts.index(wf_dept), key=f"wf_dept_{cid}_{ver}")

                    wf_in_assignee = st.text_input("Atanan Personel", value=wf_assignee, placeholder="Örn: Ahmet Yılmaz", key=f"wf_assignee_{cid}_{ver}")

                with wf_c2:
                    prio_opts = ["Düşük", "Orta", "Yüksek", "Kritik"]
                    prio_idx = prio_opts.index(wf_prio) if wf_prio in prio_opts else 1
                    wf_in_prio = st.selectbox("İşlem Önceliği", options=prio_opts, index=prio_idx, key=f"wf_prio_{cid}_{ver}")

                    wf_use_due = st.checkbox("Hedef tarih belirle", value=bool(wf_due_iso), key=f"wf_use_due_{cid}_{ver}")

                    default_due_obj = date.today()
                    if wf_due_iso:
                        try:
                            default_due_obj = date.fromisoformat(wf_due_iso[:10])
                        except Exception:
                            default_due_obj = date.today()

                    wf_in_due = st.date_input("Hedef Tamamlanma Tarihi", value=default_due_obj, disabled=not wf_use_due, format="DD.MM.YYYY", key=f"wf_due_{cid}_{ver}")

                wf_in_res = st.text_area("Uygulanan Çözüm / İşlem Sonucu", value=(wf.get("resolution") if wf_is_opened else "") or "", height=95, placeholder="Henüz çözüm uygulanmadıysa boş bırak.", key=f"wf_res_{cid}_{ver}")
                wf_in_note = st.text_area("Yeni İşlem Notu", value="", height=95, placeholder="Örn: Teknik inceleme planlandı.", key=f"wf_note_{cid}_{ver}")

                if not wf_is_opened:
                    sb_c1, sb_c2 = st.columns([3.5, 1.0])
                    save_clicked = sb_c1.button(submit_lbl, type="primary", use_container_width=True, key=f"btn_wf_save_{cid}_{ver}")
                    cancel_clicked = sb_c2.button("İptal", type="secondary", use_container_width=True, key=f"btn_wf_cancel_{cid}_{ver}")
                else:
                    save_clicked = st.button(submit_lbl, type="primary", use_container_width=True, key=f"btn_wf_save_{cid}_{ver}")
                    cancel_clicked = False

                if cancel_clicked:
                    st.session_state[open_panel_key] = False
                    st.rerun()

                if save_clicked:
                    due_to_save = wf_in_due.isoformat() if wf_use_due else ""
                    was_first = save_workflow(
                        cid=int(cid),
                        recorded_by=wf_in_recorder,
                        status=wf_in_status,
                        department=wf_in_dept,
                        assignee=wf_in_assignee,
                        priority=wf_in_prio,
                        due_date=due_to_save,
                        resolution=wf_in_res,
                        note=wf_in_note,
                        fallback_user=(user or {}).get("username", "sistem"),
                    )
                    st.session_state[open_panel_key] = False
                    st.session_state[wf_ver_key] = ver + 1
                    st.session_state[f"wf_saved_msg_{cid}"] = (
                        "İş akışı başarıyla açıldı ve İşlem Geçmişi sekmesine kaydedildi."
                        if was_first
                        else "İş akışı güncellendi ve İşlem Geçmişi sekmesine kaydedildi."
                    )
                    st.rerun()

    # =========================================================================
    # SEKME 5: İŞLEM GEÇMİŞİ
    # =========================================================================
    elif active_sd_tab == "audit":
        with st.container(key="sd_card_t4"):
            st.markdown(
                '<div class="k360-sec-hdr-row">'
                '<span class="k360-sim-chart-t" style="font-size:1.08rem;">Denetim İzi ve İşlem Geçmişi (Audit Log)</span>'
                '<span class="k360-hover-info"><span class="k360-hover-icon">i</span>'
                '<span class="k360-hover-tip"><strong class="tip-h">Denetim İzi (Audit Log)</strong>'
                'Kaydın oluşturulmasından itibaren yapılan tüm durum değişiklikleri, üretici raporu güncellemeleri ve DÖF işlemleri tarih ve kullanıcı bilgisiyle aşağıda listelenir.'
                '</span></span></div>',
                unsafe_allow_html=True,
            )
            hist = audit_history(cid)
            if not hist.empty:
                hist_display = hist.rename(columns={
                    "username": "Kullanıcı",
                    "event": "İşlem",
                    "details": "Detay / Açıklama",
                    "created_at": "Tarih / Saat",
                })
                st.dataframe(hist_display, use_container_width=True, hide_index=True)
            else:
                st.info("Bu kayıt için henüz işlem geçmişi bulunmuyor.")

    # =========================================================================
    # SEKME 6: TARİHÇE VE BENZERLİK (YALNIZCA BU SEKMİYE GEÇİNCE YÜKLENİR)
    # =========================================================================
    elif active_sd_tab == "benzerlik":
        past_data, same_model_df, same_cause_df, exact_match_df = _load_similarity_pools(cid, curr_model, curr_cause, saved_models)
        if not past_data.empty:
            curr_fail_rec = current_failure.to_record()
            curr_extra_str = str(curr_fail_rec.get("Ek Bulgular") or "Yok")
            curr_part_ref = extract_damaged_part({
                "action_plan": d.get("action_plan"),
                "Alt Arıza Türü": curr_cause,
                "Ek Bulgular": curr_extra_str,
            })
            curr_action_ref = map_engineering_action({
                "action_type": d.get("action_type"),
                "action_plan": d.get("action_plan"),
                "Şikâyet Doğruluğu": curr_validity,
            })

            exact_cnt = len(exact_match_df)
            model_cnt = len(same_model_df)
            cause_cnt = len(same_cause_df)

            exact_conf_cnt = len(exact_match_df[exact_match_df["Şikâyet Doğruluğu"] == "Şikâyet Doğru"]) if not exact_match_df.empty else 0
            exact_conf_pct = (exact_conf_cnt / exact_cnt * 100.0) if exact_cnt > 0 else 0.0
            capa_needed = (exact_cnt >= 10 and exact_conf_pct >= 50.0)

            capa_pill_html = (
                f'<span class="k360-sim-capa-pill warn">⚠ Kronik Tekrarlama ({exact_cnt} Tam Eşleşme) · DÖF Önerilir</span>'
                if capa_needed
                else f'<span class="k360-sim-capa-pill ok">✓ Kontrollü Havuz ({exact_cnt} Tam Eşleşme) · Standart Akış</span>'
            )

            svg_radar = '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5" fill="currentColor"/><path d="M12 3v3M21 12h-3M12 12l6-6"/></svg>'
            dna_html = (
                '<div class="k360-sim-dna-banner">'
                '<div class="k360-sim-dna-top">'
                f'<div class="k360-ecard-hdr-l"><span class="k360-sim-dna-ic">{svg_radar}</span>'
                '<div><h3 class="k360-sim-dna-title">Benzer Şikâyetler ve Mühendislik Tarihçe Analizi</h3>'
                '<p class="k360-sim-dna-sub">Çok boyutlu vaka parmak izi · Benzer bir satıra tıklayarak yan yana Diff kıyaslama panelini açabilirsiniz</p></div></div>'
                f'{capa_pill_html}'
                '</div>'
                '<div class="k360-sim-chips">'
                f'<span class="k360-sim-chip">Referans Vaka: <strong>{_detail_value(d.get("complaint_no"))}</strong></span>'
                f'<span class="k360-sim-chip">Model Kodu: <strong>{_detail_value(curr_model)}</strong></span>'
                f'<span class="k360-sim-chip">Ana Arıza Grubu: <strong>{_detail_value(curr_group)}</strong></span>'
                f'<span class="k360-sim-chip">Alt Arıza Türü: <strong>{_detail_value(curr_cause)}</strong></span>'
                f'<span class="k360-sim-chip">Odak Bileşen: <strong>{_detail_value(curr_part_ref)}</strong></span>'
                '</div></div>'
            )
            st.markdown(dna_html, unsafe_allow_html=True)

            scope_state_key = f"sim_scope_mode_{cid}"
            if scope_state_key not in st.session_state:
                st.session_state[scope_state_key] = "exact" if exact_cnt > 0 else ("model" if model_cnt > 0 else "cause")
            active_scope = st.session_state[scope_state_key]

            with st.container(key="sim_scope_bar"):
                sc_c1, sc_c2, sc_c3 = st.columns(3)
                lbl_tam = f"**Tam Eşleşme ({exact_cnt:,})**  \nAynı Model ({curr_model}) · Aynı Alt Arıza".replace(",", ".")
                lbl_mod = f"**Model Havuzu ({model_cnt:,})**  \n{curr_model} Modeline Ait Tüm Vakalar".replace(",", ".")
                lbl_ari = f"**Arıza Havuzu ({cause_cnt:,})**  \nTüm Modellerde '{curr_cause}'".replace(",", ".")
                if sc_c1.button(lbl_tam, key=f"btn_sc_exact_{cid}", type="primary" if active_scope == "exact" else "secondary", use_container_width=True):
                    st.session_state[scope_state_key] = "exact"
                    st.session_state[f"sim_df_nonce_{cid}"] = st.session_state.get(f"sim_df_nonce_{cid}", 0) + 1
                    st.rerun()
                if sc_c2.button(lbl_mod, key=f"btn_sc_model_{cid}", type="primary" if active_scope == "model" else "secondary", use_container_width=True):
                    st.session_state[scope_state_key] = "model"
                    st.session_state[f"sim_df_nonce_{cid}"] = st.session_state.get(f"sim_df_nonce_{cid}", 0) + 1
                    st.rerun()
                if sc_c3.button(lbl_ari, key=f"btn_sc_cause_{cid}", type="primary" if active_scope == "cause" else "secondary", use_container_width=True):
                    st.session_state[scope_state_key] = "cause"
                    st.session_state[f"sim_df_nonce_{cid}"] = st.session_state.get(f"sim_df_nonce_{cid}", 0) + 1
                    st.rerun()

            if active_scope == "exact":
                similar_pool, scope_label = exact_match_df.copy(), f"Tam Eşleşme ({curr_model} · {curr_cause})"
            elif active_scope == "model":
                similar_pool, scope_label = same_model_df.copy(), f"Model Havuzu ({curr_model})"
            else:
                similar_pool, scope_label = same_cause_df.copy(), f"Arıza Havuzu ({curr_cause})"

            if not similar_pool.empty:
                similar_pool["Benzerlik_Skoru"] = compute_similarity_scores(
                    similar_pool, d, curr_model, curr_group, curr_cause, auto_prio, curr_validity
                )
                pool_recs = similar_pool.to_dict("records")
                similar_pool["Mühendislik_Aksiyonu"] = [map_engineering_action(r) for r in pool_recs]
                similar_pool["Hasarlı_Alt_Bileşen"] = [extract_damaged_part(r) for r in pool_recs]

                pool_len = len(similar_pool)
                pool_share = (pool_len / max(1, len(past_data))) * 100.0
                confirmed_count = int((similar_pool["Şikâyet Doğruluğu"] == "Şikâyet Doğru").sum())
                unconfirmed_count = int((similar_pool["Şikâyet Doğruluğu"] == "Şikâyet Yanlış").sum())
                confirmed_ratio = (confirmed_count / pool_len * 100.0) if pool_len > 0 else 0.0
                avg_sim = float(similar_pool["Benzerlik_Skoru"].mean()) if pool_len > 0 else 0.0

                valid_actions = similar_pool[~similar_pool["Mühendislik_Aksiyonu"].isin(["Cihaz İade Edilmedi", "Aksiyon Belirtilmemiş"])]
                top_action = valid_actions["Mühendislik_Aksiyonu"].mode()[0] if not valid_actions.empty else "Teknik Servis İncelemesi"
                valid_parts = similar_pool[similar_pool["Hasarlı_Alt_Bileşen"] != "Belirtilmemiş / Genel"]
                top_part = valid_parts["Hasarlı_Alt_Bileşen"].mode()[0] if not valid_parts.empty else curr_part_ref

                sim_dates = pd.to_datetime(similar_pool["created_at"], format="mixed", errors="coerce")
                max_db_dt = pd.to_datetime(past_data["created_at"], format="mixed", errors="coerce").max()
                recent_90_cnt = int((sim_dates >= (max_db_dt - pd.Timedelta(days=90))).sum()) if pd.notna(max_db_dt) else 0

                ic_pool = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/><path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3"/></svg>'
                ic_check = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>'
                ic_tool = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4l-6.3 6.3a2 2 0 1 0 2.8 2.8l6.3-6.3a4 4 0 0 0 5.4-5.4l-2.6 2.6-2.2-.6-.6-2.2 2.6-2.6z"/></svg>'
                ic_brain = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 15h3M1 9h3M1 15h3"/></svg>'

                kpi_strip_html = (
                    '<div class="k360-sim-kpi-grid">'
                    f'<div class="k360-sim-kpi"><span class="k360-sim-kpi-ic blue">{ic_pool}</span><div><div class="k360-sim-kpi-lbl">Benzer Vaka Havuzu</div><div class="k360-sim-kpi-val">{f"{pool_len:,}".replace(",", ".")} kayıt</div><div class="k360-sim-kpi-sub">Genel arşivin %{pool_share:.1f} payı · Son 90 gün: {recent_90_cnt}</div></div></div>'
                    f'<div class="k360-sim-kpi"><span class="k360-sim-kpi-ic emerald">{ic_check}</span><div><div class="k360-sim-kpi-lbl">Teknik Doğrulama Oranı</div><div class="k360-sim-kpi-val">%{confirmed_ratio:.1f}</div><div class="k360-sim-kpi-sub">{f"{confirmed_count:,}".replace(",", ".")} doğrulanan · {unconfirmed_count} hata yok</div></div></div>'
                    f'<div class="k360-sim-kpi"><span class="k360-sim-kpi-ic indigo">{ic_tool}</span><div><div class="k360-sim-kpi-lbl">Baskın Mühendislik Bulgusu</div><div class="k360-sim-kpi-val compact">{_detail_value(top_action)}</div><div class="k360-sim-kpi-sub">Odak parça: {_detail_value(top_part)}</div></div></div>'
                    '</div>'
                )
                st.markdown(kpi_strip_html, unsafe_allow_html=True)

                # --- GERÇEK VERİYE DAYALI KARAR DESTEK METRİKLERİ ---
                pending_count = max(0, pool_len - confirmed_count - unconfirmed_count)
                high_risk_cnt = int(similar_pool["priority"].isin(["Kritik", "Yüksek"]).sum()) if "priority" in similar_pool.columns else 0

                if pd.notna(max_db_dt):
                    prev_90_mask = (sim_dates < (max_db_dt - pd.Timedelta(days=90))) & (sim_dates >= (max_db_dt - pd.Timedelta(days=180)))
                    prev_90_cnt = int(prev_90_mask.sum())
                else:
                    prev_90_cnt = 0

                if prev_90_cnt > 0:
                    delta_90 = recent_90_cnt - prev_90_cnt
                    pct_90 = (delta_90 / prev_90_cnt) * 100.0
                    if delta_90 > 0:
                        trend_note = f"bir önceki 90 güne ({prev_90_cnt} kayıt) göre <b>%{abs(pct_90):.0f} artış</b> var"
                    elif delta_90 < 0:
                        trend_note = f"bir önceki 90 güne ({prev_90_cnt} kayıt) göre <b>%{abs(pct_90):.0f} azalış</b> var"
                    else:
                        trend_note = f"bir önceki 90 günle ({prev_90_cnt} kayıt) <b>aynı seviyede</b> seyrediyor"
                else:
                    trend_note = "önceki 90 günlük dönemde kayıt bulunmuyor"

                top_part_cnt = int((similar_pool["Hasarlı_Alt_Bileşen"] == top_part).sum()) if not similar_pool.empty else 0
                top_part_pct = (top_part_cnt / pool_len * 100.0) if pool_len > 0 else 0.0

                if "Kök Neden Durumu" in similar_pool.columns:
                    unknown_rc_cnt = int(similar_pool["Kök Neden Durumu"].isin(["Üretici nedeni belirleyememiş", "Neden açıklaması bulunmuyor"]).sum())
                else:
                    unknown_rc_cnt = 0
                unknown_rc_pct = (unknown_rc_cnt / pool_len * 100.0) if pool_len > 0 else 0.0

                extra_counter = {}
                if "Ek Bulgular" in similar_pool.columns:
                    for ex_str in similar_pool["Ek Bulgular"].fillna("").astype(str):
                        for piece in ex_str.split(";"):
                            p_clean = piece.strip()
                            if p_clean and p_clean != "Yok":
                                extra_counter[p_clean] = extra_counter.get(p_clean, 0) + 1
                top_extra_item = max(extra_counter.items(), key=lambda kv: kv[1]) if extra_counter else None

                if top_action == "Laboratuvar Arıza Tespiti":
                    action_plain = "üretici incelemesiyle arıza doğrulandı (onarım/değişim detayı raporda belirtilmemiş)"
                else:
                    action_plain = f"en sık uygulanan işlem <b>{_detail_value(top_action)}</b>"

                extra_text = (
                    f" En sık eşlik eden ikincil bulgu: <b>{_detail_value(top_extra_item[0])}</b> ({top_extra_item[1]} kayıt)."
                    if top_extra_item else ""
                )

                # Arıza türüne özel somut mühendislik önerisi
                fault_key = f"{curr_group} {curr_cause} {top_part}".lower()
                if "rulman" in fault_key or "bearing" in fault_key:
                    concrete_step = "rulman tedarikçi partisi, yataklama sıkı geçme toleransı ve otoklav sonrası korozyon/yağlama dayanımı kontrol edilmeli"
                elif "ısın" in fault_key or "termal" in fault_key or "yanma" in fault_key:
                    concrete_step = "yüksek devir sürtünme testi, iç yağlama durumu ve soğutma/termal kesici eşikleri doğrulanmalı"
                elif "pens" in fault_key or "kilit" in fault_key or "uç" in fault_key or "collet" in fault_key:
                    concrete_step = "pens (collet) yay tansiyonu, tutma torku ve kesici uç yuva toleransları ölçülmeli"
                elif "elektrik" in fault_key or "kablo" in fault_key or "izolasyon" in fault_key or "sargı" in fault_key:
                    concrete_step = "kablo-konnektör lehim/temas noktaları ve yüksek gerilim kaçak akım (HiPot) test kayıtları denetlenmeli"
                elif "korozyon" in fault_key or "pas" in fault_key or "sızdırmaz" in fault_key:
                    concrete_step = "O-ring/conta sızdırmazlık parçaları ile hastane sterilizasyon/yıkama kimyasalı uyumu incelenmeli"
                elif "eğil" in fault_key or "kırıl" in fault_key or "gövde" in fault_key or "tolerans" in fault_key:
                    concrete_step = "ilgili üretim partisinin malzeme sertlik sertifikası, CNC işleme ölçüleri ve saha yüklenme koşulları gözden geçirilmeli"
                else:
                    concrete_step = "iade edilen cihazlarda fiziksel demontaj incelemesi yapılıp son kalite kontrol test adımları sıkılaştırılmalı"

                if capa_needed:
                    dof_decision_html = (
                        f'<b>DÖF Önerisi (Gerekli):</b> <b>{_detail_value(curr_model)}</b> modelinde <b>{_detail_value(curr_cause)}</b> '
                        f'sorunu <b>{exact_cnt} kez</b> tekrarlandı ve <b>%{exact_conf_pct:.1f}</b> oranında doğrulandı '
                        f'(eşik: ≥10 vaka ve ≥%50 doğrulama). '
                        f'<b>Öneri:</b> DÖF açılarak {concrete_step}.'
                    )
                else:
                    dof_decision_html = (
                        f'<b>DÖF Önerisi (Gerekli Değil):</b> Aynı model ve arızada <b>{exact_cnt} vaka</b> '
                        f'(<b>%{exact_conf_pct:.1f}</b> doğrulama) bulunuyor; bu değer kronik DÖF eşiğinin (≥10 vaka, ≥%50) altında. '
                        f'<b>Öneri:</b> Standart servis incelemesiyle takip edilmeli; tekrar artarsa {concrete_step}.'
                    )

                rc_gap_note = (
                    f" Kayıtların <b>%{unknown_rc_pct:.0f}</b>'inde ({unknown_rc_cnt} kayıt) kesin kök neden henüz belirtilmemiş."
                    if unknown_rc_cnt > 0 else ""
                )

                decision_html = (
                    '<section class="k360-sim-decision-card">'
                    '<div class="k360-sim-dec-hdr">'
                    f'<div class="k360-ecard-hdr-l"><span class="k360-sim-dec-ic">{ic_brain}</span>'
                    f'<div><h3 class="k360-sim-dec-t">Kalite Mühendisi Karar Destek Özeti</h3><p class="k360-sim-dec-s">İncelenen kapsam: {_detail_value(scope_label)}</p></div></div>'
                    f'<span class="k360-sim-dec-badge">✦ {f"{pool_len:,}".replace(",", ".")} Vaka İncelendi</span>'
                    '</div>'
                    '<div class="k360-sim-decision-body">'
                    f'<div class="k360-sim-insight-item"><div><b>Arıza Doğrulama Durumu:</b> {f"{pool_len:,}".replace(",", ".")} benzer kaydın <b>{f"{confirmed_count:,}".replace(",", ".")}</b>\'inde (<b>%{confirmed_ratio:.1f}</b>) arıza teknik incelemeyle doğrulandı; <b>{unconfirmed_count}</b> kayıtta kusur bulunmadı{f", <b>{pending_count}</b> kayıt incelemede" if pending_count else ""}.{rc_gap_note}</div></div>'
                    f'<div class="k360-sim-insight-item"><div><b>Sorunun Merkezi:</b> Vakaların <b>%{top_part_pct:.0f}</b>\'i ({top_part_cnt} kayıt) <b>{_detail_value(top_part)}</b> parçasında yoğunlaşıyor; {action_plain}.{extra_text}</div></div>'
                    f'<div class="k360-sim-insight-item"><div><b>Güncel Gidişat ve Risk:</b> Son 90 günde <b>{recent_90_cnt} yeni bildirim</b> geldi ({trend_note}). Bu grupta <b>{high_risk_cnt} adet</b> Kritik/Yüksek öncelikli vaka bulunuyor (ortalama eşleşme <b>%{avg_sim:.0f}</b>).</div></div>'
                    f'<div class="k360-sim-insight-item"><div>{dof_decision_html}</div></div>'
                    '</div></section>'
                )
                st.markdown(decision_html, unsafe_allow_html=True)

                similar_sorted = similar_pool.sort_values(by=["Benzerlik_Skoru", "id"], ascending=[False, False]).head(100).copy()
                similar_sorted["Kayıt Tarihi"] = similar_sorted["created_at"].astype(str).str.slice(0, 10)
                similar_sorted["Gösterilen_Metin"] = [
                    tr_d if (pd.notna(tr_d) and str(tr_d).strip()) else raw_d
                    for tr_d, raw_d in zip(
                        similar_sorted["tr_description"] if "tr_description" in similar_sorted.columns else [""] * len(similar_sorted),
                        similar_sorted["description"].fillna(""),
                    )
                ]
                detail_table = similar_sorted[[
                    "id", "complaint_no", "Kayıt Tarihi", "Benzerlik_Skoru", "Model_Kodu",
                    "Hata_Nedeni", "Şikâyet Doğruluğu", "Mühendislik_Aksiyonu", "Hasarlı_Alt_Bileşen", "Gösterilen_Metin",
                ]].rename(columns={
                    "id": "ID",
                    "complaint_no": "Şikâyet No",
                    "Benzerlik_Skoru": "Eşleşme",
                    "Model_Kodu": "Model",
                    "Hata_Nedeni": "Alt Arıza Türü",
                    "Mühendislik_Aksiyonu": "Alınan Aksiyon",
                    "Hasarlı_Alt_Bileşen": "Hasarlı Parça",
                    "Gösterilen_Metin": "Şikâyet Metni",
                })

                cmp_key = f"sim_cmp_id_{cid}"
                wide_key = f"sim_cmp_wide_{cid}"
                nonce_key = f"sim_df_nonce_{cid}"
                if nonce_key not in st.session_state:
                    st.session_state[nonce_key] = 0
                if wide_key not in st.session_state:
                    st.session_state[wide_key] = False

                active_cmp_id = st.session_state.get(cmp_key)
                if active_cmp_id and int(active_cmp_id) == int(cid):
                    active_cmp_id = None
                    st.session_state[cmp_key] = None

                is_wide_diff = bool(st.session_state.get(wide_key))

                def _render_diff_drawer(cand_id: int):
                    cand = get_complaint(int(cand_id))
                    if not cand:
                        st.info("Seçilen benzer kayıt bulunamadı.")
                        return

                    cand_model = extract_model_code(cand.get("product"), cand.get("findings"), saved_models)
                    cand_fail = classify_failure(cand)
                    cand_group = cand_fail.group
                    cand_cause = cand_fail.subtype
                    cand_extra = str(cand_fail.to_record().get("Ek Bulgular") or "Yok")
                    cand_val = classify_validity(cand)
                    cand_part = extract_damaged_part({
                        "action_plan": cand.get("action_plan"),
                        "Alt Arıza Türü": cand_cause,
                        "Ek Bulgular": cand_extra,
                    })
                    cand_action = map_engineering_action({
                        "action_type": cand.get("action_type"),
                        "action_plan": cand.get("action_plan"),
                        "Şikâyet Doğruluğu": cand_val,
                    })

                    match_rows = similar_pool[similar_pool["id"] == int(cand_id)]
                    if not match_rows.empty:
                        pair_score = int(match_rows.iloc[0]["Benzerlik_Skoru"])
                    else:
                        cand_df_one = past_data[past_data["id"] == int(cand_id)].copy()
                        pair_score = int(compute_similarity_scores(cand_df_one, d, curr_model, curr_group, curr_cause, auto_prio, curr_validity).iloc[0]) if not cand_df_one.empty else 50

                    cand_tr_desc = str(cand.get("tr_description") or "").strip()
                    cand_tr_plan = str(cand.get("tr_action_plan") or "").strip()
                    cand_raw_desc = str(cand.get("description") or "Belirtilmemiş")
                    cand_raw_plan_db = str(cand.get("action_plan") or "").strip()
                    cand_raw_plan = cand_raw_plan_db if cand_raw_plan_db else "Üretici inceleme/servis raporu henüz girilmemiş."

                    cand_disp_desc = cand_tr_desc if cand_tr_desc else cand_raw_desc
                    cand_disp_plan = cand_tr_plan if cand_tr_plan else cand_raw_plan

                    curr_toks_desc = _tokenize_tech_keywords(disp_desc)
                    cand_toks_desc = _tokenize_tech_keywords(cand_disp_desc)
                    shared_desc_toks = curr_toks_desc & cand_toks_desc

                    curr_toks_plan = _tokenize_tech_keywords(disp_plan)
                    cand_toks_plan = _tokenize_tech_keywords(cand_disp_plan)
                    shared_plan_toks = curr_toks_plan & cand_toks_plan

                    all_shared_toks = sorted(list((shared_desc_toks | shared_plan_toks)))[:8]

                    same_tags, diff_tags = [], []
                    if curr_model == cand_model: same_tags.append(f"Model: {curr_model}")
                    else: diff_tags.append(f"Model: {curr_model} ↔ {cand_model}")
                    if curr_group == cand_group: same_tags.append(f"Grup: {curr_group}")
                    else: diff_tags.append(f"Grup: {curr_group} ↔ {cand_group}")
                    if curr_cause == cand_cause: same_tags.append(f"Alt Arıza: {curr_cause}")
                    else: diff_tags.append(f"Alt Arıza: {curr_cause} ↔ {cand_cause}")
                    if curr_part_ref == cand_part: same_tags.append(f"Parça: {curr_part_ref}")
                    else: diff_tags.append(f"Parça: {curr_part_ref} ↔ {cand_part}")
                    if curr_validity == cand_val: same_tags.append(f"Doğruluk: {curr_validity}")
                    else: diff_tags.append(f"Doğruluk: {curr_validity} ↔ {cand_val}")
                    for tok in all_shared_toks[:4]:
                        same_tags.append(f'Ortak Terim: "{tok}"')

                    with st.container(key="sim_diff_panel_card"):
                        hdr_html = (
                            '<div class="k360-diff-hdr">'
                            '<div class="k360-diff-hdr-top">'
                            '<div><div class="k360-diff-title">Yan Yana Vaka Karşılaştırma (Diff Görünümü)</div>'
                            '<div class="k360-diff-sub">Sayfadan ayrılmadan mevcut vaka ile seçilen benzer vakanın bulgu ve metinlerini kıyaslayın</div></div>'
                            f'<span class="k360-diff-score-pill">%{pair_score} Eşleşme</span>'
                            '</div>'
                            '<div class="k360-diff-vs-row">'
                            f'<span class="k360-diff-case-pill curr">Mevcut: {_detail_value(d.get("complaint_no"))}</span>'
                            '<span style="color:#647b99;font-weight:800;font-size:0.85rem;">⇄</span>'
                            f'<span class="k360-diff-case-pill cand">Seçilen: {_detail_value(cand.get("complaint_no"))}</span>'
                            '</div></div>'
                        )
                        st.markdown(hdr_html, unsafe_allow_html=True)

                        cand_needs_tr = (not cand_tr_desc and cand_raw_desc != "Belirtilmemiş")
                        if cand_needs_tr:
                            b1, b2, b3, b4 = st.columns([1.15, 1.25, 1.35, 0.85])
                        else:
                            b1, b3, b4 = st.columns([1.25, 1.55, 0.95])
                            b2 = None

                        with b1:
                            mode_lbl = "◫ Yan Panele Küçült" if is_wide_diff else "⤢ Tam Genişlik"
                            if st.button(mode_lbl, key=f"btn_diff_wide_{cid}_{cand_id}", type="secondary", use_container_width=True):
                                st.session_state[wide_key] = not is_wide_diff
                                st.rerun()
                        if b2 is not None:
                            with b2:
                                if st.button("🌐 Seçileni Çevir", key=f"btn_diff_tr_{cid}_{cand_id}", type="secondary", use_container_width=True):
                                    with st.spinner("Benzer vaka Türkçeye çevriliyor..."):
                                        translate_and_cache_complaint(int(cand_id), force_translate=True)
                                        st.rerun()
                        with b3:
                            if st.button("↗ Bu Kaydın Detayına Git", key=f"btn_diff_goto_{cid}_{cand_id}", type="primary", use_container_width=True):
                                st.session_state["compare_return_id"] = int(cid)
                                st.session_state["compare_return_no"] = str(d.get("complaint_no") or cid)
                                st.session_state.detail_id = int(cand_id)
                                st.rerun()
                        with b4:
                            if st.button("✕ Kapat", key=f"btn_diff_close_{cid}_{cand_id}", type="secondary", use_container_width=True):
                                st.session_state[cmp_key] = None
                                st.session_state[nonce_key] = st.session_state.get(nonce_key, 0) + 1
                                st.rerun()

                        same_pills = "".join(f'<span class="k360-dtag same">✓ {escape(t)}</span>' for t in same_tags)
                        diff_pills = "".join(f'<span class="k360-dtag diff">≠ {escape(t)}</span>' for t in diff_tags) or '<span class="k360-dtag same">Tüm temel teknik parametreler örtüşüyor</span>'
                        tags_html = (
                            '<div class="k360-diff-tag-box">'
                            '<div class="k360-diff-tag-lbl">Kesişen Ortak Noktalar &amp; Farklılaşan Parametreler</div>'
                            f'<div class="k360-diff-tags">{same_pills}{diff_pills}</div>'
                            '</div>'
                        )
                        st.markdown(tags_html, unsafe_allow_html=True)

                        curr_dt = str(d.get("created_at") or "")[:10]
                        cand_dt = str(cand.get("created_at") or "")[:10]
                        cand_prio = str(cand.get("priority") or "Orta")
                        matrix_rows = [
                            ("Tarih / MDR No", f"{curr_dt} · {d.get('order_no') or '-'}", f"{cand_dt} · {cand.get('order_no') or '-'}", curr_dt[:7] == cand_dt[:7]),
                            ("Ürün Modeli", curr_model, cand_model, curr_model == cand_model),
                            ("Alt Arıza Türü", curr_cause, cand_cause, curr_cause == cand_cause),
                            ("Ek Bulgular", curr_extra_str, cand_extra, curr_extra_str == cand_extra),
                            ("Hasarlı Bileşen", curr_part_ref, cand_part, curr_part_ref == cand_part),
                            ("Teknik İşlem", curr_action_ref, cand_action, curr_action_ref == cand_action),
                            ("Doğruluk / Öncelik", f"{curr_validity} ({auto_prio})", f"{cand_val} ({cand_prio})", curr_validity == cand_val),
                        ]
                        tr_html = "".join(
                            f'<tr><td class="fld">{escape(lbl)}</td>'
                            f'<td>{_detail_value(v_l)}</td>'
                            f'<td class="st-col"><span class="k360-m-badge {"same" if eq else "diff"}">{"= Aynı" if eq else "≠ Farklı"}</span></td>'
                            f'<td>{_detail_value(v_r)}</td></tr>'
                            for lbl, v_l, v_r, eq in matrix_rows
                        )
                        matrix_html = (
                            '<table class="k360-diff-matrix">'
                            f'<thead><tr><th>Kriter</th><th>Mevcut ({_detail_value(d.get("complaint_no"))})</th><th style="text-align:center;">Durum</th><th>Seçilen ({_detail_value(cand.get("complaint_no"))})</th></tr></thead>'
                            f'<tbody>{tr_html}</tbody></table>'
                        )
                        st.markdown(matrix_html, unsafe_allow_html=True)

                        curr_desc_hl = _highlight_diff_text(disp_desc, shared_desc_toks, curr_toks_desc - cand_toks_desc)
                        cand_desc_hl = _highlight_diff_text(cand_disp_desc, shared_desc_toks, cand_toks_desc - curr_toks_desc)
                        curr_plan_hl = _highlight_diff_text(disp_plan, shared_plan_toks, curr_toks_plan - cand_toks_plan)
                        cand_plan_hl = _highlight_diff_text(cand_disp_plan, shared_plan_toks, cand_toks_plan - curr_toks_plan)

                        text_diff_html = (
                            '<div class="k360-diff-legend">'
                            '<span><b>Metin Karşılaştırma Anahtarı:</b></span>'
                            '<span><mark class="k360-hl-shared">Ortak teknik terim</mark></span>'
                            '<span><mark class="k360-hl-unique">Vakaya özgü farklı ifade</mark></span>'
                            '</div>'
                            '<div class="k360-sim-chart-t" style="font-size:0.82rem;margin-bottom:5px;">1. Müşteri Şikâyeti / Olay Metni Kıyaslaması</div>'
                            '<div class="k360-diff-text-grid">'
                            f'<div class="k360-diff-text-col"><div class="k360-diff-col-hdr">Mevcut Kayıt · {_detail_value(d.get("complaint_no"))}</div><div class="k360-diff-prose">{curr_desc_hl}</div></div>'
                            f'<div class="k360-diff-text-col cand"><div class="k360-diff-col-hdr">Seçilen Benzer · {_detail_value(cand.get("complaint_no"))}</div><div class="k360-diff-prose">{cand_desc_hl}</div></div>'
                            '</div>'
                            '<div class="k360-sim-chart-t" style="font-size:0.82rem;margin-bottom:5px;">2. Üretici İncelemesi / Teknik Bulgu Raporu Kıyaslaması</div>'
                            '<div class="k360-diff-text-grid" style="margin-bottom:2px;">'
                            f'<div class="k360-diff-text-col"><div class="k360-diff-col-hdr">Mevcut Rapor · {_detail_value(d.get("complaint_no"))}</div><div class="k360-diff-prose">{curr_plan_hl}</div></div>'
                            f'<div class="k360-diff-text-col cand"><div class="k360-diff-col-hdr">Seçilen Rapor · {_detail_value(cand.get("complaint_no"))}</div><div class="k360-diff-prose">{cand_plan_hl}</div></div>'
                            '</div>'
                        )
                        st.markdown(text_diff_html, unsafe_allow_html=True)

                if active_cmp_id and not is_wide_diff:
                    tbl_col, diff_col = st.columns([0.96, 1.24], gap="medium")
                else:
                    tbl_col, diff_col = st.container(), None

                if active_cmp_id and is_wide_diff:
                    _render_diff_drawer(int(active_cmp_id))

                with tbl_col:
                    with st.container(key="sim_table_wrap"):
                        st.markdown(
                            f'<div class="k360-sim-chart-t">En Yüksek Eşleşmeli Benzer Kayıtlar (İlk {len(detail_table)})</div>'
                            '<div class="k360-sim-chart-s" style="margin-bottom:8px;">Yan yana kıyaslamak (Diff panelini açmak) için tablodan bir satıra tıklayın · Aşağı kaydırılabilir</div>',
                            unsafe_allow_html=True,
                        )
                        tbl_cols_to_show = (
                            ["ID", "Şikâyet No", "Eşleşme", "Model", "Alt Arıza Türü", "Şikâyet Doğruluğu", "Hasarlı Parça"]
                            if (active_cmp_id and not is_wide_diff)
                            else list(detail_table.columns)
                        )
                        event = st.dataframe(
                            detail_table[tbl_cols_to_show],
                            use_container_width=True,
                            hide_index=True,
                            height=540 if (active_cmp_id and not is_wide_diff) else 400,
                            on_select="rerun",
                            selection_mode="single-row",
                            key=f"sim_df_widget_{cid}_{st.session_state[nonce_key]}",
                            column_config={
                                "ID": st.column_config.NumberColumn("ID", width="small"),
                                "Eşleşme": st.column_config.ProgressColumn(
                                    "Eşleşme",
                                    help="Model, arıza taksonomisi, ikincil bulgu ve semptom metni benzerlik skoru",
                                    format="%%%d",
                                    min_value=0,
                                    max_value=100,
                                ),
                            },
                        )
                        if hasattr(event, "selection") and event.selection.rows:
                            picked_id = int(detail_table.iloc[event.selection.rows[0]]["ID"])
                            if st.session_state.get(cmp_key) != picked_id:
                                st.session_state[cmp_key] = picked_id
                                st.rerun()

                if active_cmp_id and not is_wide_diff and diff_col is not None:
                    with diff_col:
                        _render_diff_drawer(int(active_cmp_id))

                ch_row1_l, ch_row1_r = st.columns([1.35, 1.0])
                with ch_row1_l:
                    with st.container(key="sd_card_ch1"):
                        st.markdown('<div class="k360-sim-chart-t">Benzer Vakaların Zamansal Seyri</div><div class="k360-sim-chart-s">Aylık tekrarlama frekansı ve kümelenme analizi</div>', unsafe_allow_html=True)
                        trend_df = pd.DataFrame({"dt": sim_dates}).dropna()
                        if not trend_df.empty:
                            trend_df["Ay"] = trend_df["dt"].dt.to_period("M").astype(str)
                            m_counts = trend_df.groupby("Ay", as_index=False).size().rename(columns={"size": "Vaka Sayısı"}).tail(18)
                            fig_trend = px.area(
                                m_counts, x="Ay", y="Vaka Sayısı", markers=True,
                                color_discrete_sequence=["#4b8ee6"],
                            )
                            fig_trend.update_traces(line=dict(width=2.4, color="#3b82f6"), fillcolor="rgba(75, 142, 230, 0.12)", marker=dict(size=5.5, color="#3b82f6"))
                            fig_trend.update_layout(
                                height=285, margin=dict(l=8, r=12, t=14, b=8),
                                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                                xaxis=dict(title="", showgrid=False, tickfont=dict(size=11, color="#5b7290")),
                                yaxis=dict(title="Vaka", gridcolor="#eef3f9", tickfont=dict(size=11, color="#5b7290")),
                            )
                            st.plotly_chart(apply_plotly_theme(fig_trend), use_container_width=True)
                        else:
                            st.caption("Tarih bilgisi yeterli değil.")

                with ch_row1_r:
                    with st.container(key="sd_card_ch2"):
                        st.markdown('<div class="k360-sim-chart-t">İnceleme Doğruluk Dağılımı</div><div class="k360-sim-chart-s">Teknik servis doğrulama sonuç oranları</div>', unsafe_allow_html=True)
                        val_counts = similar_pool["Şikâyet Doğruluğu"].value_counts().reset_index()
                        val_counts.columns = ["Doğruluk Durumu", "Adet"]
                        fig_val = px.pie(
                            val_counts, names="Doğruluk Durumu", values="Adet", hole=0.60,
                            color="Doğruluk Durumu",
                            color_discrete_map={
                                "Şikâyet Doğru": "#38a87c",
                                "Şikâyet Yanlış": "#df7078",
                                "İnceleme Yapılıyor": "#e3a842",
                                "Çözüm Belirtilmemiş": "#94a3b8",
                            },
                        )
                        fig_val.update_traces(textposition="inside", textinfo="percent", marker=dict(line=dict(color="#ffffff", width=2)))
                        fig_val.update_layout(
                            height=285, margin=dict(l=8, r=8, t=10, b=8),
                            paper_bgcolor="rgba(0,0,0,0)",
                            annotations=[dict(text=f"<b>{pool_len}</b><br>Vaka", x=0.5, y=0.5, font_size=13, showarrow=False, font_color="#183458")],
                            legend=dict(orientation="h", y=-0.12, x=0.5, xanchor="center", font=dict(size=11, color="#4e6585")),
                        )
                        st.plotly_chart(apply_plotly_theme(fig_val), use_container_width=True)

                ch_row2_l, ch_row2_r = st.columns(2)
                with ch_row2_l:
                    with st.container(key="sd_card_ch3"):
                        st.markdown('<div class="k360-sim-chart-t">Teknik Süreç ve Mühendislik Aksiyonları</div><div class="k360-sim-chart-s">Üretici raporlarına göre işlem kırılımı</div>', unsafe_allow_html=True)
                        act_counts = similar_pool["Mühendislik_Aksiyonu"].value_counts().reset_index()
                        act_counts.columns = ["Alınan Aksiyon", "Vaka Sayısı"]
                        act_counts = act_counts.sort_values("Vaka Sayısı", ascending=True)
                        fig_actions = px.bar(
                            act_counts, x="Vaka Sayısı", y="Alınan Aksiyon", orientation="h",
                            text="Vaka Sayısı", color_discrete_sequence=["#4b8ee6"],
                        )
                        fig_actions.update_traces(textposition="outside", cliponaxis=False, marker_cornerradius=5)
                        fig_actions.update_layout(
                            showlegend=False, height=280, margin=dict(l=8, r=36, t=12, b=8),
                            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                            xaxis=dict(title="", gridcolor="#eef3f9", tickfont=dict(size=11, color="#5b7290")),
                            yaxis=dict(title="", tickfont=dict(size=11.5, color="#183458")),
                        )
                        st.plotly_chart(apply_plotly_theme(fig_actions), use_container_width=True)

                with ch_row2_r:
                    with st.container(key="sd_card_ch4"):
                        st.markdown('<div class="k360-sim-chart-t">Hasar Tespit Edilen Alt Bileşenler</div><div class="k360-sim-chart-s">Arıza bulgularında öne çıkan mekanik/elektriksel parçalar</div>', unsafe_allow_html=True)
                        part_counts = similar_pool["Hasarlı_Alt_Bileşen"].value_counts().reset_index()
                        part_counts.columns = ["Alt Bileşen", "Vaka Sayısı"]
                        part_counts = part_counts.sort_values("Vaka Sayısı", ascending=True)
                        fig_parts = px.bar(
                            part_counts, x="Vaka Sayısı", y="Alt Bileşen", orientation="h",
                            text="Vaka Sayısı", color_discrete_sequence=["#6b84c9"],
                        )
                        fig_parts.update_traces(textposition="outside", cliponaxis=False, marker_cornerradius=5)
                        fig_parts.update_layout(
                            showlegend=False, height=280, margin=dict(l=8, r=36, t=12, b=8),
                            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                            xaxis=dict(title="", gridcolor="#eef3f9", tickfont=dict(size=11, color="#5b7290")),
                            yaxis=dict(title="", tickfont=dict(size=11.5, color="#183458")),
                        )
                        st.plotly_chart(apply_plotly_theme(fig_parts), use_container_width=True)
            else:
                st.info("Seçilen kapsamda eşleşen geçmiş şikâyet kaydı bulunamadı. Üstteki kapsam seçeneklerinden daha geniş bir havuza geçebilirsiniz.")
        else:
            st.info("Karşılaştırma yapılabilecek geçmiş şikâyet verisi henüz bulunmuyor.")

    # =========================================================================
    # SEKME 7: RAPORLAMA (YALNIZCA BU SEKMİYE GEÇİNCE YÜKLENİR)
    # =========================================================================
    elif active_sd_tab == "rapor":
        _, same_model_df, _, exact_match_df = _load_similarity_pools(cid, curr_model, curr_cause, saved_models)
        render_complaint_reporting_panel(
            d=d,
            user=user,
            exact_match_df=exact_match_df,
            same_model_df=same_model_df,
            key_prefix="detail",
        )