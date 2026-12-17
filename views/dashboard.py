from failure_classifier import (
    annotate_failures,
    FAILURE_GROUPS,
    SUBTYPE_TO_GROUP,
    UNKNOWN_SUBTYPE,
)
import hashlib
import re
from collections import Counter
from datetime import datetime, date
from html import escape
import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from db import complaints, get_complaints_cache_token
from utils import _classify_validity_cached
from model_registry import get_model_numbers, resolve_record_model
from nlp_engine import calculate_nlp_priority, describe_nlp_score
from theme import is_dark_mode, get_theme_tokens, apply_plotly_theme

TR_MONTH_NAMES = {
    1: "Oca", 2: "Şub", 3: "Mar", 4: "Nis", 5: "May", 6: "Haz",
    7: "Tem", 8: "Ağu", 9: "Eyl", 10: "Eki", 11: "Kas", 12: "Ara"
}
get_saved_models = lambda: get_model_numbers()
resolve_model_group = lambda row, saved_models: resolve_record_model(row, saved_models)

_COMPILED_WC_RULES = {
    lbl: re.compile("|".join(pats), re.I)
    for lbl, pats in {
        "rulman": [r"\brulman\w*", r"\bbearing\w*", r"\bball\s*bearing\w*"],
        "gevşeme / ayrılma": [r"\bgevşe\w*", r"\bgevse\w*", r"\bloose\w*", r"\bdetac\w*", r"\bayrıl\w*", r"\bdislodg\w*", r"\bseparat\w*"],
        "lazer markalama": [r"\blaser\s*marking\w*", r"\billegible\b", r"\bfaded\b", r"\bmarkings?\b", r"\bcolor\s*(?:ring|band)\w*", r"\blazer\w*", r"\bişaret\w*\s+silin\w*"],
        "aşınma": [r"\başınma\w*", r"\basinma\w*", r"\bwear\b", r"\bworn\b", r"\bsürtünme\w*", r"\bfriction\b", r"\bscored\b"],
        "korozyon": [r"\bkorozyon\w*", r"\bcorrosion\w*", r"\bcorroded\b", r"\brust\w*", r"\bpaslanma\w*", r"\boksidasyon\w*", r"\bpitting\w*"],
        "pens / uç kilidi": [r"\bpens\w*", r"\bcollet\w*", r"\bchuck\w*", r"\bretainer\w*", r"\block\w*\s+mechanism\b", r"\buç\s+kilit\w*"],
        "aşırı ısınma": [r"\bısınma\w*", r"\bisinma\w*", r"\boverheat\w*", r"\bthermal\w*", r"\btermal\w*", r"\bhot\b", r"\bsıcak\w*", r"\bscorched\b"],
        "kırılma / çatlak": [r"\bkırıl\w*", r"\bkiril\w*", r"\bkırık\w*", r"\bbreak\w*", r"\bbroken\b", r"\bfractur\w*", r"\bçatlak\w*", r"\bcrack\w*", r"\bsnapped\b", r"\bshatter\w*"],
        "hasarlı parça": [r"\bhasar\w*", r"\bdamage\w*", r"\bperforat\w*", r"\bdefective\b"],
        "sıkışma": [r"\bsıkış\w*", r"\bsikis\w*", r"\bseized\b", r"\bstuck\b", r"\bjam\w*"],
        "eğilme / deformasyon": [r"\beğil\w*", r"\begil\w*", r"\bbent\b", r"\bbend\w*", r"\bdeform\w*", r"\bdented\b"],
        "dış tüp / gövde": [r"\bdistal\s*tube\w*", r"\bouter\s*tube\w*", r"\btube\b", r"\bhousing\w*", r"\bcasing\w*", r"\bleg\b", r"\bgövde\w*", r"\btüp\w*"],
        "mil / dişli": [r"\bshaft\w*", r"\bgear\w*", r"\bspindle\w*", r"\brotor\w*", r"\bvane\w*", r"\bimpeller\w*", r"\bmil\b", r"\bdişli\w*"],
        "kesici frez / uç": [r"\bburr?\b", r"\bcutter\w*", r"\bcutting\s*tip\w*", r"\bblade\w*", r"\bfrez\w*", r"\bkesici\s*uç\w*"],
        "montaj / oturma": [r"\bmontaj\w*", r"\binsertion\b", r"\bassembly\b", r"\btakıl\w*", r"\byerleş\w*", r"\bseat\w*", r"\bengage\w*"],
        "tortu / kirlenme": [r"\bdebris\b", r"\bforeign\b", r"\btortu\w*", r"\bkir\w*", r"\bkalıntı\w*", r"\bcontaminat\w*", r"\bresidue\w*"],
        "motor / tork": [r"\bmotor\w*", r"\bpower\b", r"\brpm\b", r"\btork\w*", r"\btorque\w*", r"\bstator\w*", r"\bcoil\w*"],
        "iade edilmedi": [r"\bnot\s+returned\b", r"\bnot\s+received\b", r"\bno\s+evaluation\b", r"\biade\s+edilmedi\b"],
        "şartname içi": [r"\bwithin\s+specification\w*", r"\bmet\s+specification\w*", r"\bmeets\s+specification\w*", r"\bno\s+defect\b", r"\bno\s+fault\b", r"\boperated\s+as\s+intended\b"],
        "titreşim / salgı": [r"\btitreşim\w*", r"\btitresim\w*", r"\bvibrat\w*", r"\bwobbl\w*", r"\brun[- ]?out\b", r"\bsalgı\w*"],
        "anormal ses": [r"\bgürültü\w*", r"\bnoise\b", r"\bnoisy\b", r"\bgrinding\b", r"\bsqueal\w*", r"\brattl\w*", r"\banormal\s+ses\b"],
        "tolerans / ölçü": [r"\btolerans\w*", r"\btolerance\w*", r"\bout\s+of\s+spec\w*", r"\bkalibrasyon\w*", r"\bcalibration\w*", r"\bdimension\w*", r"\bdepth\b", r"\bgap\b"],
        "kablo / konnektör": [r"\bkablo\w*", r"\bcable\w*", r"\bwire\w*", r"\bcord\w*", r"\bkonnektör\w*", r"\bconnector\w*", r"\bshort\s*circuit\b"],
        "sızdırmazlık": [r"\bseal\w*", r"\bo-ring\w*", r"\bleak\w*", r"\bingress\b", r"\bsızdırmaz\w*", r"\bconta\w*"],
        "sterilizasyon / bakım": [r"\bautoclave\w*", r"\bsteriliz\w*", r"\bcleaned\b", r"\blubricat\w*", r"\botoklav\w*", r"\byağlama\w*"],
        "hizalama hatası": [r"\bmisalign\w*", r"\balignment\b", r"\bdisplaced\b", r"\bhiza\w*"],
        "ani durma": [r"\bstalled\b", r"\bstalling\b", r"\bstopped\s+working\b", r"\binoperative\b", r"\bdurma\w*", r"\bçalışmadı\b"],
        "tüp uzatma / ayar": [r"\bextend\w*", r"\bretract\w*", r"\badjustment\s*ring\b", r"\bcollar\b", r"\bdial\b"],
        "neden belirsiz": [r"\bcould\s+not\s+be\s+determined\b", r"\bunable\s+to\s+determine\b", r"\binconclusive\b", r"\bbelirlenemedi\b"],
        "ataşman bağlantısı": [r"\battachment\w*", r"\bfootplate\w*", r"\bhook\w*", r"\bhood\w*"],
    }.items()
}

_COMPILED_COMPLAINT_CATS = [
    (cat_name, re.compile("|".join(patterns), re.I))
    for cat_name, patterns in [
        ("Parça Kırılması / Fiziksel Hasar", [
            r"\bbroke\b", r"\bbroken\b", r"\bbreak\w*", r"\bfractur\w*", r"\bcrack\w*", r"\bbent\b",
            r"\bbend\w*", r"\bperforat\w*", r"\bdamag\w*", r"\bhook\w*", r"\bfoot\w*", r"\bleg\b",
            r"\btip\b", r"\bdeform\w*", r"\bfragment\w*", r"\bdetac\w*", r"\bshear\w*", r"\bshatter\w*",
            r"\bwear\b", r"\bworn\b", r"\bbearing\w*", r"\bkırıl\w*", r"\bkırık\w*", r"\bçatlak\w*",
            r"\beğil\w*", r"\bhasar\w*", r"\bkop\w*", r"\bdelin\w*", r"\başın\w*", r"\brulman\w*"
        ]),
        ("Aşırı Isınma / Sıcaklık Şikâyeti", [
            r"\boverheat\w*", r"\bhot\b", r"\bwarm\w*", r"\bthermal\w*", r"\bheat\w*", r"\bburn\w*",
            r"\bsmoke\w*", r"\bmelt\w*", r"\bısın\w*", r"\bisin\w*", r"\bsıcak\w*", r"\byanık\w*", r"\bduman\w*"
        ]),
        ("Uç Takma Çıkarma / Sıkışma", [
            r"\bstuck\b", r"\bseiz\w*", r"\bjam\w*", r"\block\w*", r"\bcollet\w*", r"\binsert\w*",
            r"\bremov\w*", r"\breleas\w*", r"\bunload\w*", r"\bload\w*", r"\bdifficult\w*\s+to\b",
            r"\bwould\s+not\s+come\s+out\b", r"\bcame\s+out\b", r"\bfell\s+out\b", r"\bdisengag\w*",
            r"\bburr?\b", r"\bsıkış\w*", r"\bsikis\w*", r"\bkilit\w*", r"\bçıkmıyor\w*", r"\btakılmıyor\w*", r"\bpens\w*"
        ]),
        ("Görsel Çevre / Ürün Temizliği", [
            r"\bcorros\w*", r"\bcorrod\w*", r"\brust\w*", r"\bstain\w*", r"\bdiscolor\w*", r"\bpeel\w*",
            r"\bflak\w*", r"\bcoat\w*", r"\bpitt\w*", r"\bleak\w*", r"\bfluid\w*", r"\bseal\w*",
            r"\bdebris\b", r"\bdirty\b", r"\bclean\w*", r"\bsteriliz\w*", r"\bautoclave\w*", r"\bresidue\w*",
            r"\bkorozyon\w*", r"\bpas\w*", r"\bleke\w*", r"\bkaplama\w*", r"\bsızıntı\w*", r"\btemizlik\w*", r"\btortu\w*", r"\bkir\w*"
        ]),
        ("Hatalı Montaj / Zorlama", [
            r"\bmisalign\w*", r"\balign\w*", r"\bassembl\w*", r"\bimproper\w*", r"\bforce\w*", r"\bpry\w*",
            r"\bexcessive\s+pressure\b", r"\buser\s+error\b", r"\bsetup\b", r"\bmontaj\w*", r"\bzorlama\w*",
            r"\bhatalı\s+tak\w*", r"\byanlış\s+kullan\w*"
        ]),
        ("Kapasite / Performans Kaybı", [
            r"\bstop\w*", r"\bnot\s+work\w*", r"\bdid\s+not\s+work\b", r"\bdoes\s+not\s+work\b",
            r"\bfail\w*\s+to\b", r"\bno\s+power\b", r"\blow\s+power\b", r"\bloss\s+of\s+power\b",
            r"\bslow\w*", r"\bspeed\w*", r"\brpm\b", r"\btorque\w*", r"\bintermittent\w*", r"\bstall\w*",
            r"\bhesitat\w*", r"\bnot\s+spin\w*", r"\bnot\s+turn\w*", r"\bnot\s+run\w*", r"\bvibrat\w*",
            r"\bnois\w*", r"\bloud\w*", r"\bçalışma\w*", r"\bdurdu\b", r"\bgüç\b", r"\bdevir\w*",
            r"\bperformans\w*", r"\bkapasite\w*", r"\btitreşim\w*", r"\bses\b", r"\bgürültü\w*"
        ]),
        ("Tasarım / Yapısal Sorun", [
            r"\bcalibrat\w*", r"\btoleran\w*", r"\bout\s+of\s+spec\w*", r"\bdimension\w*", r"\bgauge\w*",
            r"\bdesign\w*", r"\bstructur\w*", r"\bfit\b", r"\bgap\b", r"\bloose\w*", r"\bwobbl\w*",
            r"\btasarım\w*", r"\byapısal\w*", r"\bölçü\w*", r"\btolerans\w*", r"\bkalibrasyon\w*", r"\bgevşe\w*"
        ]),
        ("Yazılım / Konsol", [
            r"\bsoftware\w*", r"\bfirmware\w*", r"\berror\s*code\w*", r"\bdisplay\w*", r"\bscreen\w*",
            r"\bconsole\w*", r"\bsystem\s+error\b", r"\bboot\w*", r"\breboot\w*", r"\bprogram\w*",
            r"\bsensor\w*", r"\bcable\w*", r"\bcord\w*", r"\bpedal\w*", r"\bfootswitch\w*", r"\belectric\w*",
            r"\byazılım\w*", r"\bekran\w*", r"\bkonsol\w*", r"\bhata\s+kodu\w*", r"\bkablo\w*", r"\belektrik\w*"
        ]),
    ]
]


def format_ym_turkish(ym_str: str) -> str:
    try:
        p = str(ym_str).split("-")
        return f"{TR_MONTH_NAMES.get(int(p[1]), p[1])} {int(p[0])}" if len(p) == 2 else str(ym_str)
    except Exception:
        return str(ym_str)


def format_int_tr(val: int) -> str:
    return f"{int(val):,}".replace(",", ".")


def format_pct_tr(val: float, decimals: int = 1) -> str:
    return f"%{val:.{decimals}f}".replace(".", ",")


def render_section_header(title: str, info_title: str, info_text: str):
    st.markdown(
        f'<div class="aligned-section-header"><div class="aligned-section-title">{escape(title)}</div>'
        f'<div class="kpi-info-wrap chart-info-inline"><span class="kpi-info-icon">i</span>'
        f'<div class="kpi-tooltip"><strong>{escape(info_title)}</strong>{info_text}</div></div></div>',
        unsafe_allow_html=True,
    )


def _build_product_priority_figure(
    df_plot: pd.DataFrame,
    target_focus: str = "",
    chart_height: int = 262,
    show_x_title: bool = False,
) -> go.Figure:
    custom_rows = []
    for _, r in df_plot.iterrows():
        nlp_info = describe_nlp_score(r.get("Ortalama_NLP", 0.0))
        custom_rows.append([
            nlp_info["formatted"],
            nlp_info["label"],
            nlp_info["dark_text_hex"],
            format_int_tr(int(r["Vaka_Sayisi"])),
        ])

    fig = go.Figure(go.Bar(
        x=df_plot["Ortalama_Skor"],
        y=df_plot["Ürün Grubu"],
        orientation="h",
        customdata=custom_rows,
        text=[f"{s:.1f} ({format_int_tr(c)})" for s, c in zip(df_plot["Ortalama_Skor"], df_plot["Vaka_Sayisi"])],
        textposition="outside",
        cliponaxis=False,
        marker=dict(
            color=["#1d4ed8" if p == target_focus else "#0284c7" for p in df_plot["Ürün Grubu"]],
            cornerradius=4,
        ),
        hovertemplate=(
            "Ürün: <b>%{y}</b><br>"
            "• Ortalama Öncelik Skoru: <b>%{x:.1f}</b><br>"
            "• Ortalama NLP Skoru: <span style='color:%{customdata[2]};'><b>%{customdata[0]}</b> (%{customdata[1]})</span><br>"
            "• Şikâyet Sayısı: <b>%{customdata[3]}</b>"
            "<extra></extra>"
        ),
    ))
    fig.update_layout(
        height=chart_height,
        margin=dict(l=8, r=32, t=8, b=10 if show_x_title else 8),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        hovermode="y",
        hoverlabel=dict(
            bgcolor="#0f172a",
            bordercolor="#334155",
            font=dict(color="#f8fafc", size=12.5, family="Inter, Segoe UI, sans-serif"),
            align="left",
        ),
        xaxis=dict(
            title="Ortalama Öncelik Skoru (/ 100)" if show_x_title else "",
            range=[0, 124],
            tickvals=[0, 25, 50, 75, 100],
            showgrid=True,
            gridcolor="rgba(148,163,184,0.22)",
            zeroline=False,
        ),
        yaxis=dict(title="", showgrid=False, automargin=True, tickfont=dict(size=12)),
    )
    return apply_plotly_theme(fig)


def render_symptom_conversion_table(summary_tbl: pd.DataFrame, total_complaints: int):
    if summary_tbl.empty:
        st.info("Dönüşüm özeti için veri bulunamadı.")
        return

    tot_str = format_int_tr(total_complaints)

    headers = [
        (
            "Şikâyet Konusu",
            "left",
            "tip-left",
            "Şikâyet Konusu",
            "Müşteri bildirim metninde ifade edilen semptom ve şikâyet ifadelerine göre gruplanan başvuru kategorisidir.",
        ),
        (
            "Başvuru",
            "right",
            "tip-mid",
            "Başvuru Sayısı",
            f"İlgili şikâyet konusunda iletilen toplam müşteri şikâyeti / başvuru sayısıdır (Seçili toplam başvuru: <b>{tot_str}</b>).",
        ),
        (
            "Başvuru Payı",
            "right",
            "tip-mid",
            "Başvuru Payı",
            "İlgili şikâyet konusunun toplam başvuru sayısına oranıdır."
            "<span class='k360-tip-formula'>Başvuru Payı = (İlgili Konunun Başvuru Sayısı / Toplam Başvuru Sayısı) × 100</span>",
        ),
        (
            "Doğrulanan Arıza",
            "right",
            "tip-mid",
            "Doğrulanan Arıza",
            "İlgili şikâyet konusundaki başvurular içinde teknik servis / üretici incelemesiyle ürün kaynaklı gerçek arıza olduğu teyit edilen kayıt sayısıdır.",
        ),
        (
            "Arıza Oranı",
            "right",
            "tip-right",
            "Arıza Oranı",
            "İlgili şikâyet konusunda doğrulanan arızaların o konudaki başvuru sayısına oranıdır."
            "<span class='k360-tip-formula'>Arıza Oranı = (Doğrulanan Arıza / Başvuru Sayısı) × 100</span>",
        ),
        (
            "Ort. Öncelik",
            "right",
            "tip-right",
            "Ortalama Öncelik",
            "İlgili şikâyet konusundaki kayıtların (0–100 ölçeğindeki) ortalama öncelik skorudur."
            "<span class='k360-tip-formula'>Ortalama Öncelik = Konudaki Öncelik Skorları Toplamı / Başvuru Sayısı</span>",
        ),
    ]

    th_cells = []
    for idx, (lbl, align, tip_cls, tip_t, tip_b) in enumerate(headers):
        info_badge = '<span class="k360-th-i">i</span>' if idx > 0 else ""
        th_cells.append(
            f'<th class="align-{align}">'
            f'<div class="k360-tbl-tip-host {tip_cls}">'
            f'<span class="k360-th-lbl">{escape(lbl)}{info_badge}</span>'
            f'<div class="k360-tbl-tooltip"><strong>{escape(tip_t)}</strong>{tip_b}</div>'
            f'</div></th>'
        )

    body_rows = []
    for _, r in summary_tbl.iterrows():
        cat_raw = str(r["_sym_cat"])
        cat_esc = escape(cat_raw)
        cnt = int(r["Sikayet_Sayisi"])
        dog = int(r["Dogrulanan"])
        ort = float(r["Ort_Skor"])
        cnt_str = format_int_tr(cnt)
        dog_str = format_int_tr(dog)
        pay_val = (cnt / total_complaints * 100.0) if total_complaints else 0.0
        ariza_val = (dog / cnt * 100.0) if cnt else 0.0
        pay_str = format_pct_tr(pay_val, 1)
        ariza_str = format_pct_tr(ariza_val, 1)
        ort_str = f"{ort:.1f}"

        tip_cat = (
            f"<strong>{cat_esc}</strong>"
            f"Müşteri bildirim metinlerinden bu semptom grubuna sınıflandırılan kayıt özeti."
        )
        tip_cnt = (
            f"<strong>Başvuru Sayısı — {cat_esc}</strong>"
            f"Bu şikâyet konusunda toplam <b>{cnt_str}</b> başvuru bulunmaktadır "
            f"(Seçili toplam başvuru: <b>{tot_str}</b>)."
        )
        tip_pay = (
            f"<strong>Başvuru Payı — {cat_esc}</strong>"
            f"İlgili şikâyet konusunun toplam başvuru sayısına oranıdır."
            f"<span class='k360-tip-formula'>({cnt_str} / {tot_str}) × 100 = {pay_str}</span>"
        )
        tip_dog = (
            f"<strong>Doğrulanan Arıza — {cat_esc}</strong>"
            f"Bu konudaki <b>{cnt_str}</b> başvurunun <b>{dog_str}</b> adedinde teknik inceleme sonucu arıza doğrulanmıştır."
        )
        tip_ariza = (
            f"<strong>Arıza Oranı — {cat_esc}</strong>"
            f"İlgili şikâyet konusunda doğrulanan arızaların bu konudaki başvuru sayısına oranıdır."
            f"<span class='k360-tip-formula'>({dog_str} / {cnt_str}) × 100 = {ariza_str}</span>"
        )
        tip_ort = (
            f"<strong>Ortalama Öncelik — {cat_esc}</strong>"
            f"Bu şikâyet konusundaki <b>{cnt_str}</b> kaydın ortalama öncelik skorudur."
            f"<span class='k360-tip-formula'>Ortalama Öncelik Skoru: {ort_str} / 100</span>"
        )

        body_rows.append(
            "<tr>"
            f'<td class="align-left col-topic"><div class="k360-tbl-tip-host tip-left"><span class="k360-topic-txt">{cat_esc}</span><div class="k360-tbl-tooltip">{tip_cat}</div></div></td>'
            f'<td class="align-right"><div class="k360-tbl-tip-host tip-mid"><span class="k360-metric-val">{cnt_str}</span><div class="k360-tbl-tooltip">{tip_cnt}</div></div></td>'
            f'<td class="align-right"><div class="k360-tbl-tip-host tip-mid"><span class="k360-metric-val">{pay_str}</span><div class="k360-tbl-tooltip">{tip_pay}</div></div></td>'
            f'<td class="align-right"><div class="k360-tbl-tip-host tip-mid"><span class="k360-metric-val">{dog_str}</span><div class="k360-tbl-tooltip">{tip_dog}</div></div></td>'
            f'<td class="align-right"><div class="k360-tbl-tip-host tip-right"><span class="k360-metric-val">{ariza_str}</span><div class="k360-tbl-tooltip">{tip_ariza}</div></div></td>'
            f'<td class="align-right"><div class="k360-tbl-tip-host tip-right"><span class="k360-metric-val">{ort_str}</span><div class="k360-tbl-tooltip">{tip_ort}</div></div></td>'
            "</tr>"
        )

    colgroup_html = (
        "<colgroup>"
        '<col style="width:28%;">'
        '<col style="width:12.5%;">'
        '<col style="width:14.5%;">'
        '<col style="width:18%;">'
        '<col style="width:13.5%;">'
        '<col style="width:13.5%;">'
        "</colgroup>"
    )
    table_html = (
        '<div class="k360-conv-tbl-wrap">'
        f'<table class="k360-conv-tbl">{colgroup_html}'
        f'<thead><tr>{"".join(th_cells)}</tr></thead>'
        f'<tbody>{"".join(body_rows)}</tbody>'
        "</table></div>"
    )
    st.markdown(table_html, unsafe_allow_html=True)


def localize_date_picker_tr():
    components.html("""<script>
    (function(){
        const doc=window.parent.document;
        if(window.parent.__k360TrDateBound) return;
        window.parent.__k360TrDateBound = true;
        const tr={"Date range":"Tarih Aralığı","Select...":"Seçiniz...","Past Week":"Son 1 Hafta","Past Month":"Son 1 Ay","Past 3 Months":"Son 3 Ay","Past 6 Months":"Son 6 Ay","Past Year":"Son 1 Yıl","Past 2 Years":"Son 2 Yıl","Today":"Bugün","Yesterday":"Dün"};
        function walk(r){if(!r)return;const w=doc.createTreeWalker(r,NodeFilter.SHOW_TEXT,null,false);let n;while((n=w.nextNode())){const t=n.nodeValue.trim();if(tr[t])n.nodeValue=n.nodeValue.replace(t,tr[t]);}}
        new MutationObserver((ms)=>{
            for(const m of ms)for(const a of m.addedNodes)if(a.nodeType===1)walk(a);
        }).observe(doc.body,{childList:true,subtree:true});
        walk(doc.body);
    })();</script>""", height=0, width=0)


def calculate_priority_scores(df_in: pd.DataFrame) -> pd.Series:
    if df_in.empty:
        return pd.Series(dtype=float)
    for c in ["priority_rank", "priority_score", "oncelik_skoru"]:
        if c in df_in.columns:
            s = pd.to_numeric(df_in[c], errors="coerce")
            if s.notna().sum() >= max(1, int(len(df_in) * 0.5)):
                return s.fillna(58.0).clip(0.0, 100.0).round(1)
    kws = (
        "injury", "patient", "surgery", "overheat", "perforated", "broken", "fracture",
        "burn", "spark", "smoke", "acil", "kritik", "hasta", "ameliyat", "yaralanma",
        "kırık", "ısınma", "yanık", "kopma"
    )
    n = len(df_in)
    prios = df_in["priority"].fillna("Orta").astype(str).tolist() if "priority" in df_in.columns else ["Orta"] * n
    urg_col = "urgent_return" if "urgent_return" in df_in.columns else ("urgent" if "urgent" in df_in.columns else None)
    urgs = df_in[urg_col].tolist() if urg_col else [0] * n
    vals = df_in["Şikâyet Doğruluğu"].fillna("").astype(str).tolist() if "Şikâyet Doğruluğu" in df_in.columns else [""] * n
    descs = df_in["description"].fillna("").astype(str).tolist() if "description" in df_in.columns else [""] * n
    fnds = df_in["findings"].fillna("").astype(str).tolist() if "findings" in df_in.columns else [""] * n

    scores = []
    for p_raw, u, v, d_txt, f_txt in zip(prios, urgs, vals, descs, fnds):
        p = p_raw.strip().lower()
        base = (
            86.0 if "kritik" in p else
            (72.0 if ("yüksek" in p or "yuksek" in p or "high" in p) else
             (38.0 if ("düşük" in p or "dusuk" in p or "low" in p) else 56.0))
        )
        if u is True or str(u).strip().lower() in ("1", "true", "evet", "yes"):
            base += 8.0
        base += 6.5 if v == "Şikâyet Doğru" else (-8.0 if v == "Şikâyet Yanlış" else 0.0)
        blob = f"{d_txt} {f_txt}".lower()
        base += min(10.0, sum(1 for k in kws if k in blob) * 2.5)
        scores.append(round(min(100.0, max(0.0, base)), 1))
    return pd.Series(scores, index=df_in.index, dtype=float)


def calculate_nlp_scores(df_in: pd.DataFrame) -> pd.Series:
    """Her şikâyet kaydının NLP skorunu (sentiment_score) veritabanından alır; eksik kayıt varsa NLP motoruyla hesaplar."""
    if df_in.empty:
        return pd.Series(dtype=float)

    if "sentiment_score" in df_in.columns:
        s = pd.to_numeric(df_in["sentiment_score"], errors="coerce")
    else:
        s = pd.Series([np.nan] * len(df_in), index=df_in.index, dtype=float)

    missing_mask = s.isna()
    if missing_mask.any():
        for idx in df_in.index[missing_mask]:
            row = df_in.loc[idx]
            desc_blob = f"{row.get('description') or ''} {row.get('tr_description') or ''}".strip()
            plan_blob = f"{row.get('action_plan') or ''} {row.get('tr_action_plan') or ''}".strip()
            urg_flag = bool(row.get("urgent_return")) if "urgent_return" in df_in.columns else False
            val_lbl = str(row.get("Şikâyet Doğruluğu") or row.get("validity") or "")
            sc, _, _, _ = calculate_nlp_priority(
                desc_blob,
                str(row.get("findings") or ""),
                str(row.get("requested") or ""),
                urg_flag,
                action_plan=plan_blob,
                validity=val_lbl,
            )
            s.loc[idx] = sc

    return s.fillna(0.0).clip(-1.0, 1.0)


def normalize_priority_series(df_in: pd.DataFrame) -> pd.Series:
    if df_in.empty:
        return pd.Series(dtype=str)
    raw_prios = df_in.get("priority", pd.Series(["Orta"] * len(df_in), index=df_in.index)).fillna("Orta").astype(str).str.strip()
    scores = df_in["_priority_score"] if "_priority_score" in df_in.columns else calculate_priority_scores(df_in)
    norm = [
        "Kritik" if ("kritik" in p.lower() or "critical" in p.lower()) else
        ("Yüksek" if ("yüksek" in p.lower() or "yuksek" in p.lower() or "high" in p.lower()) else
         ("Düşük" if ("düşük" in p.lower() or "dusuk" in p.lower() or "low" in p.lower()) else
          ("Orta" if ("orta" in p.lower() or "medium" in p.lower()) else
           ("Kritik" if s >= 80 else ("Yüksek" if s >= 65 else ("Orta" if s >= 45 else "Düşük"))))))
        for p, s in zip(raw_prios, scores)
    ]
    return pd.Series(norm, index=df_in.index, dtype=str)


def _extract_row_wc_tags(df_in: pd.DataFrame) -> list:
    if df_in.empty:
        return []
    s_empty = lambda: pd.Series([""] * len(df_in), index=df_in.index)
    mfr_list = (
        df_in.get("action_plan", s_empty()).fillna("").astype(str) + " " +
        df_in.get("tr_action_plan", s_empty()).fillna("").astype(str) + " " +
        df_in.get("findings", s_empty()).fillna("").astype(str) + " " +
        df_in.get("root_cause", s_empty()).fillna("").astype(str) + " " +
        df_in.get("Alt Arıza Türü", s_empty()).fillna("").astype(str)
    ).tolist()
    rule_items = list(_COMPILED_WC_RULES.items())
    return [tuple(lbl for lbl, rx in rule_items if rx.search(t)) for t in mfr_list]


def build_nlp_wordcloud_items(df_in: pd.DataFrame, max_words: int = 28):
    """Üretici inceleme/servis raporlarından kelime bulutu frekanslarını anlık üretir."""
    if df_in.empty:
        return []
    tag_lists = df_in["_wc_tags"].tolist() if "_wc_tags" in df_in.columns else _extract_row_wc_tags(df_in)
    counter = Counter()
    for tags in tag_lists:
        for t in tags:
            counter[t] += 1
    return counter.most_common(max_words)


def _extract_customer_complaint_text(row) -> str:
    """Üretici inceleme cümlelerini ayıklayarak yalnızca saf müşteri şikâyet metnini döndürür."""
    raw = f"{row.get('tr_description') or ''} {row.get('description') or ''} {row.get('requested') or ''}".strip()
    if not raw or raw == "FDA MAUDE kaydında olay metni belirtilmemiş.":
        return ""
    mfr_markers = (
        "evaluation determined", "device evaluation", "investigation determined",
        "manufacturer narrative", "root cause", "yapılan incelemede", "üretici incelemesi"
    )
    sents = [s for s in re.split(r"(?<=[.!?])\s+", raw) if not any(m in s.lower() for m in mfr_markers)]
    return (" ".join(sents) if sents else raw).strip()


def _classify_complaint_text_only(row) -> str:
    txt = _extract_customer_complaint_text(row)
    if not txt:
        return "__UNCLASSIFIED__"
    for cat_name, rx in _COMPILED_COMPLAINT_CATS:
        if rx.search(txt):
            return cat_name
    return "__UNCLASSIFIED__"


def _assign_complaint_symptom_labels(df_in: pd.DataFrame) -> list:
    if df_in.empty:
        return []
    if "_sym_cat" in df_in.columns:
        return df_in["_sym_cat"].tolist()
    records = df_in.to_dict("records")
    raw_labels = [_classify_complaint_text_only(r) for r in records]
    unclassified_indices = [i for i, lbl in enumerate(raw_labels) if lbl == "__UNCLASSIFIED__"]

    if unclassified_indices:
        stop_words = {
            "the", "and", "for", "that", "with", "was", "were", "this", "from", "have", "has", "had", "not", "are",
            "but", "reported", "device", "unit", "during", "procedure", "surgery", "patient", "impact", "event",
            "initiated", "request", "repair", "return", "returned", "product", "based", "reason", "notified",
            "there", "no", "on", "in", "to", "of", "a", "an", "is", "it", "as", "at", "by", "or", "be", "into",
            "bir", "ve", "ile", "için", "bu", "de", "da", "olarak", "olan", "çok", "daha", "gibi", "kadar",
            "ürün", "cihaz", "şikayet", "şikâyet", "arıza", "sorun", "hata", "bildirimi", "tarafından", "esnasında"
        }
        row_tokens = {}
        phrase_counter = Counter()
        generic_cats = {"", "ürün kalitesi", "urun kalitesi", "diğer", "diger", "genel", "belirtilmemiş", "none", "nan"}

        for idx in unclassified_indices:
            row = df_in.iloc[idx]
            raw_cat = str(row.get("category") or "").strip()
            if raw_cat and raw_cat.lower() not in generic_cats:
                raw_labels[idx] = raw_cat
                continue
            txt = _extract_customer_complaint_text(row).lower()
            words = [w for w in re.findall(r"[a-zçğıöşü]{4,}", txt) if w not in stop_words]
            if not words:
                raw_labels[idx] = "Diğer Bildirimler"
                continue
            bigrams = [f"{words[j]} {words[j + 1]}" for j in range(len(words) - 1)]
            candidates = set(bigrams + words[:6])
            row_tokens[idx] = (bigrams, words)
            for cand in candidates:
                phrase_counter[cand] += 1

        for idx, (bigrams, words) in row_tokens.items():
            best_phrase, best_cnt = None, 1
            for bg in bigrams:
                if phrase_counter[bg] > best_cnt:
                    best_phrase, best_cnt = bg, phrase_counter[bg]
            if not best_phrase:
                for w in words:
                    if phrase_counter[w] > best_cnt:
                        best_phrase, best_cnt = w, phrase_counter[w]
            if best_phrase and best_cnt >= 2:
                raw_labels[idx] = f"{best_phrase.title()} Şikâyeti" if len(best_phrase.split()) == 1 else best_phrase.title()
            else:
                raw_labels[idx] = "Diğer Bildirimler"

    return raw_labels


def build_category_distribution_df(df_in: pd.DataFrame) -> pd.DataFrame:
    if df_in.empty:
        return pd.DataFrame(columns=["Kategori", "Adet"])

    raw_labels = _assign_complaint_symptom_labels(df_in)
    cat_counts = pd.Series(raw_labels).value_counts().reset_index()
    cat_counts.columns = ["Kategori", "Adet"]
    if len(cat_counts) > 9:
        top8 = cat_counts.iloc[:8].copy()
        other_sum = int(cat_counts.iloc[8:]["Adet"].sum())
        if "Diğer Bildirimler" in top8["Kategori"].values:
            top8.loc[top8["Kategori"] == "Diğer Bildirimler", "Adet"] += other_sum
            cat_counts = top8.sort_values("Adet", ascending=False).reset_index(drop=True)
        else:
            cat_counts = pd.concat([top8, pd.DataFrame([{"Kategori": "Diğer Bildirimler", "Adet": other_sum}])], ignore_index=True)
    return cat_counts.reset_index(drop=True)


def _get_category_svg_icon(cat_name: str) -> str:
    c = cat_name.lower()
    if any(k in c for k in ["kırıl", "fiziksel", "hasar", "rulman"]):
        return '<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor"><path d="M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l2.03-1.58a.49.49 0 0 0 .12-.61l-1.92-3.32a.49.49 0 0 0-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54a.48.48 0 0 0-.48-.41h-3.84a.48.48 0 0 0-.48.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96a.49.49 0 0 0-.59.22L2.74 8.87a.48.48 0 0 0 .12.61l2.03 1.58c-.05.3-.07.62-.07.94s.02.64.07.94l-2.03 1.58a.49.49 0 0 0-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.48-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32a.49.49 0 0 0-.12-.61l-2.03-1.58zM12 15.6A3.6 3.6 0 1 1 12 8.4a3.6 3.6 0 0 1 0 7.2z"/></svg>'
    if any(k in c for k in ["ısın", "sıcak", "termal"]):
        return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/><circle cx="11.5" cy="17.5" r="1.8" fill="currentColor"/></svg>'
    if any(k in c for k in ["uç", "takma", "sıkış", "pens", "kilit"]):
        return '<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor"><path d="M20.5 11H19V7c0-1.1-.9-2-2-2h-4V3.5a2.5 2.5 0 0 0-5 0V5H4c-1.1 0-1.99.9-1.99 2v3.8H3.5c1.49 0 2.7 1.21 2.7 2.7s-1.21 2.7-2.7 2.7H2V20c0 1.1.9 2 2 2h3.8v-1.5c0-1.49 1.21-2.7 2.7-2.7 1.49 0 2.7 1.21 2.7 2.7V22H17c1.1 0 2-.9 2-2v-4h1.5a2.5 2.5 0 0 0 0-5z"/></svg>'
    if any(k in c for k in ["görsel", "temiz", "çevre", "korozyon", "yüzey"]):
        return '<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2L14.8 9.2L22 12L14.8 14.8L12 22L9.2 14.8L2 12L9.2 9.2L12 2Z"/></svg>'
    if any(k in c for k in ["montaj", "zorlama", "bakım", "servis"]):
        return '<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor"><path d="M22.7 19l-9.1-9.1c.9-2.3.4-5-1.5-6.9-2-2-5-2.4-7.4-1.3L9 6 6 9 1.6 4.7C.4 7.1.9 10.1 2.9 12.1c1.9 1.9 4.6 2.4 6.9 1.5l9.1 9.1c.4.4 1 .4 1.4 0l2.3-2.3c.5-.4.5-1.1.1-1.4z"/></svg>'
    if any(k in c for k in ["kapasite", "performans", "güç", "devir", "çalışma"]):
        return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 15l3.5-3.5"/><path d="M20.3 18A9 9 0 1 0 3.7 18Z"/></svg>'
    if any(k in c for k in ["tasarım", "yapısal", "ölçü", "tolerans"]):
        return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.3 7 12 12 20.7 7"/><line x1="12" y1="22" x2="12" y2="12"/></svg>'
    if any(k in c for k in ["yazılım", "ekran", "konsol", "elektrik", "kablo"]):
        return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="3" y="4" width="18" height="12" rx="2"/><line x1="2" y1="20" x2="22" y2="20"/></svg>'
    return '<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor"><circle cx="6" cy="12" r="2.2"/><circle cx="12" cy="12" r="2.2"/><circle cx="18" cy="12" r="2.2"/></svg>'


def render_bento_treemap(cat_df: pd.DataFrame):
    if cat_df.empty:
        st.info("Kategori verisi bulunamadı.")
        return

    total = max(1, int(cat_df["Adet"].sum()))
    items = []
    for _, r in cat_df.head(9).iterrows():
        cnt = int(r["Adet"])
        pct = (cnt / total) * 100.0
        items.append({
            "label": str(r["Kategori"]),
            "cnt": cnt,
            "cnt_str": format_int_tr(cnt),
            "pct_str": format_pct_tr(pct, 1),
            "icon": _get_category_svg_icon(str(r["Kategori"]))
        })

    themes = [
        "linear-gradient(145deg, #2563eb 0%, #1d4ed8 100%)",
        "linear-gradient(145deg, #0ea5e9 0%, #0284c7 100%)",
        "linear-gradient(145deg, #6366f1 0%, #4338ca 100%)",
        "linear-gradient(145deg, #14b8a6 0%, #0d9488 100%)",
        "linear-gradient(145deg, #8b5cf6 0%, #6d28d9 100%)",
        "linear-gradient(145deg, #f59e0b 0%, #d97706 100%)",
        "linear-gradient(145deg, #ec4899 0%, #db2777 100%)",
        "linear-gradient(145deg, #22c55e 0%, #16a34a 100%)",
        "linear-gradient(145deg, #64748b 0%, #475569 100%)",
    ]

    def card_html(idx, size_cls="md", tip_pos="top"):
        if idx >= len(items):
            return ""
        it = items[idx]
        bg = themes[idx % len(themes)]
        lbl_esc = escape(it["label"])
        return (
            f'<div class="bento-card bento-{size_cls} bento-idx-{idx} tip-{tip_pos}">'
            f'<div class="bento-card-bg" style="background:{bg};">'
            f'<div class="bento-wave"></div>'
            f'<div class="bento-icon">{it["icon"]}</div>'
            f'</div>'
            f'<div class="bento-top">'
            f'<span class="bento-title">{lbl_esc}</span>'
            f'<span class="bento-badge">{it["pct_str"]}</span>'
            f'</div>'
            f'<div class="bento-num">{it["cnt_str"]}</div>'
            f'<div class="bento-hover-tooltip">'
            f'<strong>{lbl_esc}</strong>'
            f'<div>Şikâyet Sayısı: <b>{it["cnt_str"]}</b></div>'
            f'<div>Oran: <b>{it["pct_str"]}</b></div>'
            f'</div>'
            f'</div>'
        )

    n = len(items)
    if n == 1:
        st.markdown(f'<div class="bento-treemap-wrap" style="grid-template-columns:1fr;">{card_html(0, "xl", "bottom")}</div>', unsafe_allow_html=True)
        return
    if n <= 3:
        col_l = card_html(0, "xl", "bottom")
        col_r = "".join(card_html(i, "lg", "bottom" if i == 1 else "top") for i in range(1, n))
        st.markdown(f'<div class="bento-treemap-wrap" style="grid-template-columns:1.2fr 1fr;"><div class="bento-col">{col_l}</div><div class="bento-col">{col_r}</div></div>', unsafe_allow_html=True)
        return

    col_left = card_html(0, "xl", "bottom")
    col_mid = f'{card_html(1, "lg", "bottom")}{card_html(2, "lg", "top")}'

    right_parts = [card_html(3, "md", "bottom")]
    if n >= 5:
        right_parts.append(card_html(4, "sm", "bottom" if n > 6 else "top"))

    rem = list(range(5, n))
    if len(rem) == 1:
        right_parts.append(card_html(rem[0], "sm", "top"))
    elif len(rem) == 2:
        right_parts.append(f'<div class="bento-subrow">{card_html(rem[0], "xs", "top")}{card_html(rem[1], "xs", "top")}</div>')
    elif len(rem) == 3:
        right_parts.append(f'<div class="bento-subrow">{card_html(rem[0], "xs", "top")}{card_html(rem[1], "xs", "top")}</div>')
        right_parts.append(card_html(rem[2], "xs-wide", "top"))
    elif len(rem) >= 4:
        right_parts.append(f'<div class="bento-subrow">{card_html(rem[0], "xs", "top")}{card_html(rem[1], "xs", "top")}</div>')
        right_parts.append(f'<div class="bento-subrow">{card_html(rem[2], "xs", "top")}{card_html(rem[3], "xs", "top")}</div>')

    col_right = "".join(right_parts)
    st.markdown(
        f'<div class="bento-treemap-wrap">'
        f'<div class="bento-col bento-col-left">{col_left}</div>'
        f'<div class="bento-col bento-col-mid">{col_mid}</div>'
        f'<div class="bento-col bento-col-right">{col_right}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def _inject_dashboard_css():
    st.markdown("""<style>
        .k360-dash-marker { display: none; }
        [data-testid="stHeaderActionElements"] { display: none !important; }

        /* Üst Başlık */
        .dash-page-header {
            display: flex;
            align-items: center;
            gap: 15px;
            margin: 0 0 14px 0;
            padding: 2px 0 4px 0;
        }
        .dash-header-badge {
            width: 52px;
            height: 52px;
            flex: 0 0 52px;
            border-radius: 14px;
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
            box-shadow: 0 8px 20px rgba(37, 99, 235, 0.24), inset 0 1px 1px rgba(255, 255, 255, 0.28);
            display: flex;
            align-items: center;
            justify-content: center;
            color: #ffffff;
        }
        .dash-header-badge svg { width: 28px; height: 28px; }
        .dash-header-title {
            font-size: 1.9rem !important;
            font-weight: 800 !important;
            color: #0b2447 !important;
            letter-spacing: -0.55px !important;
            line-height: 1.12 !important;
            margin: 0 !important;
            padding: 0 !important;
        }
        .dash-header-sub {
            font-size: 0.92rem !important;
            font-weight: 500 !important;
            color: #5a7194 !important;
            margin: 3px 0 0 0 !important;
        }

        /* Hızlı (Lazy) Alt Çizgili Sekme Barı — Sadece Aktif Sekme Çalışır */
        .st-key-k360_dash_tab_bar {
            border-bottom: 1px solid rgba(100, 116, 139, 0.22) !important;
            margin-bottom: 14px !important;
            padding-bottom: 0 !important;
            overflow: visible !important;
        }
        .st-key-k360_dash_tab_bar [data-testid="stHorizontalBlock"] {
            flex-wrap: nowrap !important;
            align-items: center !important;
            gap: 20px !important;
            width: fit-content !important;
        }
        .st-key-k360_dash_tab_bar [data-testid="stColumn"],
        .st-key-k360_dash_tab_bar [data-testid="column"] {
            flex: 0 0 auto !important;
            width: auto !important;
            min-width: auto !important;
        }
        .st-key-k360_dash_tab_bar button {
            background: transparent !important;
            border: none !important;
            border-bottom: 3px solid transparent !important;
            border-radius: 0 !important;
            padding: 8px 2px 10px 2px !important;
            min-height: 0 !important;
            box-shadow: none !important;
            white-space: nowrap !important;
            transition: color 0.15s ease, border-color 0.15s ease !important;
        }
        .st-key-k360_dash_tab_bar button[kind="secondary"] p {
            font-size: 0.96rem !important;
            font-weight: 600 !important;
            color: #334155 !important;
            margin: 0 !important;
        }
        .st-key-k360_dash_tab_bar button[kind="secondary"]:hover p {
            color: #0284c7 !important;
        }
        .st-key-k360_dash_tab_bar button[kind="primary"] {
            border-bottom: 3px solid #0284c7 !important;
        }
        .st-key-k360_dash_tab_bar button[kind="primary"] p {
            font-size: 0.96rem !important;
            font-weight: 700 !important;
            color: #0284c7 !important;
            margin: 0 !important;
        }
        .k360-dash-tab-info-inline {
            display: inline-flex;
            align-items: center;
            padding-bottom: 3px;
        }
        .k360-dash-tab-info-inline .kpi-tooltip {
            left: 0;
            right: auto;
            width: min(340px, 84vw);
            top: 28px;
        }

        /* Filtre Kartı */
        .st-key-dash_filter_card_sikayet,
        .st-key-dash_filter_card_ariza {
            background: #ffffff !important;
            border: 1px solid #dbe7f7 !important;
            border-radius: 18px !important;
            padding: 18px 22px 18px 22px !important;
            box-shadow: 0 10px 28px rgba(15, 52, 108, 0.055) !important;
            margin-bottom: 16px !important;
            overflow: visible !important;
        }
        .dash-fld-lbl {
            display: inline-flex;
            align-items: center;
            gap: 7px;
            font-size: 13.5px;
            font-weight: 700;
            color: #0f294d;
            margin-bottom: 6px;
            line-height: 1.2;
        }
        .dash-fld-lbl svg { width: 16px; height: 16px; flex: 0 0 16px; color: #2563eb; }
        .st-key-dash_filter_card_sikayet [data-testid="stSelectbox"] [data-baseweb="select"] > div,
        .st-key-dash_filter_card_ariza [data-testid="stSelectbox"] [data-baseweb="select"] > div,
        .st-key-dash_filter_card_sikayet [data-testid="stDateInput"] [data-baseweb="input"],
        .st-key-dash_filter_card_ariza [data-testid="stDateInput"] [data-baseweb="input"] {
            background-color: #f3f7fd !important;
            border: 1px solid #dce6f5 !important;
            border-radius: 10px !important;
            min-height: 42px !important;
            box-shadow: none !important;
            transition: border-color 0.16s ease, box-shadow 0.16s ease !important;
        }
        .st-key-dash_filter_card_sikayet [data-testid="stSelectbox"] [data-baseweb="select"] > div:focus-within,
        .st-key-dash_filter_card_ariza [data-testid="stSelectbox"] [data-baseweb="select"] > div:focus-within,
        .st-key-dash_filter_card_sikayet [data-testid="stDateInput"] [data-baseweb="input"]:focus-within,
        .st-key-dash_filter_card_ariza [data-testid="stDateInput"] [data-baseweb="input"]:focus-within {
            border-color: #2563eb !important;
            background-color: #f9fbff !important;
            box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.11) !important;
        }
        .st-key-dash_filter_card_sikayet [data-testid="stSelectbox"] [data-baseweb="select"] span,
        .st-key-dash_filter_card_sikayet [data-testid="stSelectbox"] [data-baseweb="select"] div,
        .st-key-dash_filter_card_ariza [data-testid="stSelectbox"] [data-baseweb="select"] span,
        .st-key-dash_filter_card_ariza [data-testid="stSelectbox"] [data-baseweb="select"] div,
        .st-key-dash_filter_card_sikayet [data-testid="stDateInput"] input,
        .st-key-dash_filter_card_ariza [data-testid="stDateInput"] input {
            color: #0f294d !important;
            font-size: 13.5px !important;
            font-weight: 600 !important;
        }
        .st-key-dash_filter_card_sikayet [data-testid="stDateInput"] [data-baseweb="base-input"],
        .st-key-dash_filter_card_ariza [data-testid="stDateInput"] [data-baseweb="base-input"] {
            background: transparent !important;
            border: 0 !important;
        }

        /* KPI Kartları */
        .kpi-card {
            position: relative;
            background: #ffffff !important;
            border: 1px solid #dbe7f7;
            border-radius: 15px;
            padding: 15px 14px 14px 14px;
            text-align: center;
            box-shadow: 0 8px 24px rgba(15, 52, 108, 0.055);
            min-height: 112px;
            height: 100%;
            display: flex;
            flex-direction: column;
            justify-content: center;
            box-sizing: border-box;
        }
        .kpi-card.accent-blue { border-top: 3.5px solid #0284c7; }
        .kpi-card.accent-indigo { border-top: 3.5px solid #4f46e5; }
        .kpi-card.accent-orange { border-top: 3.5px solid #ea580c; }
        .kpi-card.accent-red { border-top: 3.5px solid #dc2626; }
        .kpi-card.accent-green { border-top: 3.5px solid #16a34a; }
        .kpi-card.accent-teal { border-top: 3.5px solid #0d9488; }
        .kpi-title {
            font-size: 11.5px;
            font-weight: 700;
            color: #64748b;
            margin-bottom: 5px;
            text-transform: uppercase;
            letter-spacing: 0.02em;
            padding: 0 18px;
        }
        .kpi-value {
            font-size: 24px;
            font-weight: 800;
            color: #0b2447;
            margin-bottom: 3px;
            line-height: 1.15;
        }
        .kpi-value-text {
            font-size: 15px;
            font-weight: 800;
            color: #0b2447;
            margin-bottom: 3px;
            line-height: 1.25;
        }

        /* Grafik ve Tablo Kartları */
        [class*="st-key-dash_chart_"] {
            background: #ffffff !important;
            border: 1px solid #dbe7f7 !important;
            border-radius: 18px !important;
            padding: 16px 18px 14px 18px !important;
            box-shadow: 0 10px 28px rgba(15, 52, 108, 0.055) !important;
            margin-bottom: 14px !important;
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
            box-sizing: border-box !important;
            overflow: visible !important;
        }
        [class*="st-key-dash_chart_"] [data-testid="stMarkdownContainer"] {
            width: 100% !important;
            max-width: 100% !important;
            min-width: 0 !important;
            box-sizing: border-box !important;
        }
        [class*="st-key-dash_chart_"] [data-testid="stDataFrame"] {
            --gdg-bg-header: #e8f1fd !important;
            --gdg-text-header: #0d264a !important;
            --gdg-bg-cell: #ffffff !important;
            --gdg-bg-cell-medium: #f8fbff !important;
            --gdg-border-color: #e7eff9 !important;
            border: 1px solid #dfeaf8 !important;
            border-radius: 12px !important;
            overflow: hidden !important;
        }
        .kpi-sub { font-size: 12px; font-weight: 600; color: #475569; }
        .text-green { color: #16a34a !important; }
        .text-red { color: #dc2626 !important; }
        .text-blue { color: #0284c7 !important; }
        .text-orange { color: #ea580c !important; }
        .text-teal { color: #0d9488 !important; }
        .text-indigo { color: #4f46e5 !important; }

        /* Bilgi İkonu ve Hover Kutusu */
        .kpi-info-wrap { position: absolute; top: 9px; right: 10px; z-index: 50; }
        .kpi-info-wrap.chart-info-inline { position: relative; top: 0; right: 0; flex-shrink: 0; }
        .kpi-info-icon {
            width: 20px; height: 20px; border-radius: 50%;
            background: rgba(2, 132, 199, 0.10);
            border: 1px solid rgba(2, 132, 199, 0.36);
            color: #0284c7; font-size: 12px; font-weight: 700;
            font-family: Georgia, serif;
            display: inline-flex; align-items: center; justify-content: center;
            cursor: pointer; transition: all 0.18s ease;
        }
        .kpi-info-wrap:hover .kpi-info-icon { background: #0284c7; color: #fff; border-color: #0369a1; transform: scale(1.06); }
        .kpi-tooltip {
            visibility: hidden; opacity: 0; width: 265px;
            background-color: #0f172a; color: #f8fafc; text-align: left;
            border-radius: 10px; padding: 10px 13px;
            position: absolute; top: 27px; right: 0; z-index: 99999;
            font-size: 12px; font-weight: 400; line-height: 1.48;
            box-shadow: 0 12px 28px rgba(15, 23, 42, 0.32);
            border: 1px solid rgba(148, 163, 184, 0.28);
            transition: opacity 0.18s ease, visibility 0.18s ease;
            pointer-events: none;
        }
        .kpi-tooltip strong { color: #38bdf8; display: block; margin-bottom: 4px; font-size: 12.5px; }
        .kpi-info-wrap:hover .kpi-tooltip { visibility: visible; opacity: 1; }
        .kpi-card.kpi-first .kpi-tooltip { right: -75px; }

        /* Şikâyet Konularının Arızaya Dönüşüm Özeti Tablosu */
        .k360-conv-tbl-wrap {
            width: 100%;
            max-width: 100%;
            box-sizing: border-box;
            border: 1px solid #dfeaf8;
            border-radius: 12px;
            background: #ffffff;
            overflow: visible;
            position: relative;
        }
        .k360-conv-tbl {
            width: 100%;
            max-width: 100%;
            box-sizing: border-box;
            border-collapse: separate;
            border-spacing: 0;
            font-family: 'Inter', system-ui, -apple-system, sans-serif;
            font-size: clamp(11px, 0.78vw, 12.3px);
            color: #0f294d;
            table-layout: fixed;
        }
        .k360-conv-tbl thead th {
            background: #e8f1fd;
            color: #0d264a;
            font-weight: 750;
            font-size: clamp(10.4px, 0.73vw, 11.5px);
            padding: 7px 6px;
            border-bottom: 1px solid #d5e4f7;
            white-space: normal;
            overflow-wrap: break-word;
            line-height: 1.18;
            vertical-align: middle;
            user-select: none;
        }
        .k360-conv-tbl thead th:first-child { border-top-left-radius: 11px; padding-left: 10px; }
        .k360-conv-tbl thead th:last-child { border-top-right-radius: 11px; padding-right: 10px; }
        .k360-conv-tbl tbody td {
            padding: 6.5px 6px;
            border-bottom: 1px solid #ebf2fa;
            background: #ffffff;
            line-height: 1.28;
            font-variant-numeric: tabular-nums;
            transition: background-color 0.14s ease;
            overflow: visible;
        }
        .k360-conv-tbl tbody td:first-child { padding-left: 10px; }
        .k360-conv-tbl tbody td:last-child { padding-right: 10px; }
        .k360-conv-tbl tbody tr:nth-child(even) td { background: #fbfdff; }
        .k360-conv-tbl tbody tr:hover td { background: #f0f7ff; }
        .k360-conv-tbl tbody tr:last-child td { border-bottom: none; }
        .k360-conv-tbl tbody tr:last-child td:first-child { border-bottom-left-radius: 11px; }
        .k360-conv-tbl tbody tr:last-child td:last-child { border-bottom-right-radius: 11px; }
        .k360-conv-tbl .align-left { text-align: left; }
        .k360-conv-tbl .align-right { text-align: right; white-space: nowrap; }
        .k360-conv-tbl .col-topic { min-width: 0; }
        .k360-topic-txt {
            display: block;
            font-weight: 600;
            color: #162f54;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            max-width: 100%;
        }
        .k360-metric-val {
            font-weight: 650;
            color: #0f294d;
            border-bottom: 1px dotted rgba(37, 99, 235, 0.32);
            padding-bottom: 1px;
            cursor: help;
        }
        .k360-th-lbl { display: inline; line-height: 1.24; cursor: help; max-width: 100%; }
        .k360-th-i {
            width: 14px; height: 14px; border-radius: 50%;
            background: rgba(2, 132, 199, 0.14);
            border: 1px solid rgba(2, 132, 199, 0.38);
            color: #0284c7; font-size: 9.5px; font-weight: 800; font-family: Georgia, serif;
            display: inline-flex; align-items: center; justify-content: center;
            vertical-align: middle; margin-left: 3px; flex-shrink: 0;
        }
        .k360-tbl-tip-host { position: relative; display: inline-block; max-width: 100%; }
        .k360-conv-tbl .col-topic .k360-tbl-tip-host { display: block; }
        .k360-tbl-tooltip {
            visibility: hidden; opacity: 0; width: 285px; white-space: normal;
            background: #0f172a; color: #f8fafc; text-align: left;
            border-radius: 10px; padding: 10px 13px;
            position: absolute; bottom: calc(100% + 8px); z-index: 99999;
            font-size: 11.8px; font-weight: 400; line-height: 1.48;
            box-shadow: 0 14px 30px rgba(15, 23, 42, 0.34);
            border: 1px solid rgba(148, 163, 184, 0.30);
            pointer-events: none; transition: opacity 0.15s ease, visibility 0.15s ease;
        }
        .k360-tbl-tooltip strong { color: #38bdf8; display: block; margin-bottom: 4px; font-size: 12.2px; font-weight: 750; }
        .k360-tip-formula {
            display: block; margin-top: 6px; padding: 5px 8px; border-radius: 7px;
            background: rgba(30, 41, 59, 0.92); border: 1px solid rgba(56, 189, 248, 0.28);
            color: #e0f2fe; font-family: 'Consolas', 'Segoe UI', monospace;
            font-size: 11.2px; font-weight: 700; line-height: 1.38;
        }
        .k360-tbl-tip-host.tip-left .k360-tbl-tooltip { left: 0; right: auto; }
        .k360-tbl-tip-host.tip-mid .k360-tbl-tooltip { left: 50%; transform: translateX(-50%); }
        .k360-tbl-tip-host.tip-right .k360-tbl-tooltip { right: 0; left: auto; }
        .k360-tbl-tip-host:hover .k360-tbl-tooltip { visibility: visible; opacity: 1; }
        .k360-tbl-tip-host:hover .k360-th-i { background: #0284c7; color: #ffffff; border-color: #0369a1; }

        .aligned-section-header {
            display: flex; align-items: center; justify-content: space-between;
            gap: 8px; margin: 0 0 6px 0; min-height: 26px;
        }
        .aligned-section-title { font-size: 0.98rem; font-weight: 700; color: var(--text-color); margin: 0; line-height: 1.3; }

        /* Kelime Bulutu Kutusu */
        .wordcloud-box {
            background: linear-gradient(180deg, #f8fbff 0%, #f2f7fe 100%);
            border: 1px solid #dce8f7;
            border-radius: 12px;
            padding: 11px 12px;
            height: 278px;
            box-sizing: border-box;
            display: flex; flex-wrap: wrap;
            align-items: center; justify-content: center; align-content: center;
            gap: 6px 8px; text-align: center; line-height: 1.18; overflow-y: auto;
        }
        .wc-chip {
            display: inline-flex; align-items: baseline; gap: 4px;
            background: #ffffff; border: 1px solid #d8e5f5; border-radius: 999px;
            padding: 3.5px 10px; font-family: 'Inter', system-ui, sans-serif;
            box-shadow: 0 1px 4px rgba(15, 38, 74, 0.035);
            transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
            cursor: default; user-select: none;
        }
        .wc-chip:hover { transform: translateY(-1.5px); border-color: #93c5fd; box-shadow: 0 4px 10px rgba(37, 99, 235, 0.10); }
        .wc-cnt { font-size: 10px; font-weight: 700; opacity: 0.82; }

        /* Bento-Treemap Tasarımı */
        .bento-treemap-wrap {
            display: grid;
            grid-template-columns: 1.30fr 1.18fr 1.25fr;
            gap: 6px;
            height: 278px;
            max-height: 278px;
            width: 100%;
            box-sizing: border-box;
            font-family: 'Inter', system-ui, sans-serif;
            user-select: none;
        }
        .bento-col { display: flex; flex-direction: column; gap: 6px; min-width: 0; height: 100%; max-height: 100%; box-sizing: border-box; }
        .bento-col-left > .bento-card { flex: 1 1 0%; }
        .bento-col-mid > .bento-idx-1 { flex: 1.22 1 0%; }
        .bento-col-mid > .bento-idx-2 { flex: 1 1 0%; }
        .bento-col-right > .bento-idx-3 { flex: 1.15 1 0%; }
        .bento-col-right > .bento-idx-4 { flex: 0.90 1 0%; }
        .bento-subrow { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; flex: 0.92 1 0%; min-height: 0; min-width: 0; }
        .bento-xs-wide { flex: 0.85 1 0% !important; }
        .bento-card {
            position: relative; border-radius: 9px; padding: 8px 10px; color: #ffffff;
            overflow: visible; display: flex; flex-direction: column; justify-content: space-between;
            box-shadow: 0 3px 10px rgba(15, 23, 42, 0.12);
            transition: transform 0.16s ease, box-shadow 0.16s ease;
            min-height: 0; min-width: 0; box-sizing: border-box; cursor: pointer;
        }
        .bento-card:hover { transform: translateY(-1.5px); box-shadow: 0 6px 16px rgba(15, 23, 42, 0.24); z-index: 60; }
        .bento-card-bg { position: absolute; inset: 0; border-radius: inherit; overflow: hidden; pointer-events: none; z-index: 0; }
        .bento-wave {
            position: absolute; right: -28%; bottom: -38%; width: 95%; height: 85%;
            background: radial-gradient(circle at center, rgba(255,255,255,0.14) 0%, rgba(255,255,255,0.04) 55%, transparent 70%);
            border-radius: 50%;
        }
        .bento-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 4px; position: relative; z-index: 2; min-width: 0; }
        .bento-title {
            font-weight: 700; line-height: 1.16; letter-spacing: -0.01em; color: #ffffff;
            overflow-wrap: break-word; display: -webkit-box; -webkit-line-clamp: 2;
            -webkit-box-orient: vertical; overflow: hidden; text-overflow: ellipsis; min-width: 0;
        }
        .bento-badge {
            background: rgba(15, 23, 42, 0.28); backdrop-filter: blur(4px);
            padding: 2px 5.5px; border-radius: 999px; font-weight: 700; font-size: 9px;
            color: #ffffff; white-space: nowrap; flex-shrink: 0;
        }
        .bento-num { font-weight: 800; color: #ffffff; letter-spacing: -0.02em; line-height: 1.05; position: relative; z-index: 2; white-space: nowrap; }
        .bento-icon { position: absolute; right: 6px; bottom: 4px; color: rgba(255, 255, 255, 0.22); pointer-events: none; z-index: 1; display: flex; align-items: center; justify-content: center; }
        .bento-icon svg { width: 100%; height: 100%; }
        .bento-idx-0 { justify-content: flex-start; }
        .bento-idx-0 .bento-icon { left: 12px; right: auto; bottom: 10px; width: 56px; height: 56px; }
        .bento-xl .bento-title { font-size: 12.5px; -webkit-line-clamp: 3; }
        .bento-xl .bento-num { font-size: 21px; margin-top: 6px; }
        .bento-lg { justify-content: flex-start; }
        .bento-lg .bento-title { font-size: 11px; -webkit-line-clamp: 2; }
        .bento-lg .bento-num { font-size: 17.5px; margin-top: 4px; }
        .bento-lg .bento-icon { width: 38px; height: 38px; }
        .bento-md .bento-title { font-size: 10px; }
        .bento-md .bento-num { font-size: 15px; }
        .bento-md .bento-icon { width: 26px; height: 26px; }
        .bento-sm { padding: 5px 8px; }
        .bento-sm .bento-title { font-size: 9.2px; -webkit-line-clamp: 2; }
        .bento-sm .bento-num { font-size: 13px; }
        .bento-sm .bento-badge { font-size: 8px; padding: 1px 4.5px; }
        .bento-sm .bento-icon { width: 18px; height: 18px; right: 5px; bottom: 3px; }
        .bento-xs, .bento-xs-wide { padding: 4px 6px; border-radius: 7px; }
        .bento-xs .bento-title, .bento-xs-wide .bento-title { font-size: 8.3px; line-height: 1.12; -webkit-line-clamp: 2; }
        .bento-xs .bento-num, .bento-xs-wide .bento-num { font-size: 11.5px; }
        .bento-xs .bento-badge, .bento-xs-wide .bento-badge { font-size: 7.5px; padding: 1px 4px; }
        .bento-xs .bento-icon, .bento-xs-wide .bento-icon { width: 14px; height: 14px; right: 4px; bottom: 3px; }
        .bento-hover-tooltip {
            visibility: hidden; opacity: 0; position: absolute; left: 50%; transform: translateX(-50%);
            background: rgba(15, 23, 42, 0.96); color: #f8fafc; padding: 8px 11px; border-radius: 8px;
            font-size: 11.5px; line-height: 1.4; white-space: nowrap; z-index: 99999; pointer-events: none;
            box-shadow: 0 10px 25px rgba(15, 23, 42, 0.35); border: 1px solid rgba(148, 163, 184, 0.3);
            transition: opacity 0.15s ease, visibility 0.15s ease;
        }
        .bento-hover-tooltip strong { color: #38bdf8; display: block; margin-bottom: 2px; font-size: 12px; }
        .bento-card.tip-top .bento-hover-tooltip { bottom: calc(100% + 6px); }
        .bento-card.tip-bottom .bento-hover-tooltip { top: calc(100% + 6px); }
        .bento-col-right .bento-hover-tooltip { left: auto; right: 0; transform: none; }
        .bento-col-left .bento-hover-tooltip { left: 10px; transform: none; top: 55px; bottom: auto; }
        .bento-card:hover .bento-hover-tooltip { visibility: visible; opacity: 1; }

        /* Kurumsal Zemin ve Filtre Kutuları */
        [data-testid="stAppViewContainer"]:has(.k360-dash-marker) {
            background:
                radial-gradient(ellipse 68% 48% at 88% 4%, rgba(203, 224, 252, 0.48) 0%, rgba(230, 241, 254, 0.20) 52%, transparent 78%),
                linear-gradient(180deg, #f4f8fe 0%, #eff5fd 100%) !important;
        }
        [data-testid="stAppViewContainer"]:has(.k360-dash-marker) [data-testid="stSelectbox"] [data-baseweb="select"] > div,
        [data-testid="stAppViewContainer"]:has(.k360-dash-marker) [data-testid="stDateInput"] [data-baseweb="input"] {
            background-color: #f3f7fd !important;
            border: 1px solid #dce6f5 !important;
            border-radius: 10px !important;
            box-shadow: none !important;
        }
        [data-testid="stAppViewContainer"]:has(.k360-dash-marker) [data-testid="stVerticalBlockBorderWrapper"] {
            background: #ffffff !important;
            border-color: #dbe7f7 !important;
            border-radius: 16px !important;
            box-shadow: 0 6px 22px rgba(15, 52, 108, 0.045) !important;
        }
        @media (max-width: 900px) {
            .bento-treemap-wrap {
                grid-template-columns: 1fr 1fr !important;
                height: auto !important;
                max-height: none !important;
                min-height: 260px;
            }
            .bento-col-left { grid-column: 1 / -1; min-height: 105px; }
        }
    </style>""", unsafe_allow_html=True)


@st.cache_data(ttl=300, show_spinner=False)
def _prepare_common_dataframe_cached(cache_token, saved_models_tuple, all_models_tuple, wc_ver="v4"):
    df = complaints()
    products = ["Tüm Ürünler"] + list(saved_models_tuple)

    if not df.empty and "created_at" in df.columns:
        df["_dt"] = pd.to_datetime(df["created_at"], format="mixed", errors="coerce")
        df["_ym"] = df["_dt"].dt.to_period("M").astype(str)
        valid_dates = df["_dt"].dropna()
        min_date, max_date = (
            (valid_dates.min().date(), valid_dates.max().date())
            if not valid_dates.empty else (date(2020, 1, 1), datetime.now().date())
        )
    else:
        df["_ym"] = "NaT"
        min_date, max_date = date(2020, 1, 1), datetime.now().date()

    if not df.empty:
        plans = df["action_plan"].fillna("").astype(str).tolist() if "action_plan" in df.columns else [""] * len(df)
        fnds = df["findings"].fillna("").astype(str).tolist() if "findings" in df.columns else [""] * len(df)
        mvals = df["validity"].fillna("").astype(str).tolist() if "validity" in df.columns else [""] * len(df)
        df["Şikâyet Doğruluğu"] = [_classify_validity_cached(p, f, mv) for p, f, mv in zip(plans, fnds, mvals)]
        df["_is_dogru"] = (df["Şikâyet Doğruluğu"] == "Şikâyet Doğru").astype(int)
        df = annotate_failures(df)
        df["Hata Nedeni"] = df["Alt Arıza Türü"]
        prods = df["product"].fillna("").astype(str).tolist() if "product" in df.columns else [""] * len(df)
        descs = df["description"].fillna("").astype(str).tolist() if "description" in df.columns else [""] * len(df)
        df["Ürün Grubu"] = [
            resolve_record_model({"product": pr, "findings": fn, "description": ds}, all_models_tuple)
            for pr, fn, ds in zip(prods, fnds, descs)
        ]
        if "Diğer" in df["Ürün Grubu"].values:
            products.append("Diğer")
        df["_priority_score"] = calculate_priority_scores(df)
        df["_nlp_score"] = calculate_nlp_scores(df)
        df["_norm_priority"] = normalize_priority_series(df)
        df["_sym_cat"] = _assign_complaint_symptom_labels(df)
        df["_wc_tags"] = _extract_row_wc_tags(df)

    return df, products, min_date, max_date


def _prepare_common_dataframe():
    saved_models = tuple(get_saved_models())
    all_models = tuple(get_model_numbers(include_inactive=True))
    df, products, min_date, max_date = _prepare_common_dataframe_cached(
        get_complaints_cache_token(), saved_models, all_models, wc_ver="v4"
    )
    return df, list(products), min_date, max_date


def _resolve_manufacturer(product_df: pd.DataFrame, selected_product: str) -> str:
    if selected_product != "Tüm Ürünler" and not product_df.empty:
        raw_prod = str(product_df.iloc[0].get("product") or "")
        mfr_match = re.search(r"\[(.*?)\]", raw_prod)
        if mfr_match:
            return mfr_match.group(1).strip().title()
        return raw_prod.split()[0].title() if raw_prod else "Bilinmiyor"
    return "Çoklu Üretici / Tüm Tesis"


def _parse_date_range(selected_dates, min_date: date, max_date: date):
    if isinstance(selected_dates, (tuple, list)):
        if len(selected_dates) == 2:
            return selected_dates[0], selected_dates[1]
        if len(selected_dates) == 1:
            return selected_dates[0], selected_dates[0]
        return min_date, max_date
    if isinstance(selected_dates, date):
        return selected_dates, selected_dates
    return min_date, max_date


# ============================================================================
# SEKME 1: MÜŞTERİ ŞİKÂYETLERİ
# ============================================================================
def _render_sikayet_tab(df: pd.DataFrame, products: list, min_date: date, max_date: date):
    all_system_total = max(1, len(df))

    ic_cube = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/></svg>'
    ic_cal = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>'
    ic_prio = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/></svg>'
    ic_shield = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.5 19.5 5.8v5.6c0 5-3.4 8.8-7.5 10.6-4.1-1.8-7.5-5.6-7.5-10.6V5.8L12 2.5Z"/><path d="m8.8 12 2.2 2.2 4.4-4.4"/></svg>'

    with st.container(key="dash_filter_card_sikayet"):
        f1, f2, f3, f4 = st.columns([1.25, 1.25, 1.0, 1.15])
        with f1:
            st.markdown(f'<div class="dash-fld-lbl">{ic_cube}<span>Ürün / Model Number</span></div>', unsafe_allow_html=True)
            selected_product = st.selectbox("Ürün / Model Number", products, label_visibility="collapsed", key="sikayet_prod_sel")
        with f2:
            st.markdown(f'<div class="dash-fld-lbl">{ic_cal}<span>Tarih Aralığı</span></div>', unsafe_allow_html=True)
            selected_dates = st.date_input(
                "Tarih Aralığı",
                value=(min_date, max_date),
                min_value=min_date,
                max_value=max_date,
                format="DD.MM.YYYY",
                label_visibility="collapsed",
                key="sikayet_date_sel",
            )
        with f3:
            st.markdown(f'<div class="dash-fld-lbl">{ic_prio}<span>Öncelik Sınıfı</span></div>', unsafe_allow_html=True)
            prio_filter = st.selectbox(
                "Öncelik Sınıfı",
                ["Tüm Öncelikler", "Kritik", "Yüksek", "Orta", "Düşük"],
                label_visibility="collapsed",
                key="sikayet_prio_sel",
            )
        with f4:
            val_map = {
                "Tüm Doğrulama Durumları": "ALL",
                "Doğrulanan Arıza": "Şikâyet Doğru",
                "Yersiz / Hata Bulunamadı": "Şikâyet Yanlış",
                "İnceleme Bekleyen": "PENDING",
            }
            st.markdown(f'<div class="dash-fld-lbl">{ic_shield}<span>Doğrulama Durumu</span></div>', unsafe_allow_html=True)
            val_filter_lbl = st.selectbox("Doğrulama Durumu", list(val_map.keys()), label_visibility="collapsed", key="sikayet_val_sel")

    start_date, end_date = _parse_date_range(selected_dates, min_date, max_date)
    time_label = f"{start_date.strftime('%d.%m.%Y')} – {end_date.strftime('%d.%m.%Y')}"

    date_scoped_df = df
    if start_date > min_date or end_date < max_date:
        date_scoped_df = date_scoped_df[date_scoped_df["_dt"].notna() & (date_scoped_df["_dt"].dt.date >= start_date) & (date_scoped_df["_dt"].dt.date <= end_date)]
    if prio_filter != "Tüm Öncelikler":
        date_scoped_df = date_scoped_df[date_scoped_df["_norm_priority"] == prio_filter]
    val_code = val_map[val_filter_lbl]
    if val_code == "PENDING":
        date_scoped_df = date_scoped_df[~date_scoped_df["Şikâyet Doğruluğu"].isin(["Şikâyet Doğru", "Şikâyet Yanlış"])]
    elif val_code != "ALL":
        date_scoped_df = date_scoped_df[date_scoped_df["Şikâyet Doğruluğu"] == val_code]

    filtered = date_scoped_df if selected_product == "Tüm Ürünler" else date_scoped_df[date_scoped_df["Ürün Grubu"] == selected_product]

    if filtered.empty:
        st.info(f"Seçilen filtrelerde ({time_label}) görüntülenecek müşteri şikâyeti bulunmuyor.")
        return

    manufacturer = _resolve_manufacturer(filtered, selected_product)
    total_complaints = len(filtered)
    dogru_count = int(filtered["_is_dogru"].sum())
    yanlis_count = int((filtered["Şikâyet Doğruluğu"] == "Şikâyet Yanlış").sum())
    bekleyen_count = total_complaints - (dogru_count + yanlis_count)
    kritik_yuksek_cnt = int(filtered["_norm_priority"].isin(["Kritik", "Yüksek"]).sum())
    avg_prio_score = float(filtered["_priority_score"].mean()) if total_complaints > 0 else 0.0

    dogru_pct = (dogru_count / total_complaints * 100.0) if total_complaints else 0.0
    yanlis_pct = (yanlis_count / total_complaints * 100.0) if total_complaints else 0.0
    bekleyen_pct = (bekleyen_count / total_complaints * 100.0) if total_complaints else 0.0
    ky_pct = (kritik_yuksek_cnt / total_complaints * 100.0) if total_complaints else 0.0
    genel_pay_pct = (total_complaints / all_system_total * 100.0) if all_system_total else 0.0

    show_ky_kpi = prio_filter in ("Tüm Öncelikler", "Kritik", "Yüksek")
    if show_ky_kpi:
        k1, k2, k3, k4, k5 = st.columns(5)
    else:
        k1, k2, k4, k5 = st.columns(4)
        k3 = None

    k1.markdown(
        f'<div class="kpi-card accent-indigo kpi-first">'
        f'<div class="kpi-info-wrap"><span class="kpi-info-icon">i</span>'
        f'<div class="kpi-tooltip"><strong>Üretici / Kapsam</strong>Seçili ürün filtresine ait üretici firma ve model kapsamını gösterir.</div></div>'
        f'<div class="kpi-title">Üretici / Kapsam</div>'
        f'<div class="kpi-value-text">{escape(manufacturer)}</div>'
        f'<div class="kpi-sub">{escape(selected_product)}</div></div>',
        unsafe_allow_html=True,
    )
    k2.markdown(
        f'<div class="kpi-card accent-blue">'
        f'<div class="kpi-info-wrap"><span class="kpi-info-icon">i</span>'
        f'<div class="kpi-tooltip"><strong>Toplam Şikâyet</strong>Müşteri veya klinikler tarafından iletilen toplam başvuru sayısıdır. Sistemdeki tüm kayıtların <b>{format_pct_tr(genel_pay_pct)}</b>\'ini oluşturur.</div></div>'
        f'<div class="kpi-title">Toplam Şikâyet</div>'
        f'<div class="kpi-value text-blue">{format_int_tr(total_complaints)}</div>'
        f'<div class="kpi-sub">Sistemdeki Tüm Şikâyetlere Oranı: {format_pct_tr(genel_pay_pct)}</div></div>',
        unsafe_allow_html=True,
    )
    if k3 is not None:
        k3.markdown(
            f'<div class="kpi-card accent-red">'
            f'<div class="kpi-info-wrap"><span class="kpi-info-icon">i</span>'
            f'<div class="kpi-tooltip"><strong>Kritik ve Yüksek Öncelik</strong>Klinik risk ve aciliyet değerlendirmesine göre Kritik veya Yüksek öncelik sınıfındaki şikâyet sayısı ve ortalama öncelik puanı.</div></div>'
            f'<div class="kpi-title">Kritik & Yüksek Öncelik</div>'
            f'<div class="kpi-value text-red">{format_int_tr(kritik_yuksek_cnt)}</div>'
            f'<div class="kpi-sub text-red">{format_pct_tr(ky_pct)} · Ort. Skor: {avg_prio_score:.1f}/100</div></div>',
            unsafe_allow_html=True,
        )
    k4.markdown(
        f'<div class="kpi-card accent-orange">'
        f'<div class="kpi-info-wrap"><span class="kpi-info-icon">i</span>'
        f'<div class="kpi-tooltip"><strong>Doğrulanan Şikâyet</strong>Teknik inceleme sonunda ürün kaynaklı arıza olduğu teyit edilen haklı şikâyetler ({format_int_tr(dogru_count)} / {format_int_tr(total_complaints)}).</div></div>'
        f'<div class="kpi-title">Doğrulanan Şikâyet</div>'
        f'<div class="kpi-value text-orange">{format_int_tr(dogru_count)}</div>'
        f'<div class="kpi-sub text-orange">Toplam Şikâyete Oranı: {format_pct_tr(dogru_pct)}</div></div>',
        unsafe_allow_html=True,
    )
    k5.markdown(
        f'<div class="kpi-card accent-green">'
        f'<div class="kpi-info-wrap"><span class="kpi-info-icon">i</span>'
        f'<div class="kpi-tooltip"><strong>Yanlış Bildirim ve İnceleme Bekleyen</strong>Testlerde ürün kusuru saptanmayan ({format_int_tr(yanlis_count)}) ve incelemesi süren ({format_int_tr(bekleyen_count)}) başvurular.</div></div>'
        f'<div class="kpi-title">YANLIŞ BİLDİRİM / BEKLEYEN </div>'
        f'<div class="kpi-value text-green">{format_int_tr(yanlis_count)} <span style="font-size:15px;color:#94a3b8;">/ {format_int_tr(bekleyen_count)}</span></div>'
        f'<div class="kpi-sub">{format_pct_tr(yanlis_pct)} Yanlış Bildirim· {format_pct_tr(bekleyen_pct)} Bekleyen</div></div>',
        unsafe_allow_html=True,
    )

    st.write("")
    cat_df = build_category_distribution_df(filtered)

    # SATIR 1: Şikâyet Trendi & Doğrulama Durumu
    r1_c1, r1_c2 = st.columns([1.15, 1.0], gap="medium")
    with r1_c1:
        with st.container(key="dash_chart_s1"):
            render_section_header(
                "Şikâyet Trendi",
                "Şikâyet Trendi",
                "Seçilen tarih aralığında kaydedilen müşteri şikâyetlerinin zaman içindeki değişimini ve dönem ortalamasını gösterir."
            )
            trend_df = filtered[filtered["_ym"] != "NaT"]
            if not trend_df.empty:
                trend_grouped = trend_df.groupby("_ym").size().reset_index(name="Adet").rename(columns={"_ym": "Ay"}).sort_values("Ay")
                trend_grouped["Ay_TR"] = trend_grouped["Ay"].map(format_ym_turkish)
                avg_monthly = float(trend_grouped["Adet"].mean())
                fig_trend = go.Figure(go.Scatter(
                    x=trend_grouped["Ay_TR"], y=trend_grouped["Adet"], mode="lines+markers",
                    line=dict(color="#0284c7", width=3, shape="spline"),
                    marker=dict(size=6, color="#0284c7", line=dict(width=1.5, color="#fff")),
                    fill="tozeroy", fillcolor="rgba(2,132,199,0.15)",
                    hovertemplate="Dönem: <b>%{x}</b><br>Şikâyet Sayısı: <b>%{y}</b><extra></extra>",
                ))
                fig_trend.add_hline(
                    y=avg_monthly, line_dash="dot", line_color="#64748b",
                    annotation_text=f"Ortalama: {avg_monthly:.1f}", annotation_position="top left",
                    annotation_font=dict(size=11, color="#475569"),
                )
                fig_trend.update_layout(
                    xaxis_title="", yaxis_title="Şikâyet Sayısı",
                    margin=dict(l=8, r=10, t=10, b=8), height=270,
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                    xaxis=dict(type="category", categoryorder="array", categoryarray=trend_grouped["Ay_TR"].tolist(), showgrid=False, nticks=8),
                    yaxis=dict(showgrid=True, gridcolor="rgba(148,163,184,0.22)", rangemode="tozero"),
                )
                st.plotly_chart(apply_plotly_theme(fig_trend), use_container_width=True)
            else:
                st.info("Trend çizecek tarih verisi bulunamadı.")

    with r1_c2:
        with st.container(key="dash_chart_s2"):
            render_section_header(
                "Şikâyet Doğrulama Dağılımı",
                "Şikâyet Doğrulama Sonuçları",
                "İletilen müşteri şikâyetlerinin ne kadarının gerçek bir teknik arıza olarak doğrulandığını, ne kadarının yersiz/hatasız veya incelemede olduğunu gösterir."
            )
            val_order = [
                ("Şikâyet Doğru", "Doğrulanan Arıza", "#ea580c"),
                ("Şikâyet Yanlış", "Yanlış Bildirim", "#16a34a"),
                ("İnceleme Yapılıyor", "Teknik İncelemede", "#0284c7"),
                ("Çözüm Belirtilmemiş", "Rapor Bekleniyor", "#94a3b8"),
            ]
            v_counts = filtered["Şikâyet Doğruluğu"].value_counts()
            v_rows = []
            for raw_k, disp_lbl, col_hex in val_order:
                cnt = int(v_counts.get(raw_k, 0))
                pct = (cnt / total_complaints * 100.0) if total_complaints else 0.0
                v_rows.append({"Durum": disp_lbl, "Adet": cnt, "Renk": col_hex, "Etiket": f"{format_int_tr(cnt)} ({format_pct_tr(pct)})"})
            v_df = pd.DataFrame(v_rows).iloc[::-1]
            max_v = max(1, int(v_df["Adet"].max()))
            fig_val = go.Figure(go.Bar(
                x=v_df["Adet"], y=v_df["Durum"], orientation="h",
                text=v_df["Etiket"], textposition="outside", cliponaxis=False,
                marker=dict(color=v_df["Renk"].tolist(), cornerradius=5),
                hovertemplate="Durum: <b>%{y}</b><br>Başvuru Sayısı: <b>%{x}</b><extra></extra>",
            ))
            fig_val.update_layout(
                height=270, margin=dict(l=8, r=95, t=10, b=8),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(range=[0, max_v * 1.34], showgrid=True, gridcolor="rgba(148,163,184,0.2)", title=""),
                yaxis=dict(showgrid=False, title="", automargin=True),
            )
            st.plotly_chart(apply_plotly_theme(fig_val), use_container_width=True)

    # SATIR 2: Şikâyet Kategori Dağılımı & Öncelik Dağılımı
    r2_c1, r2_c2 = st.columns([1.30, 1.0], gap="medium")
    with r2_c1:
        with st.container(key="dash_chart_s3"):
            render_section_header(
                "Şikâyet Kategori Dağılımı",
                "Müşteri Şikâyet Kategorileri",
                "Üretici incelemesinden bağımsız olarak yalnızca müşterinin bildirim metninde ifade ettiği semptom konularını kümeler."
            )
            render_bento_treemap(cat_df)

    with r2_c2:
        with st.container(key="dash_chart_s4"):
            render_section_header(
                "Vaka Öncelik Dağılımı",
                "Vaka Öncelik Dağılımı",
                "Şikâyetlerin Kritik, Yüksek, Orta ve Düşük öncelik sınıflarına göre dağılımını gösterir."
            )
            prio_order = ["Kritik", "Yüksek", "Orta", "Düşük"]
            prio_colors = {"Kritik": "#7c3aed", "Yüksek": "#dc2626", "Orta": "#f59e0b", "Düşük": "#16a34a"}
            prio_series = filtered["_norm_priority"].value_counts()
            pie_raw_labels = [lbl for lbl in prio_order if prio_series.get(lbl, 0) > 0]
            pie_values = [int(prio_series.get(lbl, 0)) for lbl in pie_raw_labels]
            if pie_values:
                pie_total = max(1, sum(pie_values))
                pie_pct_strs = [format_pct_tr(v / pie_total * 100.0, 1) for v in pie_values]
                legend_labels = [f"{lbl}: {format_int_tr(v)} ({p})" for lbl, v, p in zip(pie_raw_labels, pie_values, pie_pct_strs)]
                fig_pie = go.Figure(go.Pie(
                    labels=legend_labels, values=pie_values, customdata=pie_pct_strs,
                    hole=0.56, sort=False, direction="clockwise",
                    domain=dict(x=[0.0, 0.54], y=[0.04, 0.96]),
                    marker=dict(colors=[prio_colors[lbl] for lbl in pie_raw_labels], line=dict(color="#fff", width=2)),
                    textinfo="percent", textfont=dict(size=11),
                    hovertemplate="<b>%{label}</b><extra></extra>",
                ))
                fig_pie.update_layout(
                    height=278, margin=dict(l=0, r=0, t=6, b=6),
                    paper_bgcolor="rgba(0,0,0,0)",
                    annotations=[dict(text=f"<b>{format_int_tr(pie_total)}</b><br><span style='font-size:11px;color:#64748b'>Şikâyet</span>", x=0.27, y=0.5, font_size=14, showarrow=False)],
                    showlegend=True,
                    legend=dict(orientation="v", yanchor="middle", y=0.5, xanchor="left", x=0.57, font=dict(size=11.5), bgcolor="rgba(0,0,0,0)"),
                )
                st.plotly_chart(apply_plotly_theme(fig_pie), use_container_width=True)
            else:
                st.info("Öncelik verisi bulunamadı.")

    # SATIR 3: Ürün Bazlı Öncelik Skoru (Normalde İlk 5 + Tam Ekran Penceresi) & Kategori Dönüşüm Tablosu
    r3_c1, r3_c2 = st.columns([1.0, 1.15], gap="medium")
    with r3_c1:
        with st.container(key="dash_chart_s5"):
            compare_base = date_scoped_df if not date_scoped_df.empty else filtered
            prod_scores_all = compare_base.groupby("Ürün Grubu", as_index=False).agg(
                Ortalama_Skor=("_priority_score", "mean"),
                Ortalama_NLP=("_nlp_score", "mean"),
                Vaka_Sayisi=("id", "count"),
            )
            prod_scores_all["Ortalama_Skor"] = prod_scores_all["Ortalama_Skor"].round(1)
            target_focus = selected_product if selected_product != "Tüm Ürünler" else ""

            render_section_header(
                "Ürün Bazlı Ortalama Öncelik Skoru",
                "Ürün Bazlı Ortalama Öncelik Skoru ve NLP Değeri",
                "En çok şikâyet alan ürünleri ortalama öncelik skoruna göre karşılaştırır. "
                "Çubukların veya skorların üzerine gelerek ilgili ürüne ait <b>Ortalama Öncelik Skoru</b>, "
                "<b>Ortalama NLP Skoru</b> (-1 negatif / 0 nötr / +1 pozitif) ve <b>Şikâyet Sayısı</b> değerlerini görebilirsiniz."
            )

            prod_scores = prod_scores_all.sort_values(by=["Vaka_Sayisi", "Ortalama_Skor"], ascending=[False, False])
            if len(prod_scores) > 5:
                top5 = prod_scores.head(5).copy()
                if target_focus and target_focus in prod_scores["Ürün Grubu"].values and target_focus not in top5["Ürün Grubu"].values:
                    top5 = pd.concat([prod_scores[prod_scores["Ürün Grubu"] == target_focus], top5.iloc[:4]], ignore_index=True)
                prod_scores = top5
            prod_scores = prod_scores.sort_values(by="Ortalama_Skor", ascending=True).reset_index(drop=True)
            if not prod_scores.empty:
                fig_prio_bars = _build_product_priority_figure(
                    prod_scores,
                    target_focus=target_focus,
                    chart_height=276,
                    show_x_title=False,
                )
                st.plotly_chart(fig_prio_bars, use_container_width=True)
            else:
                st.info("Model karşılaştırma verisi bulunamadı.")

    with r3_c2:
        with st.container(key="dash_chart_s6"):
            render_section_header(
                "Şikâyet Konularının Arızaya Dönüşüm Özeti",
                "Şikâyet – Arıza Dönüşüm Hesaplama Mantığı",
                "Her şikâyet konusundaki başvuruların ne kadarının teknik incelemede gerçek arıza olarak doğrulandığını gösterir.<br><br>"
                "• <b>Başvuru Payı</b> = (Konu Başvurusu / Toplam Başvuru) × 100<br>"
                "• <b>Arıza Oranı</b> = (Doğrulanan Arıza / Konu Başvurusu) × 100<br>"
                "• <b>Ort. Öncelik</b> = Konudaki kayıtların ortalama öncelik skoru<br>"
                "<i>Detaylı hesaplama için tablo başlıklarının veya değerlerin üzerine gelin.</i>"
            )
            summary_tbl = filtered.groupby("_sym_cat", as_index=False).agg(
                Sikayet_Sayisi=("id", "count"),
                Dogrulanan=("_is_dogru", "sum"),
                Ort_Skor=("_priority_score", "mean"),
            ).sort_values("Sikayet_Sayisi", ascending=False).head(8)
            render_symptom_conversion_table(summary_tbl, total_complaints)


# ============================================================================
# SEKME 2: TEKNİK ARIZA ANALİZİ
# ============================================================================
def _render_ariza_tab(df: pd.DataFrame, products: list, min_date: date, max_date: date):
    ic_cube = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/></svg>'
    ic_cal = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>'
    ic_cog = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.08a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.08a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>'
    ic_layers = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 12 12 17 22 12"/><polyline points="2 17 12 22 22 17"/></svg>'
    ic_target = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/></svg>'

    with st.container(key="dash_filter_card_ariza"):
        f1, f2, f3, f4, f5 = st.columns([1.2, 1.25, 1.25, 1.0, 1.0])
        with f1:
            st.markdown(f'<div class="dash-fld-lbl">{ic_cube}<span>Ürün / Model Number</span></div>', unsafe_allow_html=True)
            selected_product = st.selectbox("Ürün / Model Number", products, label_visibility="collapsed", key="ariza_prod_sel")
        with f2:
            st.markdown(f'<div class="dash-fld-lbl">{ic_cal}<span>Tarih Aralığı</span></div>', unsafe_allow_html=True)
            selected_dates = st.date_input(
                "Tarih Aralığı",
                value=(min_date, max_date),
                min_value=min_date,
                max_value=max_date,
                format="DD.MM.YYYY",
                label_visibility="collapsed",
                key="ariza_date_sel",
            )
        with f3:
            st.markdown(f'<div class="dash-fld-lbl">{ic_cog}<span>Ana Arıza Grubu</span></div>', unsafe_allow_html=True)
            selected_group = st.selectbox(
                "Ana Arıza Grubu",
                ["Tüm arıza grupları"] + list(FAILURE_GROUPS),
                label_visibility="collapsed",
                key="failure_group_filter",
            )
        with f4:
            st.markdown(f'<div class="dash-fld-lbl">{ic_layers}<span>Dağılım Düzeyi</span></div>', unsafe_allow_html=True)
            detail_level = st.selectbox(
                "Dağılım Düzeyi",
                ["Alt arıza türü", "Ana arıza grubu"],
                label_visibility="collapsed",
                key="failure_level",
            )
        with f5:
            st.markdown(
                f'<div class="dash-fld-lbl" style="display:flex;justify-content:space-between;width:100%;">'
                f'<span style="display:inline-flex;align-items:center;gap:7px;">{ic_target}<span>Sayım Kapsamı</span></span>'
                f'<span class="kpi-info-wrap chart-info-inline"><span class="kpi-info-icon" style="width:17px;height:17px;font-size:11px;">i</span>'
                f'<span class="kpi-tooltip"><strong>Sayım Kapsamı</strong><b>Birincil arıza:</b> Her vakayı öncelikli tek arıza türünde sayar.<br><b>Tüm bulgular:</b> Aynı cihazdaki ikincil teknik bulguları da dahil eder.</span></span>'
                f'</div>',
                unsafe_allow_html=True,
            )
            scope_mode = st.selectbox(
                "Sayım Kapsamı",
                ["Birincil arıza", "Tüm bulgular"],
                label_visibility="collapsed",
                key="failure_scope",
            )

    start_date, end_date = _parse_date_range(selected_dates, min_date, max_date)
    time_label = f"{start_date.strftime('%d.%m.%Y')} – {end_date.strftime('%d.%m.%Y')}"

    base_df = df
    if start_date > min_date or end_date < max_date:
        base_df = base_df[base_df["_dt"].notna() & (base_df["_dt"].dt.date >= start_date) & (base_df["_dt"].dt.date <= end_date)]
    if selected_product != "Tüm Ürünler":
        base_df = base_df[base_df["Ürün Grubu"] == selected_product]

    def _compute_dist_labels(all_lbls, primary_lbl):
        labels = all_lbls if scope_mode == "Tüm bulgular" else (primary_lbl,)
        if selected_group != "Tüm arıza grupları":
            labels = tuple(x for x in labels if SUBTYPE_TO_GROUP.get(x) == selected_group)
        if detail_level == "Ana arıza grubu":
            labels = tuple(SUBTYPE_TO_GROUP.get(x, "Sınıflandırılamayan") for x in labels)
        return tuple(dict.fromkeys(labels))

    product_df = base_df.copy()
    if not product_df.empty:
        dist_col = [
            _compute_dist_labels(lbls, prim)
            for lbls, prim in zip(product_df["_failure_labels"].tolist(), product_df["Alt Arıza Türü"].tolist())
        ]
        product_df["_distribution_labels"] = dist_col
        product_df = product_df[[bool(x) for x in dist_col]]

    if product_df.empty:
        st.info(f"Seçilen model, tarih ve arıza grubu filtrelerinde ({time_label}) teknik bulgu kaydı bulunmuyor.")
        return

    chart_key = "reason_chart_" + hashlib.sha256(
        "|".join([selected_product, time_label, selected_group, detail_level, scope_mode]).encode()
    ).hexdigest()[:12]

    selected_reason = None
    chart_state = st.session_state.get(chart_key)
    if chart_state:
        points = chart_state.get("selection", {}).get("points", [])
        if points:
            selected_reason = points[0].get("y")
            if not product_df["_distribution_labels"].map(lambda labels: selected_reason in labels).any():
                selected_reason = None

    if selected_reason:
        kpi_df = product_df[product_df["_distribution_labels"].map(lambda labels: selected_reason in labels)]
        st.info(
            f"Dinamik Filtre: Yalnızca '{selected_reason}' bulgusuna sahip {format_int_tr(len(kpi_df))} vaka inceleniyor. "
            f"Tümünü görmek için grafikte boş bir alana tıklayın."
        )
    else:
        kpi_df = product_df

    manufacturer = _resolve_manufacturer(kpi_df, selected_product)

    reason_rows_all = (
        product_df[["id", "_distribution_labels"]]
        .explode("_distribution_labels")
        .dropna()
        .drop_duplicates(["id", "_distribution_labels"])
    )
    reason_df_full = (
        reason_rows_all.groupby("_distribution_labels")
        .size()
        .reset_index(name="Adet")
        .rename(columns={"_distribution_labels": "Hata Nedeni"})
        .sort_values(["Adet", "Hata Nedeni"], ascending=[True, False])
    )

    total_cases = len(kpi_df)
    confirmed_faults = int(kpi_df["_is_dogru"].sum())
    confirmed_pct = (confirmed_faults / total_cases * 100.0) if total_cases else 0.0

    kpi_findings_exploded = kpi_df[["id", "_failure_labels"]].explode("_failure_labels").dropna()
    real_findings_exploded = kpi_findings_exploded[kpi_findings_exploded["_failure_labels"] != UNKNOWN_SUBTYPE]
    total_findings_cnt = len(real_findings_exploded)
    findings_per_case = (total_findings_cnt / total_cases) if total_cases else 0.0

    pareto_sorted = reason_df_full.sort_values(["Adet", "Hata Nedeni"], ascending=[False, True]).reset_index(drop=True)
    pareto_sum = max(1, int(pareto_sorted["Adet"].sum()))
    pareto_sorted["Kümülatif %"] = (pareto_sorted["Adet"].cumsum() / pareto_sum) * 100.0
    pareto_80_idx = next((idx for idx, v in enumerate(pareto_sorted["Kümülatif %"].tolist()) if v >= 80.0), len(pareto_sorted) - 1)
    pareto_80_count = pareto_80_idx + 1 if not pareto_sorted.empty else 0

    top_fault_row = pareto_sorted.iloc[0] if not pareto_sorted.empty else None
    top_fault_name = str(top_fault_row["Hata Nedeni"]) if top_fault_row is not None else "-"
    top_fault_cnt = int(top_fault_row["Adet"]) if top_fault_row is not None else 0
    top_fault_pct = (top_fault_cnt / pareto_sum * 100.0) if pareto_sum else 0.0

    ak1, ak2, ak3, ak4, ak5 = st.columns(5)
    ak1.markdown(
        f'<div class="kpi-card accent-indigo kpi-first">'
        f'<div class="kpi-info-wrap"><span class="kpi-info-icon">i</span>'
        f'<div class="kpi-tooltip"><strong>Üretici / Kapsam</strong>İncelenen ürün modeline ait üretici firma ve seçili teknik kapsamı gösterir.</div></div>'
        f'<div class="kpi-title">Üretici / Kapsam</div>'
        f'<div class="kpi-value-text">{escape(manufacturer)}</div>'
        f'<div class="kpi-sub">{escape(selected_product)}</div></div>',
        unsafe_allow_html=True,
    )
    ak2.markdown(
        f'<div class="kpi-card accent-orange">'
        f'<div class="kpi-info-wrap"><span class="kpi-info-icon">i</span>'
        f'<div class="kpi-tooltip"><strong>Doğrulanan Teknik Arıza</strong>Üretici ve teknik servis testlerinde fiziksel veya fonksiyonel kusuru onaylanan vaka sayısı.</div></div>'
        f'<div class="kpi-title">Doğrulanan Arıza</div>'
        f'<div class="kpi-value text-orange">{format_int_tr(confirmed_faults)}</div>'
        f'<div class="kpi-sub">{format_pct_tr(confirmed_pct)} Üretici Onaylı</div></div>',
        unsafe_allow_html=True,
    )
    ak3.markdown(
        f'<div class="kpi-card accent-red">'
        f'<div class="kpi-info-wrap"><span class="kpi-info-icon">i</span>'
        f'<div class="kpi-tooltip"><strong>Toplam Teknik Bulgu</strong>Cihaz incelemelerinde saptanan birincil ve ikincil teknik arıza bulgularının toplamıdır.</div></div>'
        f'<div class="kpi-title">Toplam Teknik Bulgu</div>'
        f'<div class="kpi-value text-red">{format_int_tr(total_findings_cnt)}</div>'
        f'<div class="kpi-sub">Vaka başına {findings_per_case:.2f} bulgu</div></div>',
        unsafe_allow_html=True,
    )
    ak4.markdown(
        f'<div class="kpi-card accent-blue">'
        f'<div class="kpi-info-wrap"><span class="kpi-info-icon">i</span>'
        f'<div class="kpi-tooltip"><strong>Baskın Arıza Modu</strong>Seçili dağılım düzeyinde en yüksek vaka/bulgu frekansına sahip teknik arıza türü.</div></div>'
        f'<div class="kpi-title">Baskın Arıza Modu</div>'
        f'<div class="kpi-value-text">{escape(top_fault_name)}</div>'
        f'<div class="kpi-sub text-blue">{format_int_tr(top_fault_cnt)} bulgu ({format_pct_tr(top_fault_pct)})</div></div>',
        unsafe_allow_html=True,
    )
    ak5.markdown(
        f'<div class="kpi-card accent-teal">'
        f'<div class="kpi-info-wrap"><span class="kpi-info-icon">i</span>'
        f'<div class="kpi-tooltip"><strong>%80 Pareto Odağı</strong>Toplam arıza bulgularının %80\'ini oluşturan en kritik hata türü sayısı. DÖF ve kök neden iyileştirmelerinde öncelikli odak alanıdır.</div></div>'
        f'<div class="kpi-title">%80 Pareto Odağı</div>'
        f'<div class="kpi-value text-teal">{pareto_80_count} Tür</div>'
        f'<div class="kpi-sub">Toplam {len(pareto_sorted)} arıza türü içinden</div></div>',
        unsafe_allow_html=True,
    )

    st.write("")

    # SATIR 1: Arıza Dağılımı & Ana Arıza Grupları
    a1_c1, a1_c2 = st.columns([1.22, 1.0], gap="medium")
    with a1_c1:
        with st.container(key="dash_chart_a1"):
            render_section_header(
                f"Arıza Dağılımı — {detail_level.title()}",
                "Teknik Arıza Dağılımı",
                "En sık tespit edilen teknik arıza modlarını sıralar. Çubuğa tıklayarak diğer grafikleri ilgili arıza türüne göre filtreleyebilirsiniz."
            )
            reason_df_display = reason_df_full.tail(12).copy()
            reason_df_display["Etiket"] = [
                f"{format_int_tr(c)} ({format_pct_tr(c / pareto_sum * 100.0, 1)})"
                for c in reason_df_display["Adet"]
            ]
            muted_bar_hex = get_theme_tokens()["muted_bar"]
            bar_colors = (
                ["#ea580c" if c == selected_reason else muted_bar_hex for c in reason_df_display["Hata Nedeni"]]
                if selected_reason else ["#ea580c"] * len(reason_df_display)
            )
            fig_reasons = px.bar(reason_df_display, x="Adet", y="Hata Nedeni", orientation="h", text="Etiket")
            fig_reasons.update_traces(
                marker_color=bar_colors,
                textposition="outside",
                cliponaxis=False,
                hovertemplate="Teknik Arıza: <b>%{y}</b><br>Bulgu Adedi: <b>%{x}</b><extra></extra>",
            )
            max_x_val = int(reason_df_display["Adet"].max()) if not reason_df_display.empty else 10
            fig_reasons.update_layout(
                xaxis_title="", yaxis_title="",
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(range=[0, max_x_val * 1.28], showgrid=True, gridcolor="rgba(148,163,184,0.2)"),
                yaxis=dict(automargin=True, tickfont=dict(size=11)),
                margin=dict(l=8, r=85, t=6, b=8), height=380,
                clickmode="event+select",
            )
            st.plotly_chart(apply_plotly_theme(fig_reasons), use_container_width=True, on_select="rerun", key=chart_key)

    with a1_c2:
        with st.container(key="dash_chart_a2"):
            render_section_header(
                "Ana Mühendislik Arıza Grupları",
                "Ana Arıza Grupları",
                "Alt arıza türlerinin bağlı olduğu 9 mühendislik sistemine (Rulman, Uç/Kilitleme, Gövde, Termal, Elektrik vb.) göre dağılımını gösterir."
            )
            grp_series = kpi_df["Arıza Grubu"].value_counts().reset_index()
            grp_series.columns = ["Grup", "Adet"]
            grp_series = grp_series.sort_values("Adet", ascending=True)
            grp_total = max(1, int(grp_series["Adet"].sum()))
            grp_series["Etiket"] = [
                f"{format_int_tr(c)} ({format_pct_tr(c / grp_total * 100.0, 1)})"
                for c in grp_series["Adet"]
            ]
            max_g = max(1, int(grp_series["Adet"].max()))
            fig_grp = go.Figure(go.Bar(
                x=grp_series["Adet"], y=grp_series["Grup"], orientation="h",
                text=grp_series["Etiket"], textposition="outside", cliponaxis=False,
                marker=dict(
                    color=["#94a3b8" if g == "Sınıflandırılamayan" else "#0f766e" for g in grp_series["Grup"]],
                    cornerradius=4,
                ),
                hovertemplate="Ana Grup: <b>%{y}</b><br>Vaka Sayısı: <b>%{x}</b><extra></extra>",
            ))
            fig_grp.update_layout(
                height=380, margin=dict(l=8, r=90, t=6, b=8),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(range=[0, max_g * 1.30], showgrid=True, gridcolor="rgba(148,163,184,0.2)", title=""),
                yaxis=dict(showgrid=False, title="", automargin=True, tickfont=dict(size=11)),
            )
            st.plotly_chart(apply_plotly_theme(fig_grp), use_container_width=True)

    # SATIR 2: Arıza Trendi & Üretici Raporu Kelime Bulutu
    a2_c1, a2_c2 = st.columns([1.12, 1.0], gap="medium")
    with a2_c1:
        with st.container(key="dash_chart_a3"):
            render_section_header(
                f"Arıza Trendi {f'({selected_reason})' if selected_reason else ''}",
                "Arıza Trendi",
                "Üretici incelemesiyle doğrulanan arızaların zaman içindeki değişimini toplam teknik kayıtlarla birlikte gösterir."
            )
            ft_df = kpi_df[kpi_df["_ym"] != "NaT"]
            if not ft_df.empty:
                all_m = ft_df.groupby("_ym").size().rename("Toplam")
                conf_m = ft_df[ft_df["_is_dogru"] == 1].groupby("_ym").size().rename("Dogrulanan")
                m_df = pd.concat([all_m, conf_m], axis=1).fillna(0).reset_index().rename(columns={"_ym": "Ay"}).sort_values("Ay")
                m_df["Ay_TR"] = m_df["Ay"].map(format_ym_turkish)
                fig_ft = go.Figure()
                fig_ft.add_trace(go.Scatter(
                    x=m_df["Ay_TR"], y=m_df["Toplam"], name="Tüm Kayıtlar",
                    mode="lines", line=dict(color="#94a3b8", width=2, dash="dash"),
                    hovertemplate="Dönem: %{x}<br>Tüm Kayıtlar: <b>%{y}</b><extra></extra>",
                ))
                fig_ft.add_trace(go.Scatter(
                    x=m_df["Ay_TR"], y=m_df["Dogrulanan"], name="Doğrulanan Arıza",
                    mode="lines+markers", line=dict(color="#ea580c", width=3, shape="spline"),
                    marker=dict(size=6, color="#ea580c", line=dict(width=1.5, color="#fff")),
                    fill="tozeroy", fillcolor="rgba(234,88,12,0.15)",
                    hovertemplate="Dönem: %{x}<br>Doğrulanan Arıza: <b>%{y}</b><extra></extra>",
                ))
                fig_ft.update_layout(
                    height=278, margin=dict(l=8, r=10, t=8, b=8),
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=11)),
                    xaxis=dict(type="category", categoryorder="array", categoryarray=m_df["Ay_TR"].tolist(), showgrid=False, nticks=8),
                    yaxis=dict(title="Vaka Adedi", showgrid=True, gridcolor="rgba(148,163,184,0.22)", rangemode="tozero"),
                )
                st.plotly_chart(apply_plotly_theme(fig_ft), use_container_width=True)
            else:
                st.info("Trend çizecek yeterli veri bulunamadı.")

    with a2_c2:
        with st.container(key="dash_chart_a4"):
            render_section_header(
                "Üretici Raporu Kelime Bulutu",
                "Üretici Raporu Kelime Bulutu",
                "Üretici teknik servis ve kök neden raporlarında en sık tespit edilen parça ve kusur kavramlarını vaka sayılarıyla birlikte gösterir."
            )
            wc_items = build_nlp_wordcloud_items(kpi_df, max_words=28)
            if wc_items:
                max_w, min_w = max(w for _, w in wc_items), min(w for _, w in wc_items)
                span_w = max(1, max_w - min_w)
                palette = (
                    [
                        "#FBBF24", "#60A5FA", "#2DD4BF", "#FB7185", "#A5B4FC", "#38BDF8",
                        "#4ADE80", "#C084FC", "#FB923C", "#E2E8F0", "#67E8F9", "#D8B4FE",
                        "#FDBA74", "#93C5FD", "#6EE7B7", "#FDA4AF",
                    ]
                    if is_dark_mode()
                    else [
                        "#b45309", "#1d4ed8", "#0f766e", "#be123c", "#4338ca", "#0369a1",
                        "#15803d", "#6d28d9", "#c2410c", "#334155", "#0e7490", "#7e22ce",
                        "#9a3412", "#1e40af", "#047857", "#9f1239",
                    ]
                )
                chips_html = []
                for i, (w, cnt) in enumerate(wc_items):
                    ratio = ((cnt - min_w) / span_w) ** 0.65 if span_w > 0 else 0.5
                    f_size = int(round(11.5 + ratio * 8.5))
                    f_weight = 800 if ratio > 0.42 else 650
                    col = palette[i % len(palette)]
                    chips_html.append(
                        f'<span class="wc-chip" title="Üretici servis raporunda {format_int_tr(cnt)} kayıtta geçti">'
                        f'<span style="font-size:{f_size}px;font-weight:{f_weight};color:{col};">{escape(w)}</span>'
                        f'<span class="wc-cnt" style="color:{col};">{format_int_tr(cnt)}</span>'
                        f'</span>'
                    )
                st.markdown(f'<div class="wordcloud-box">{"".join(chips_html)}</div>', unsafe_allow_html=True)
            else:
                st.info("Seçili kayıtlarda kelime bulutu oluşturacak üretici raporu bulunamadı.")

    # SATIR 3: Arıza Pareto Analizi (80/20)
    with st.container(key="dash_chart_a5"):
        render_section_header(
            "Arıza Pareto Analizi (80/20)",
            "Arıza Pareto Analizi (80/20)",
            f"Turuncu sütunlar toplam teknik bulguların %80'ini oluşturan ilk {pareto_80_count} kritik arıza türünü, kırmızı çizgi ise kümülatif etki oranını gösterir."
        )
        pareto_data = pareto_sorted.head(18).copy()
        pareto_total = max(1, int(pareto_sorted["Adet"].sum()))
        pareto_data["Tekil %"] = (pareto_data["Adet"] / pareto_total) * 100.0
        pareto_data["Kümülatif %"] = (pareto_data["Adet"].cumsum() / pareto_total) * 100.0
        pareto_data["Tekil_TR"] = pareto_data["Tekil %"].map(lambda v: format_pct_tr(v, 1))
        pareto_data["Kumulatif_TR"] = pareto_data["Kümülatif %"].map(lambda v: format_pct_tr(v, 1))

        oranlar = pareto_data["Kümülatif %"].tolist()
        cutoff_idx = next((idx for idx, oran in enumerate(oranlar) if oran >= 80.0), len(oranlar) - 1)
        muted_pareto_hex = get_theme_tokens()["muted_bar"]
        pareto_bar_colors = ["#f97316" if idx <= cutoff_idx else muted_pareto_hex for idx in range(len(pareto_data))]

        fig_pareto = go.Figure()
        fig_pareto.add_trace(go.Bar(
            x=pareto_data["Hata Nedeni"], y=pareto_data["Adet"], customdata=pareto_data["Tekil_TR"],
            name="Arıza Adedi", marker=dict(color=pareto_bar_colors, cornerradius=4),
            hovertemplate="Teknik Arıza: <b>%{x}</b><br>Bulgu Adedi: <b>%{y}</b><br>Tekil Pay: <b>%{customdata}</b><extra></extra>",
        ))
        fig_pareto.add_trace(go.Scatter(
            x=pareto_data["Hata Nedeni"], y=pareto_data["Kümülatif %"], customdata=pareto_data["Kumulatif_TR"],
            name="Kümülatif Etki (%)", yaxis="y2", mode="lines+markers",
            line=dict(color="#dc2626", width=3),
            marker=dict(size=7.5, color="#dc2626", line=dict(width=2, color="white")),
            hovertemplate="Kümülatif Etki: <b>%{customdata}</b><extra></extra>",
        ))
        fig_pareto.add_hline(
            y=80, line_dash="dash", line_color="rgba(220,38,38,0.55)", yref="y2",
            annotation_text="%80 Kritik Eşik", annotation_position="top left",
        )
        if oranlar and oranlar[-1] >= 80.0:
            x_kesisim = 0 if cutoff_idx == 0 else (cutoff_idx - 1 + ((80.0 - oranlar[cutoff_idx - 1]) / max(0.001, (oranlar[cutoff_idx] - oranlar[cutoff_idx - 1]))))
            fig_pareto.add_shape(
                type="line", xref="x", yref="y2",
                x0=x_kesisim, x1=x_kesisim, y0=0, y1=80,
                line=dict(color="#dc2626", width=2, dash="dash"),
            )
        fig_pareto.update_layout(
            height=390, margin=dict(l=10, r=10, t=14, b=10),
            plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            hovermode="x unified", showlegend=False,
            xaxis=dict(tickangle=-24, automargin=True),
            yaxis=dict(title="Bulgu Adedi", showgrid=True, gridcolor="rgba(148,163,184,0.2)"),
            yaxis2=dict(title="Kümülatif Etki (%)", overlaying="y", side="right", range=[0, 106], showgrid=False),
        )
        st.plotly_chart(apply_plotly_theme(fig_pareto), use_container_width=True)

    # SATIR 4: Sınıflandırma Kanıt Kaynağı & Kök Neden Durumu
    a4_c1, a4_c2 = st.columns(2, gap="medium")
    with a4_c1:
        with st.container(key="dash_chart_a6"):
            render_section_header(
                "Sınıflandırma Kanıt Kaynağı",
                "Sınıflandırma Kanıt Kaynağı",
                "Atanan teknik arıza etiketinin üretici servis raporundan mı, kayıtlı kök neden açıklamasından mı yoksa bildirim metninden mi elde edildiğini gösterir."
            )
            src_df = kpi_df["Sınıflandırma Kaynağı"].value_counts().reset_index()
            src_df.columns = ["Kaynak", "Adet"]
            src_df = src_df.sort_values("Adet", ascending=True)
            src_df["Etiket"] = [f"{format_int_tr(c)} ({format_pct_tr(c / total_cases * 100.0, 1)})" for c in src_df["Adet"]]
            max_s = max(1, int(src_df["Adet"].max()))
            fig_src = go.Figure(go.Bar(
                x=src_df["Adet"], y=src_df["Kaynak"], orientation="h",
                text=src_df["Etiket"], textposition="outside", cliponaxis=False,
                marker=dict(color="#0284c7", cornerradius=4),
                hovertemplate="Kaynak: <b>%{y}</b><br>Vaka Sayısı: <b>%{x}</b><extra></extra>",
            ))
            fig_src.update_layout(
                height=220, margin=dict(l=8, r=95, t=6, b=8),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(range=[0, max_s * 1.34], showgrid=True, gridcolor="rgba(148,163,184,0.2)", title=""),
                yaxis=dict(showgrid=False, title="", automargin=True, tickfont=dict(size=11)),
            )
            st.plotly_chart(apply_plotly_theme(fig_src), use_container_width=True)

    with a4_c2:
        with st.container(key="dash_chart_a7"):
            render_section_header(
                "Kök Neden Tespiti Durumu",
                "Kök Neden Açıklama Durumu",
                "Üretici inceleme raporlarında olası kök nedenin açıkça tespit edilip edilemediğini özetler."
            )
            cs_df = kpi_df["Kök Neden Durumu"].value_counts().reset_index()
            cs_df.columns = ["Durum", "Adet"]
            cs_df = cs_df.sort_values("Adet", ascending=True)
            cs_df["Etiket"] = [f"{format_int_tr(c)} ({format_pct_tr(c / total_cases * 100.0, 1)})" for c in cs_df["Adet"]]
            max_cs = max(1, int(cs_df["Adet"].max()))
            fig_cs = go.Figure(go.Bar(
                x=cs_df["Adet"], y=cs_df["Durum"], orientation="h",
                text=cs_df["Etiket"], textposition="outside", cliponaxis=False,
                marker=dict(color="#4f46e5", cornerradius=4),
                hovertemplate="Durum: <b>%{y}</b><br>Vaka Sayısı: <b>%{x}</b><extra></extra>",
            ))
            fig_cs.update_layout(
                height=220, margin=dict(l=8, r=95, t=6, b=8),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(range=[0, max_cs * 1.34], showgrid=True, gridcolor="rgba(148,163,184,0.2)", title=""),
                yaxis=dict(showgrid=False, title="", automargin=True, tickfont=dict(size=11)),
            )
            st.plotly_chart(apply_plotly_theme(fig_cs), use_container_width=True)


def render(mode: str = "sikayet"):
    _inject_dashboard_css()
    st.markdown('<span class="k360-dash-marker"></span>', unsafe_allow_html=True)
    localize_date_picker_tr()

    df, products, min_date, max_date = _prepare_common_dataframe()

    st.markdown(
        '<div class="dash-page-header">'
        '<div class="dash-header-badge">'
        '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3.5" y="3.5" width="17" height="17" rx="3"/>'
        '<path d="M8 16v-4"/><path d="M12 16V9"/><path d="M16 16v-6"/>'
        '</svg>'
        '</div>'
        '<div>'
        '<h1 class="dash-header-title">Dashboard</h1>'
        '<p class="dash-header-sub">Müşteri şikâyetlerini, öncelik dağılımlarını ve teknik arıza analizlerini görüntüleyin</p>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    if df.empty:
        st.info("Sistemde henüz analiz edilecek kayıt bulunmuyor. Veri Aktarımı sayfasından veri ekleyebilir veya modelleri güncelleyebilirsiniz.")
        return

    if "dash_active_tab" not in st.session_state:
        st.session_state["dash_active_tab"] = "ariza" if mode == "ariza" else "sikayet"

    active_dash_tab = st.session_state["dash_active_tab"]

    with st.container(key="k360_dash_tab_bar"):
        tb1, tb2, tb_info = st.columns([1.0, 1.0, 0.3], gap="small")
        if tb1.button(
            "Müşteri Şikâyetleri",
            key="btn_dash_tab_sikayet",
            type="primary" if active_dash_tab == "sikayet" else "secondary",
        ):
            st.session_state["dash_active_tab"] = "sikayet"
            st.rerun()
        if tb2.button(
            "Teknik Arıza Analizi",
            key="btn_dash_tab_ariza",
            type="primary" if active_dash_tab == "ariza" else "secondary",
        ):
            st.session_state["dash_active_tab"] = "ariza"
            st.rerun()
        tb_info.markdown(
            '<div class="k360-dash-tab-info-inline">'
            '<div class="kpi-info-wrap chart-info-inline">'
            '<span class="kpi-info-icon">i</span>'
            '<div class="kpi-tooltip">'
            '<strong>Şikâyet ve Teknik Arıza Ayrımı</strong>'
            '<b>Müşteri Şikâyetleri:</b> Müşteri ve kliniklerin ilettiği bildirimleri, beyan edilen semptom konularını, öncelik düzeyini ve doğrulama sonuçlarını gösterir. Her şikâyet teknik bir arıza olmayabilir.<br><br>'
            '<b>Teknik Arıza Analizi:</b> Üretici ve servis incelemelerinde tespit edilen somut arıza modlarını, kök neden durumlarını ve 80/20 Pareto analizini ayrı olarak sunar.'
            '</div></div></div>',
            unsafe_allow_html=True,
        )

    if active_dash_tab == "sikayet":
        _render_sikayet_tab(df, products, min_date, max_date)
    else:
        _render_ariza_tab(df, products, min_date, max_date)