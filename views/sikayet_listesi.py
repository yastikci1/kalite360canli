from failure_classifier import (
    annotate_failures,
    FAILURE_GROUPS,
    ALL_SUBTYPES,
    SUBTYPE_TO_GROUP,
    filter_failures,
)
import base64
import io
import streamlit as st
import pandas as pd
from db import complaints, delete_complaints, get_complaints_cache_token
from utils import _classify_validity_cached
from services.ai_service import is_translation_enabled, ensure_translation_columns
from model_registry import get_model_numbers, resolve_record_model
from theme import is_dark_mode

_TR_COLS_READY = False


@st.cache_data(ttl=180, show_spinner=False)
def _build_excel_bytes(df_export: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_export.to_excel(writer, index=False, sheet_name="Sikayetler")
    return buf.getvalue()


@st.cache_data(ttl=300, show_spinner=False)
def _prepare_list_df_cached(token, all_models_tuple, tr_active: bool):
    df = complaints()
    if df.empty:
        return df
    n = len(df)
    plans = df["action_plan"].fillna("").astype(str).tolist() if "action_plan" in df.columns else [""] * n
    tr_plans = df["tr_action_plan"].fillna("").astype(str).tolist() if "tr_action_plan" in df.columns else [""] * n
    fnds = df["findings"].fillna("").astype(str).tolist() if "findings" in df.columns else [""] * n
    mvals = df["validity"].fillna("").astype(str).tolist() if "validity" in df.columns else [""] * n
    df["Şikâyet Doğruluğu"] = [_classify_validity_cached(p, f, mv) for p, f, mv in zip(plans, fnds, mvals)]
    df = annotate_failures(df)
    df["Hata Kategorisi"] = df["Alt Arıza Türü"]

    prods = df["product"].fillna("").astype(str).tolist() if "product" in df.columns else [""] * n
    descs = df["description"].fillna("").astype(str).tolist() if "description" in df.columns else [""] * n
    tr_descs = df["tr_description"].fillna("").astype(str).tolist() if "tr_description" in df.columns else [""] * n
    atypes = df["action_type"].fillna("").astype(str).tolist() if "action_type" in df.columns else [""] * n
    reqs = df["requested"].fillna("").astype(str).tolist() if "requested" in df.columns else [""] * n
    custs = df["customer"].fillna("").astype(str).tolist() if "customer" in df.columns else [""] * n
    cnos = df["complaint_no"].fillna("").astype(str).tolist() if "complaint_no" in df.columns else [""] * n
    ords = df["order_no"].fillna("").astype(str).tolist() if "order_no" in df.columns else [""] * n
    rcs = df["root_cause"].fillna("").astype(str).tolist() if "root_cause" in df.columns else [""] * n

    model_groups = [
        resolve_record_model({"product": pr, "findings": fn, "description": ds}, all_models_tuple)
        for pr, fn, ds in zip(prods, fnds, descs)
    ]
    df["Model Grubu"] = model_groups
    df["ID"] = df["id"]
    df["Şikâyet No"] = df["complaint_no"]
    df["Kayıt Tarihi"] = df["created_at"].astype(str).str.slice(0, 10)
    df["Ürün"] = model_groups

    if tr_active:
        df["Müşteri Şikâyeti"] = [
            td.strip() if td.strip() else (ds.strip() or "-")
            for td, ds in zip(tr_descs, descs)
        ]
    else:
        df["Müşteri Şikâyeti"] = [ds if ds else "-" for ds in descs]

    solutions = []
    for pl, tpl, at, rq in zip(plans, tr_plans, atypes, reqs):
        p_txt = tpl.strip() if (tr_active and tpl.strip()) else pl.strip()
        a_txt = at.strip()
        if p_txt:
            solutions.append(f"{a_txt}: {p_txt}" if a_txt else p_txt)
        elif a_txt:
            solutions.append(a_txt)
        elif rq.strip():
            solutions.append(rq.strip())
        else:
            solutions.append("Teknik servis incelemesi / Çözüm bekleniyor")
    df["Üretilen Çözüm"] = solutions

    # Tek sütunlu hızlı arama indeksi (tüm tabloyu her aramada str'ye çevirmek yerine)
    df["_search_blob"] = [
        f"{cno} {cu} {pr} {mg} {od} {ds} {td} {pl} {tp} {fn} {rc} {ag} {aa} {vl}".lower()
        for cno, cu, pr, mg, od, ds, td, pl, tp, fn, rc, ag, aa, vl in zip(
            cnos, custs, prods, model_groups, ords, descs, tr_descs, plans, tr_plans, fnds, rcs,
            df["Arıza Grubu"].astype(str).tolist(),
            df["Alt Arıza Türü"].astype(str).tolist(),
            df["Şikâyet Doğruluğu"].astype(str).tolist(),
        )
    ]
    return df


def _svg_data_uri(svg_str: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg_str.encode("utf-8")).decode("ascii")


def render():
    global _TR_COLS_READY
    if not _TR_COLS_READY:
        ensure_translation_columns()
        _TR_COLS_READY = True

    srch_stroke = "#A8B5C5" if is_dark_mode() else "#3b5984"
    search_svg = _svg_data_uri(
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='{srch_stroke}' stroke-width='2.1' stroke-linecap='round' stroke-linejoin='round'>"
        "<circle cx='11' cy='11' r='7'/><path d='m20 20-3.8-3.8'/></svg>"
    )
    excel_svg = _svg_data_uri(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none'>"
        "<rect x='3' y='3' width='18' height='18' rx='3.5' fill='#16a34a'/>"
        "<path d='M8.5 8.2 15.5 15.8M15.5 8.2 8.5 15.8' stroke='#ffffff' stroke-width='2.3' stroke-linecap='round'/></svg>"
    )
    trash_svg = _svg_data_uri(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#dc2626' stroke-width='2.1' stroke-linecap='round' stroke-linejoin='round'>"
        "<path d='M3 6h18'/><path d='M8 6V4a1.5 1.5 0 0 1 1.5-1.5h5A1.5 1.5 0 0 1 16 4v2'/>"
        "<path d='M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6'/><path d='M10 11v6M14 11v6'/></svg>"
    )
    check_gray_svg = _svg_data_uri(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#7c8ea8' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'>"
        "<path d='m5 12.5 4.5 4.5L19 7.5'/></svg>"
    )
    check_white_svg = _svg_data_uri(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#ffffff' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'>"
        "<path d='m5 12.5 4.5 4.5L19 7.5'/></svg>"
    )

    css = f"""<style>
        /* Şikâyet Listesi sayfa arka planı */
        [data-testid="stAppViewContainer"]:has(.sl-page-root) {{
            background:
                radial-gradient(ellipse 68% 48% at 88% 4%, rgba(203, 224, 252, 0.55) 0%, rgba(230, 241, 254, 0.25) 52%, transparent 78%),
                radial-gradient(ellipse 55% 45% at 96% 92%, rgba(214, 231, 253, 0.45) 0%, transparent 70%),
                linear-gradient(180deg, #f4f8fe 0%, #eff5fd 100%) !important;
        }}
        [data-testid="stAppViewContainer"]:has(.sl-page-root) [data-testid="stHeaderActionElements"] {{
            display: none !important;
        }}

        /* Üst Başlık Alanı */
        .sl-page-header {{
            display: flex;
            align-items: center;
            gap: 15px;
            margin: 0 0 16px 0;
            padding: 2px 0 4px 0;
        }}
        .sl-header-badge {{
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
        }}
        .sl-header-badge svg {{ width: 28px; height: 28px; }}
        .sl-header-title {{
            font-size: 1.9rem !important;
            font-weight: 800 !important;
            color: #0b2447 !important;
            letter-spacing: -0.55px !important;
            line-height: 1.12 !important;
            margin: 0 !important;
            padding: 0 !important;
        }}
        .sl-header-sub {{
            font-size: 0.92rem !important;
            font-weight: 500 !important;
            color: #5a7194 !important;
            margin: 3px 0 0 0 !important;
        }}

        /* KART 1: Filtre ve Araç Çubuğu Kartı */
        .st-key-sl_filter_card {{
            background: #ffffff !important;
            border: 1px solid #dbe7f7 !important;
            border-radius: 18px !important;
            padding: 18px 22px 14px 22px !important;
            box-shadow: 0 10px 28px rgba(15, 52, 108, 0.055) !important;
            margin-bottom: 16px !important;
        }}
        .sl-fld-lbl {{
            display: inline-flex;
            align-items: center;
            gap: 7px;
            font-size: 13.5px;
            font-weight: 700;
            color: #0f294d;
            margin-bottom: 6px;
            line-height: 1.2;
        }}
        .sl-fld-lbl svg {{ width: 16px; height: 16px; flex: 0 0 16px; color: #2563eb; }}
        .st-key-sl_filter_card [data-testid="stTextInput"] [data-baseweb="input"],
        .st-key-sl_filter_card [data-testid="stSelectbox"] [data-baseweb="select"] > div {{
            background-color: #f3f7fd !important;
            border: 1px solid #dce6f5 !important;
            border-radius: 10px !important;
            min-height: 42px !important;
            box-shadow: none !important;
            transition: border-color 0.16s ease, box-shadow 0.16s ease !important;
        }}
        .st-key-sl_filter_card [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
        .st-key-sl_filter_card [data-testid="stSelectbox"] [data-baseweb="select"] > div:focus-within {{
            border-color: #2563eb !important;
            background-color: #f9fbff !important;
            box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.11) !important;
        }}
        .st-key-sl_filter_card [data-testid="stTextInput"] [data-baseweb="base-input"] {{
            background: transparent !important;
            border: 0 !important;
        }}
        .st-key-sl_filter_card [data-testid="stTextInput"] input {{
            background-color: transparent !important;
            border: 0 !important;
            color: #0f294d !important;
            font-size: 13.5px !important;
            font-weight: 500 !important;
            padding-left: 13px !important;
            padding-right: 36px !important;
            background-image: url("{search_svg}") !important;
            background-repeat: no-repeat !important;
            background-position: right 12px center !important;
            background-size: 16px 16px !important;
        }}
        .st-key-sl_filter_card [data-testid="stTextInput"] input::placeholder {{
            color: #6b7f9e !important;
            font-weight: 400 !important;
        }}
        .st-key-sl_filter_card [data-testid="stSelectbox"] [data-baseweb="select"] span,
        .st-key-sl_filter_card [data-testid="stSelectbox"] [data-baseweb="select"] div {{
            color: #0f294d !important;
            font-size: 13.5px !important;
            font-weight: 600 !important;
        }}
        .sl-card-sep {{
            height: 1px;
            background: #ebf1fa;
            margin: 12px 0 11px 0;
        }}

        /* Araç Çubuğu Satırı */
        .sl-toolbar-info {{
            display: flex;
            align-items: center;
            gap: 9px;
            font-size: 13.5px;
            font-weight: 600;
            color: #162f54;
            min-height: 40px;
        }}
        .sl-toolbar-info .sl-info-dot {{
            width: 20px; height: 20px; flex: 0 0 20px; border-radius: 50%;
            background: #2563eb; color: #ffffff;
            display: inline-flex; align-items: center; justify-content: center;
            font-size: 12px; font-weight: 800; font-family: Georgia, serif;
        }}
        .sl-toolbar-info.del-active {{ color: #b91c1c; }}
        .sl-toolbar-info.del-active .sl-info-dot {{ background: #dc2626; }}

        .st-key-sl_toggle_wrap {{
            display: flex;
            align-items: center;
            justify-content: flex-end;
            border-right: 1px solid #e2ebf6;
            padding-right: 14px;
            min-height: 40px;
        }}
        .st-key-sl_toggle_wrap [data-testid="stCheckbox"] label p {{
            font-size: 13.5px !important;
            font-weight: 700 !important;
            color: #162f54 !important;
        }}

        /* Yeşil Çerçeveli Excel Butonu (Hazırla ve İndir — Birebir Aynı Tasarım) */
        .st-key-sl_excel_btn_wrap [data-testid="stDownloadButton"] button,
        .st-key-sl_excel_btn_wrap .stButton > button {{
            border: 1.5px solid #22a05b !important;
            background: #f6fef9 !important;
            color: #137940 !important;
            border-radius: 10px !important;
            min-height: 40px !important;
            padding: 6px 14px !important;
            box-shadow: 0 2px 8px rgba(22, 163, 74, 0.08) !important;
            transition: all 0.16s ease !important;
        }}
        .st-key-sl_excel_btn_wrap [data-testid="stDownloadButton"] button:hover,
        .st-key-sl_excel_btn_wrap .stButton > button:hover {{
            background: #ebfdf2 !important;
            border-color: #15803d !important;
            box-shadow: 0 4px 12px rgba(22, 163, 74, 0.16) !important;
        }}
        .st-key-sl_excel_btn_wrap [data-testid="stDownloadButton"] button p,
        .st-key-sl_excel_btn_wrap .stButton > button p {{
            color: #137940 !important;
            font-weight: 700 !important;
            font-size: 13.5px !important;
            display: inline-flex !important;
            align-items: center !important;
            gap: 8px !important;
            margin: 0 !important;
        }}
        .st-key-sl_excel_btn_wrap [data-testid="stDownloadButton"] button p::before,
        .st-key-sl_excel_btn_wrap .stButton > button p::before {{
            content: "";
            display: inline-block;
            width: 18px;
            height: 18px;
            background-image: url("{excel_svg}");
            background-size: contain;
            background-repeat: no-repeat;
            background-position: center;
        }}

        /* KART 2: Tablo Kartı */
        .st-key-sl_table_card {{
            background: #ffffff !important;
            border: 1px solid #dbe7f7 !important;
            border-radius: 18px !important;
            padding: 14px 16px 12px 16px !important;
            box-shadow: 0 10px 30px rgba(15, 52, 108, 0.058) !important;
            margin-bottom: 16px !important;
        }}
        .st-key-sl_table_card [data-testid="stDataFrame"] {{
            --gdg-bg-header: #e8f1fd !important;
            --gdg-bg-header-has-focus: #dce9fc !important;
            --gdg-bg-header-hovered: #e0ecfc !important;
            --gdg-text-header: #0d264a !important;
            --gdg-bg-cell: #ffffff !important;
            --gdg-bg-cell-medium: #f8fbff !important;
            --gdg-border-color: #e7eff9 !important;
            --gdg-horizontal-border-color: #e7eff9 !important;
            --gdg-accent-color: #2563eb !important;
            --gdg-accent-light: rgba(37, 99, 235, 0.12) !important;
            border: 1px solid #dfeaf8 !important;
            border-radius: 12px !important;
            overflow: hidden !important;
        }}
        .sl-table-footer {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 6px 12px;
            padding: 8px 4px 2px 4px;
            font-size: 12.8px;
            font-weight: 600;
            color: #284369;
        }}
        @media (max-width: 1180px) {{
            .st-key-sl_toggle_wrap {{
                border-right: none;
                justify-content: flex-start;
                padding-right: 0;
            }}
        }}
        .sl-table-scroll-hint {{ font-size: 12px; font-weight: 500; color: #647b9c; }}

        /* KART 3: Şikâyet Kaydı Silme Kartı */
        .st-key-sl_delete_card {{
            background: #ffffff !important;
            border: 1px solid #dbe7f7 !important;
            border-radius: 18px !important;
            padding: 20px 24px 18px 24px !important;
            box-shadow: 0 10px 28px rgba(15, 52, 108, 0.055) !important;
        }}
        .sl-del-hdr {{ display: flex; align-items: flex-start; gap: 14px; margin-bottom: 12px; }}
        .sl-del-badge {{
            width: 42px; height: 42px; flex: 0 0 42px; border-radius: 50%;
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
            box-shadow: 0 6px 16px rgba(37, 99, 235, 0.26);
            display: flex; align-items: center; justify-content: center; color: #ffffff; margin-top: 2px;
        }}
        .sl-del-badge svg {{ width: 20px; height: 20px; }}
        .sl-del-title {{ font-size: 1.06rem; font-weight: 800; color: #0b2447; line-height: 1.25; margin: 0 0 3px 0; }}
        .sl-del-sub {{ font-size: 0.85rem; font-weight: 400; color: #5b7192; line-height: 1.45; margin: 0; }}

        .st-key-sl_btn_open_del_wrap button {{
            border: 1.5px solid #f87171 !important;
            background: #fff8f8 !important;
            color: #dc2626 !important;
            border-radius: 11px !important;
            min-height: 44px !important;
            box-shadow: 0 2px 8px rgba(220, 38, 38, 0.06) !important;
            transition: all 0.16s ease !important;
        }}
        .st-key-sl_btn_open_del_wrap button:hover {{
            background: #fef2f2 !important;
            border-color: #dc2626 !important;
            box-shadow: 0 4px 12px rgba(220, 38, 38, 0.13) !important;
        }}
        .st-key-sl_btn_open_del_wrap button p {{
            color: #dc2626 !important;
            font-weight: 700 !important;
            font-size: 13.5px !important;
            display: inline-flex !important;
            align-items: center !important;
            gap: 8px !important;
            margin: 0 !important;
        }}
        .st-key-sl_btn_open_del_wrap button p::before {{
            content: ""; display: inline-block; width: 17px; height: 17px;
            background-image: url("{trash_svg}"); background-size: contain; background-repeat: no-repeat; background-position: center;
        }}

        .st-key-sl_delete_card [data-testid="stMultiSelect"] [data-baseweb="select"] > div,
        .st-key-sl_delete_card [data-testid="stTextInput"] [data-baseweb="input"] {{
            background-color: #f1f5fc !important;
            border: 1px solid #dbe5f3 !important;
            border-radius: 11px !important;
            min-height: 44px !important;
            box-shadow: none !important;
        }}
        .st-key-sl_pop_del_wrap [data-testid="stPopover"] > div > button {{
            border-radius: 11px !important;
            min-height: 44px !important;
            border: 1px solid #d8e2f0 !important;
            background: #edf2f9 !important;
            color: #6b7e99 !important;
            font-weight: 700 !important;
            box-shadow: none !important;
        }}
        .st-key-sl_pop_del_wrap [data-testid="stPopover"] > div > button:not(:disabled) {{
            background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%) !important;
            border-color: #dc2626 !important;
            color: #ffffff !important;
            box-shadow: 0 6px 16px rgba(220, 38, 38, 0.22) !important;
        }}
        .st-key-sl_pop_del_wrap [data-testid="stPopover"] > div > button p {{
            display: inline-flex !important; align-items: center !important; gap: 7px !important;
            font-weight: 700 !important; font-size: 13.5px !important; margin: 0 !important;
        }}
        .st-key-sl_pop_del_wrap [data-testid="stPopover"] > div > button:disabled p {{ color: #7b8da8 !important; }}
        .st-key-sl_pop_del_wrap [data-testid="stPopover"] > div > button:disabled p::before {{
            content: ""; display: inline-block; width: 15px; height: 15px;
            background-image: url("{check_gray_svg}"); background-size: contain; background-repeat: no-repeat;
        }}
        .st-key-sl_pop_del_wrap [data-testid="stPopover"] > div > button:not(:disabled) p {{ color: #ffffff !important; }}
        .st-key-sl_pop_del_wrap [data-testid="stPopover"] > div > button:not(:disabled) p::before {{
            content: ""; display: inline-block; width: 15px; height: 15px;
            background-image: url("{check_white_svg}"); background-size: contain; background-repeat: no-repeat;
        }}
    </style>"""
    st.markdown(css, unsafe_allow_html=True)

    # Üst Sayfa Başlığı
    header_html = (
        '<div class="sl-page-root sl-page-header">'
        '<div class="sl-header-badge">'
        '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="5" y="3.5" width="14" height="17.5" rx="2.5"/>'
        '<path d="M9 3.5h6v2.2a1 1 0 0 1-1 1h-4a1 1 0 0 1-1-1V3.5Z" fill="currentColor" fill-opacity="0.25"/>'
        '<path d="m8.5 10.5 1.4 1.4 2.6-2.6"/><path d="M14.5 10.5h2"/>'
        '<path d="m8.5 15.2 1.4 1.4 2.6-2.6"/><path d="M14.5 15.2h2"/>'
        '</svg>'
        '</div>'
        '<div>'
        '<h1 class="sl-header-title">Şikâyet Listesi</h1>'
        '<p class="sl-header-sub">Tüm şikâyetlerinizi görüntüleyin ve yönetin</p>'
        '</div>'
        '</div>'
    )
    st.markdown(header_html, unsafe_allow_html=True)

    if st.session_state.get("complaint_deleted_msg"):
        st.success(st.session_state.pop("complaint_deleted_msg"))

    tr_active = is_translation_enabled()
    cache_token = get_complaints_cache_token()
    all_models_tuple = tuple(get_model_numbers(include_inactive=True))
    df_all = _prepare_list_df_cached(cache_token, all_models_tuple, tr_active)
    if df_all.empty:
        st.info("Kayıt bulunamadı.")
        return

    user_role = ((st.session_state.get("user") or {}).get("role") or "")
    can_delete = user_role in ("Yönetici", "Kalite")

    if "bulk_delete_mode" not in st.session_state or not can_delete:
        st.session_state.bulk_delete_mode = False
    if "selected_delete_ids" not in st.session_state:
        st.session_state.selected_delete_ids = set()

    urun_listesi = ["Tümü"] + sorted(df_all["Model Grubu"].dropna().unique().tolist())
    dogruluk_listesi = ["Tümü", "Şikâyet Doğru", "Şikâyet Yanlış", "İnceleme Yapılıyor", "Çözüm Belirtilmemiş"]

    icon_search = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.8-3.8"/></svg>'
    icon_cube = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/><path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/></svg>'
    icon_shield = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.5 19.5 5.8v5.6c0 5-3.4 8.8-7.5 10.6-4.1-1.8-7.5-5.6-7.5-10.6V5.8L12 2.5Z"/><path d="m8.8 12 2.2 2.2 4.4-4.4"/></svg>'
    icon_cog = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.08a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.08a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>'
    icon_tag = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12.6 2.6a2 2 0 0 0-1.4-.6H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.7 8.7a2 2 0 0 0 2.8 0l7.2-7.2a2 2 0 0 0 0-2.8Z"/><circle cx="7.5" cy="7.5" r="1.4" fill="currentColor"/></svg>'

    # --- KART 1: FİLTRELER VE ARAÇ ÇUBUĞU ---
    with st.container(key="sl_filter_card"):
        c1, c2, c3, c4, c5 = st.columns([1.48, 1.15, 1.15, 1.22, 1.22])
        with c1:
            st.markdown(f'<div class="sl-fld-lbl">{icon_search}<span>Ara</span></div>', unsafe_allow_html=True)
            q = st.text_input("Ara", placeholder="Şikâyet no, ürün veya açıklama...", label_visibility="collapsed", key="sl_q_input")
        with c2:
            st.markdown(f'<div class="sl-fld-lbl">{icon_cube}<span>Ürün Modeli</span></div>', unsafe_allow_html=True)
            prod_f = st.selectbox("Ürün Modeli", urun_listesi, label_visibility="collapsed", key="sl_prod_sel")
        with c3:
            st.markdown(f'<div class="sl-fld-lbl">{icon_shield}<span>Şikâyet Doğruluğu</span></div>', unsafe_allow_html=True)
            val_f = st.selectbox("Şikâyet Doğruluğu", dogruluk_listesi, label_visibility="collapsed", key="sl_val_sel")
        with c4:
            st.markdown(f'<div class="sl-fld-lbl">{icon_cog}<span>Ana Arıza Grubu</span></div>', unsafe_allow_html=True)
            group_f = st.selectbox("Ana Arıza Grubu", ["Tümü"] + list(FAILURE_GROUPS), label_visibility="collapsed", key="sl_grp_sel")
        with c5:
            relevant_subtypes = [x for x in ALL_SUBTYPES if group_f == "Tümü" or SUBTYPE_TO_GROUP[x] == group_f]
            st.markdown(f'<div class="sl-fld-lbl">{icon_tag}<span>Alt Arıza Türü</span></div>', unsafe_allow_html=True)
            cause_f = st.selectbox("Alt Arıza Türü", ["Tümü"] + relevant_subtypes, label_visibility="collapsed", key="sl_sub_sel")

        df = df_all
        if q:
            df = df[df["_search_blob"].str.contains(q.strip().lower(), regex=False, na=False)]
        if prod_f != "Tümü":
            df = df[df["Model Grubu"] == prod_f]
        if val_f != "Tümü":
            df = df[df["Şikâyet Doğruluğu"] == val_f]
        if group_f != "Tümü":
            df = filter_failures(df, group_f)
        if cause_f != "Tümü":
            df = filter_failures(df, cause_f)

        display_cols = [
            "ID", "Şikâyet No", "Kayıt Tarihi", "Ürün", "Arıza Grubu", "Alt Arıza Türü",
            "Ek Bulgular", "Sınıflandırma Kaynağı", "Sınıflandırma Kanıtı",
            "Kök Neden Durumu", "Şikâyet Doğruluğu", "Müşteri Şikâyeti", "Üretilen Çözüm",
        ]
        show = df[display_cols]
        total_str = f"{len(show):,}".replace(",", ".")

        st.markdown('<div class="sl-card-sep"></div>', unsafe_allow_html=True)

        tb_left, tb_mid, tb_excel = st.columns([2.95, 1.25, 1.05])
        with tb_left:
            if st.session_state.bulk_delete_mode:
                st.markdown(
                    f'<div class="sl-toolbar-info del-active"><span class="sl-info-dot">!</span><span>Kayıt Silme Modu Açık: Tablodaki kutucukları işaretleyerek tekil veya toplu kayıt silebilirsiniz ({total_str} kayıt listeleniyor).</span></div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f'<div class="sl-toolbar-info"><span class="sl-info-dot">i</span><span>Detayını açmak için tablodaki satıra tıklayın ({total_str} kayıt listeleniyor).</span></div>',
                    unsafe_allow_html=True,
                )
        with tb_mid:
            if can_delete:
                with st.container(key="sl_toggle_wrap"):
                    st.session_state.bulk_delete_mode = st.toggle(
                        "Kayıt Silme Modu",
                        value=st.session_state.bulk_delete_mode,
                        key="tgl_bulk_delete_mode",
                        help="Açıldığında tablonun soluna seçim kutucukları eklenir ve birden fazla şikâyeti kolayca seçip silebilirsiniz.",
                    )
        with tb_excel:
            excel_sig = (cache_token, q, prod_f, val_f, group_f, cause_f, tr_active, len(show))
            with st.container(key="sl_excel_btn_wrap"):
                if st.session_state.get("sl_excel_ready_sig") == excel_sig and st.session_state.get("sl_excel_bytes"):
                    st.download_button(
                        label="Excel Dosyasını Kaydet",
                        data=st.session_state["sl_excel_bytes"],
                        file_name="Kalite360_Sikayet_Listesi.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        type="secondary",
                        use_container_width=True,
                        key="btn_dl_excel_ready",
                    )
                else:
                    if st.button("Excel Olarak İndir", type="secondary", use_container_width=True, key="btn_prep_excel"):
                        with st.spinner("Excel dosyası hazırlanıyor..."):
                            st.session_state["sl_excel_bytes"] = _build_excel_bytes(show.copy())
                            st.session_state["sl_excel_ready_sig"] = excel_sig
                        st.rerun()

    # --- KART 2: AŞAĞI KAYDIRILABİLİR TABLO KARTI ---
    with st.container(key="sl_table_card"):
        if st.session_state.bulk_delete_mode:
            visible_ids = [int(x) for x in show["ID"].tolist()]
            act1, act2, act3, act4 = st.columns([1.15, 1.15, 1.5, 1.4])
            with act1:
                if st.button("Listelenenlerin Tümünü Seç", use_container_width=True, key="btn_sel_all_visible"):
                    st.session_state.selected_delete_ids.update(visible_ids)
                    st.rerun()
            with act2:
                if st.button("Seçimi Temizle", use_container_width=True, key="btn_clear_sel_del"):
                    st.session_state.selected_delete_ids = set()
                    st.rerun()

            edit_df = show[["ID", "Şikâyet No", "Kayıt Tarihi", "Ürün", "Alt Arıza Türü", "Şikâyet Doğruluğu", "Müşteri Şikâyeti"]].copy()
            edit_df.insert(0, "Seç", edit_df["ID"].map(lambda i: int(i) in st.session_state.selected_delete_ids))

            edited = st.data_editor(
                edit_df,
                use_container_width=True,
                hide_index=True,
                height=475,
                disabled=["ID", "Şikâyet No", "Kayıt Tarihi", "Ürün", "Alt Arıza Türü", "Şikâyet Doğruluğu", "Müşteri Şikâyeti"],
                column_config={
                    "Seç": st.column_config.CheckboxColumn("Seç", help="Silmek istediğiniz kayıtları işaretleyin", default=False, width="small"),
                    "ID": st.column_config.NumberColumn("ID", width="small"),
                    "Şikâyet No": st.column_config.TextColumn("Şikâyet No", width="medium"),
                    "Kayıt Tarihi": st.column_config.TextColumn("Kayıt Tarihi", width="small"),
                    "Ürün": st.column_config.TextColumn("Ürün", width="small"),
                },
                key="editor_delete_complaints_table",
            )

            checked_visible = set(int(x) for x in edited.loc[edited["Seç"], "ID"].tolist())
            unchecked_visible = set(visible_ids) - checked_visible
            current_selected = (st.session_state.selected_delete_ids | checked_visible) - unchecked_visible
            st.session_state.selected_delete_ids = current_selected
            sel_count = len(current_selected)

            with act3:
                sel_col = ("#FCA5A5" if is_dark_mode() else "#dc2626") if sel_count else ("#A8B5C5" if is_dark_mode() else "#64748b")
                st.markdown(
                    f'<div style="padding-top:8px;font-size:13.5px;font-weight:700;color:{sel_col};">Seçilen Kayıt: {sel_count} adet</div>',
                    unsafe_allow_html=True,
                )
            with act4:
                with st.popover(f"Seçili Kayıtları Sil ({sel_count})", use_container_width=True, disabled=(sel_count == 0)):
                    st.markdown(f"**{sel_count} adet** şikâyet kaydı ve bağlı inceleme geçmişi kalıcı olarak silinecek.")
                    preview_nos = df[df["ID"].isin(list(current_selected)[:6])]["Şikâyet No"].tolist()
                    if preview_nos:
                        st.caption("Örnek kayıtlar: " + ", ".join(preview_nos) + (" ..." if sel_count > 6 else ""))
                    if st.button("Onayla ve Kalıcı Olarak Sil", type="primary", use_container_width=True, key="btn_confirm_bulk_del"):
                        current_user = (st.session_state.get("user") or {}).get("username", "")
                        deleted_cnt = delete_complaints(list(current_selected), user=current_user)
                        if st.session_state.get("detail_id") in current_selected:
                            st.session_state.detail_id = None
                        st.session_state.selected_delete_ids = set()
                        st.session_state.bulk_delete_mode = False
                        st.session_state["complaint_deleted_msg"] = f"Seçilen {deleted_cnt} adet şikâyet kaydı kalıcı olarak silindi."
                        st.rerun()

            st.markdown(
                f'<div class="sl-table-footer"><span>Toplam {total_str} kayıt</span><span class="sl-table-scroll-hint">Tüm kayıtlar tablo içinde aşağı kaydırılarak görüntülenebilir</span></div>',
                unsafe_allow_html=True,
            )
            return

        # Normal Liste Görünümü
        try:
            event = st.dataframe(
                show,
                use_container_width=True,
                hide_index=True,
                height=475,
                on_select="rerun",
                selection_mode="single-row",
            )
            selected_rows = event.selection.rows if hasattr(event, "selection") else []
            if selected_rows:
                st.session_state.detail_id = int(show.iloc[selected_rows[0]]["ID"])
                st.session_state.pending_page = "Şikâyet Detayı"
                st.rerun()
        except TypeError:
            st.dataframe(show, use_container_width=True, hide_index=True, height=475)
            selected = st.selectbox(
                "Detayı açılacak şikâyet",
                df["ID"].tolist(),
                format_func=lambda i: f"{df.loc[df['ID']==i,'Şikâyet No'].iloc[0]} · {df.loc[df['ID']==i,'Ürün'].iloc[0]}",
            )
            if st.button("Detay sayfasına git", type="primary"):
                st.session_state.detail_id = int(selected)
                st.session_state.pending_page = "Şikâyet Detayı"
                st.rerun()

        st.markdown(
            f'<div class="sl-table-footer"><span>Toplam {total_str} kayıt listeleniyor</span><span class="sl-table-scroll-hint">Tüm kayıtlar aşağı doğru kaydırılarak görüntülenebilir</span></div>',
            unsafe_allow_html=True,
        )

    # --- KART 3: ALT ŞİKÂYET KAYDI SİLME KARTI (YALNIZCA KALİTE VE YÖNETİCİ ROLLERİ) ---
    if not can_delete:
        return

    with st.container(key="sl_delete_card"):
        d_hdr1, d_hdr2 = st.columns([3.35, 1.35])
        with d_hdr1:
            bolt_html = (
                '<div class="sl-del-hdr">'
                '<div class="sl-del-badge">'
                '<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M13 2 4.5 13.2h6.3L9.8 22 19.5 10.4h-6.4L13 2Z"/></svg>'
                '</div>'
                '<div>'
                '<div class="sl-del-title">Şikâyet Kaydı Silme</div>'
                '<p class="sl-del-sub">Şikâyet numarası ile doğrudan arayıp silebilir veya tablodan kutucuklarla çoklu seçim yapmak için sağdaki butonu kullanabilirsiniz.</p>'
                '</div>'
                '</div>'
            )
            st.markdown(bolt_html, unsafe_allow_html=True)
        with d_hdr2:
            with st.container(key="sl_btn_open_del_wrap"):
                if st.button("Tablodan Kutucukla Seçerek Sil", use_container_width=True, key="btn_open_table_del_mode"):
                    st.session_state.bulk_delete_mode = True
                    st.rerun()

        if not show.empty:
            q_del0, q_del1, q_del2 = st.columns([1.25, 2.35, 1.10])
            with q_del0:
                del_search = st.text_input(
                    "Silinecek şikâyet ara",
                    placeholder="SK-2026-... veya ürün ara",
                    label_visibility="collapsed",
                    key="sl_quick_del_search",
                )

            existing_picked = [int(x) for x in st.session_state.get("multiselect_delete_complaints", [])]
            cand_df = df[df["_search_blob"].str.contains(del_search.strip().lower(), regex=False, na=False)] if del_search.strip() else df
            cand_head = cand_df.head(80)
            if existing_picked:
                picked_rows = df[df["ID"].isin(existing_picked)]
                cand_head = pd.concat([picked_rows, cand_head]).drop_duplicates(subset=["ID"])

            label_map = {
                int(rid): f"{cno} · {prd} · {dt} — {str(desc)[:55]}"
                for rid, cno, prd, dt, desc in zip(
                    cand_head["ID"].tolist(),
                    cand_head["Şikâyet No"].tolist(),
                    cand_head["Ürün"].tolist(),
                    cand_head["Kayıt Tarihi"].tolist(),
                    cand_head["Müşteri Şikâyeti"].tolist(),
                )
            }
            with q_del1:
                quick_selected = st.multiselect(
                    "Hızlı silinecek şikâyet(ler)i seçin",
                    options=list(label_map.keys()),
                    format_func=lambda x: label_map.get(x, str(x)),
                    placeholder="Listeden silinecek kayıtları seçin (sol kutudan arayabilirsiniz)...",
                    label_visibility="collapsed",
                    key="multiselect_delete_complaints",
                )
            with q_del2:
                q_cnt = len(quick_selected)
                with st.container(key="sl_pop_del_wrap"):
                    with st.popover(
                        f"Seçilenleri Sil ({q_cnt})" if q_cnt else "Seçilenleri Sil",
                        use_container_width=True,
                        disabled=(q_cnt == 0),
                    ):
                        st.markdown(f"Seçilen **{q_cnt} adet** şikâyet kaydını kalıcı olarak silmek istediğinize emin misiniz?")
                        if st.button("Evet, Kalıcı Olarak Sil", type="primary", use_container_width=True, key="btn_quick_delete_confirm"):
                            current_user = (st.session_state.get("user") or {}).get("username", "")
                            deleted_cnt = delete_complaints(quick_selected, user=current_user)
                            if st.session_state.get("detail_id") in quick_selected:
                                st.session_state.detail_id = None
                            st.session_state["complaint_deleted_msg"] = f"Seçilen {deleted_cnt} adet şikâyet kaydı kalıcı olarak silindi."
                            st.rerun()