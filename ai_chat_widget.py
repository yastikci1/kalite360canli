import base64
import json
from html import escape
import streamlit as st
import streamlit.components.v1 as components
from db import get_complaint, get_complaint_selector_options
from theme import is_dark_mode
from utils import (
    get_ollama_status,
    test_gemini_connection,
    DEFAULT_GEMINI_MODEL,
    _CACHED_GEMINI_MODELS,
    _clean_api_key,
)
from ai_response_drafter import (
    RESPONSE_PURPOSES, CHANNELS, TONES, LENGTHS,
    init_assistant_tables, get_company_settings, save_company_settings, load_user_chat_history,
    save_chat_message, clear_user_chat_history, save_draft_to_db, get_saved_drafts,
    is_user_authorized, inspect_complaint_context, generate_customer_response_draft,
)

_ASSISTANT_TABLES_READY = False


def _svg_uri(svg_xml: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg_xml.encode("utf-8")).decode("ascii")


def inject_custom_css(is_fullscreen: bool = False, qa_open: bool = False):
    dark = is_dark_mode()
    trash_stroke = "#FCA5A5" if dark else "#dc2626"
    fs_stroke = "#60A5FA" if dark else "#1d4ed8"

    trash_svg = _svg_uri(
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='{trash_stroke}' stroke-width='2.1' stroke-linecap='round' stroke-linejoin='round'>"
        "<path d='M3 6h18'/><path d='M8 6V4a1.5 1.5 0 0 1 1.5-1.5h5A1.5 1.5 0 0 1 16 4v2'/>"
        "<path d='M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6'/><path d='M10 11v6M14 11v6'/></svg>"
    )
    expand_svg = _svg_uri(
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='{fs_stroke}' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'>"
        "<polyline points='15 3 21 3 21 9'/><polyline points='9 21 3 21 3 15'/>"
        "<line x1='21' y1='3' x2='14' y2='10'/><line x1='3' y1='21' x2='10' y2='14'/></svg>"
    )
    compress_svg = _svg_uri(
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='{fs_stroke}' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'>"
        "<polyline points='4 14 10 14 10 20'/><polyline points='20 10 14 10 14 4'/>"
        "<line x1='14' y1='10' x2='21' y2='3'/><line x1='3' y1='21' x2='10' y2='14'/></svg>"
    )
    fs_icon_uri = compress_svg if is_fullscreen else expand_svg

    bg_surface = (
        "#121820"
        if dark
        else (
            "radial-gradient(ellipse 68% 48% at 88% 4%, rgba(203, 224, 252, 0.55) 0%, rgba(230, 241, 254, 0.24) 52%, transparent 78%),"
            "radial-gradient(ellipse 55% 45% at 96% 92%, rgba(214, 231, 253, 0.42) 0%, transparent 70%),"
            "linear-gradient(180deg, #f4f8fe 0%, #eff5fd 100%)"
        )
    )
    pop_text = "#F1F5F9" if dark else "#0f172a"
    pop_border = "#344354" if dark else "#cfe0f5"
    ta_bg = "#293746" if dark else "#ffffff"
    ta_fg = "#F1F5F9" if dark else "#0f294d"
    ta_border = "#344354" if dark else "#cbd5e1"

    if is_fullscreen:
        chat_h = "calc(100vh - 455px)" if qa_open else "calc(100vh - 290px)"
        popover_pos_css = f"""
        div[data-baseweb="popover"]:has(.k360-ai-pop-marker) {{
            position: fixed !important; top: 10px !important; left: 10px !important;
            right: 10px !important; bottom: 90px !important; transform: none !important;
            width: calc(100vw - 20px) !important; height: calc(100vh - 100px) !important;
            z-index: 999999 !important;
        }}
        div[data-baseweb="popover"]:has(.k360-ai-pop-marker) > div,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) {{
            background: {bg_surface} !important; color: {pop_text} !important;
            width: calc(100vw - 20px) !important; min-width: calc(100vw - 20px) !important;
            max-width: calc(100vw - 20px) !important; height: calc(100vh - 100px) !important;
            max-height: calc(100vh - 100px) !important; border-radius: 20px !important;
            border: 1px solid {pop_border} !important;
            box-shadow: 0 24px 60px rgba(15, 38, 74, 0.28), 0 4px 16px rgba(15, 38, 74, 0.12) !important;
            padding: 18px 24px !important; overflow-y: auto !important;
        }}"""
    else:
        chat_h = "calc(85vh - 420px)" if qa_open else "calc(85vh - 260px)"
        popover_pos_css = f"""
        div[data-baseweb="popover"]:has(.k360-ai-pop-marker) {{ z-index: 999999 !important; }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker),
        div[data-baseweb="popover"]:has(.k360-ai-pop-marker) > div {{
            background: {bg_surface} !important; color: {pop_text} !important;
            width: 54vw !important; min-width: min(600px, calc(100vw - 20px)) !important;
            max-width: calc(100vw - 20px) !important; height: 87vh !important;
            max-height: calc(100vh - 42px) !important; border-radius: 20px !important;
            border: 1px solid {pop_border} !important;
            box-shadow: 0 24px 58px rgba(15, 38, 74, 0.26), 0 4px 14px rgba(15, 38, 74, 0.12) !important;
            padding: 16px 20px !important; overflow-y: auto !important;
        }}"""

    st.markdown(f"""<style>
        /* Sağ Alt Yüzen AI Asistan Butonu (FAB) */
        div.element-container:has(.st-key-k360_ai_fab_wrap),
        div[data-testid="stElementContainer"]:has(.st-key-k360_ai_fab_wrap),
        .st-key-k360_ai_fab_wrap,
        .st-key-k360_ai_fab_wrap div[data-testid="stPopover"] {{
            position: fixed !important; bottom: 24px !important; right: 24px !important;
            width: 64px !important; height: 64px !important; z-index: 999990 !important;
            margin: 0 !important; padding: 0 !important;
        }}
        .st-key-k360_ai_fab_wrap div[data-testid="stPopover"] > div {{ width: 64px !important; height: 64px !important; }}
        .st-key-k360_ai_fab_wrap div[data-testid="stPopover"] button,
        .st-key-k360_ai_fab_wrap button[data-testid="stPopoverButton"] {{
            width: 64px !important; min-width: 64px !important; max-width: 64px !important;
            height: 64px !important; min-height: 64px !important; max-height: 64px !important;
            border-radius: 50% !important;
            background: linear-gradient(135deg, #2695E8 0%, #1d4ed8 100%) !important;
            color: #ffffff !important; border: 2px solid {"#344354" if dark else "#ffffff"} !important;
            box-shadow: 0 8px 24px rgba(37,99,235,0.42), 0 2px 6px rgba(15,38,74,0.18) !important;
            display: flex !important; align-items: center !important; justify-content: center !important;
            padding: 0 !important; margin: 0 !important; cursor: pointer !important;
            transition: transform 0.2s ease, box-shadow 0.2s ease !important;
        }}
        .st-key-k360_ai_fab_wrap div[data-testid="stPopover"] button:hover,
        .st-key-k360_ai_fab_wrap button[data-testid="stPopoverButton"]:hover {{
            transform: scale(1.08) !important;
            background: linear-gradient(135deg, #1d4ed8 0%, #1e3a8a 100%) !important;
        }}
        .st-key-k360_ai_fab_wrap div[data-testid="stPopover"] button p,
        .st-key-k360_ai_fab_wrap button[data-testid="stPopoverButton"] p {{
            font-size: 28px !important; line-height: 1 !important; margin: 0 !important; padding: 0 !important;
        }}
        .st-key-k360_ai_fab_wrap div[data-testid="stPopover"] button svg,
        .st-key-k360_ai_fab_wrap button[data-testid="stPopoverButton"] svg {{ display: none !important; }}
        {popover_pos_css}

        /* Üst Başlık Alanı */
        .k360-ai-hdr-wrap {{
            display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
        }}
        .k360-ai-hdr-badge {{
            width: 42px; height: 42px; flex: 0 0 42px; border-radius: 12px;
            background: linear-gradient(135deg, #2695E8 0%, #1d4ed8 100%);
            box-shadow: 0 6px 16px rgba(37, 99, 235, 0.25), inset 0 1px 1px rgba(255, 255, 255, 0.28);
            display: inline-flex; align-items: center; justify-content: center; color: #ffffff;
        }}
        .k360-ai-hdr-badge svg {{ width: 22px; height: 22px; }}
        .k360-ai-hdr-title {{
            font-size: 1.24rem; font-weight: 800; color: #0b2447;
            letter-spacing: -0.02em; line-height: 1.15; margin: 0;
            display: flex; align-items: center; gap: 9px; flex-wrap: wrap;
        }}
        .k360-ai-hdr-sub {{
            font-size: 0.78rem; font-weight: 500; color: #5a7194; margin: 2px 0 0 0;
        }}
        .k360-qa-hdr {{
            font-size: 12px; font-weight: 800; color: #0b2447; margin-bottom: 6px;
        }}
        .k360-ai-status-pill {{
            display: inline-flex; align-items: center; gap: 6px;
            padding: 3.5px 11px; border-radius: 999px; font-size: 11.5px; font-weight: 700;
            letter-spacing: 0.01em;
        }}
        .k360-ai-status-pill.ready {{
            background: #ecfdf5; border: 1px solid #a7f3d0; color: #065f46;
        }}
        .k360-ai-status-pill.fallback {{
            background: #fef3c7; border: 1px solid #fde68a; color: #92400e;
        }}
        .k360-ai-status-dot {{
            width: 7.5px; height: 7.5px; border-radius: 50%; display: inline-block;
        }}
        .k360-ai-status-pill.ready .k360-ai-status-dot {{ background: #22C55E; }}
        .k360-ai-status-pill.fallback .k360-ai-status-dot {{ background: #F59E0B; }}

        /* Küçült / Tam Ekran Butonu */
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_toggle_ai_fullscreen button {{
            border-radius: 11px !important; min-height: 38px !important;
            background: linear-gradient(180deg, #ffffff 0%, #eff6ff 100%) !important;
            border: 1.5px solid #93c5fd !important; color: #1d4ed8 !important;
            box-shadow: 0 3px 10px rgba(37, 99, 235, 0.08) !important;
            transition: all 0.16s ease !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_toggle_ai_fullscreen button:hover {{
            background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%) !important;
            border-color: #3b82f6 !important;
            box-shadow: 0 5px 14px rgba(37, 99, 235, 0.16) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_toggle_ai_fullscreen button p {{
            color: #1d4ed8 !important; font-weight: 700 !important; font-size: 13px !important;
            display: inline-flex !important; align-items: center !important; gap: 7px !important; margin: 0 !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_toggle_ai_fullscreen button p::before {{
            content: ""; display: inline-block; width: 15px; height: 15px;
            background-image: url("{fs_icon_uri}"); background-size: contain; background-repeat: no-repeat;
        }}

        /* Hızlı (Lazy) Segmented Pill Sekme Barı */
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-k360_ai_seg_tabs {{
            background: #e9f2fc !important;
            border: 1px solid #d4e3f6 !important;
            border-radius: 14px !important;
            padding: 6px !important;
            margin-top: 6px !important;
            margin-bottom: 12px !important;
            box-shadow: inset 0 1px 3px rgba(15, 38, 74, 0.05) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-k360_ai_seg_tabs [data-testid="stHorizontalBlock"] {{
            gap: 8px !important;
            flex-wrap: nowrap !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-k360_ai_seg_tabs button[kind="secondary"] {{
            border-radius: 10px !important;
            min-height: 38px !important;
            padding: 8px 10px !important;
            background: #ffffff !important;
            border: 1px solid #d4e3f6 !important;
            color: #1e3a5f !important;
            font-size: 0.84rem !important;
            font-weight: 700 !important;
            box-shadow: 0 2px 6px rgba(15, 38, 74, 0.04) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-k360_ai_seg_tabs button[kind="secondary"]:hover {{
            background: #eff6ff !important;
            border-color: #93c5fd !important;
            color: #1d4ed8 !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-k360_ai_seg_tabs button[kind="primary"] {{
            border-radius: 10px !important;
            min-height: 38px !important;
            padding: 8px 10px !important;
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
            border: 1px solid #1d4ed8 !important;
            color: #ffffff !important;
            font-size: 0.84rem !important;
            font-weight: 750 !important;
            box-shadow: 0 6px 14px rgba(37, 99, 235, 0.28) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-k360_ai_seg_tabs button[kind="primary"] p {{
            color: #ffffff !important;
            font-weight: 750 !important;
        }}

        /* AI Aktif Toggle */
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stCheckbox"] label p {{
            font-size: 13px !important; font-weight: 700 !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) label[data-baseweb="checkbox"]:has(input:checked) > div:first-child {{
            background-color: #2695E8 !important; border-color: #2695E8 !important;
        }}

        /* Temizle Butonu */
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_clear_ai_chat button {{
            border-radius: 10px !important; min-height: 36px !important;
            border: 1.5px solid #f87171 !important;
            background: linear-gradient(180deg, #fffafa 0%, #fef2f2 100%) !important;
            color: #dc2626 !important;
            box-shadow: 0 2px 8px rgba(220, 38, 38, 0.07) !important;
            transition: all 0.16s ease !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_clear_ai_chat button:hover {{
            background: #fee2e2 !important; border-color: #dc2626 !important;
            box-shadow: 0 4px 12px rgba(220, 38, 38, 0.15) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_clear_ai_chat button p {{
            color: #dc2626 !important; font-weight: 700 !important; font-size: 12.5px !important;
            display: inline-flex !important; align-items: center !important; gap: 6px !important; margin: 0 !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_clear_ai_chat button p::before {{
            content: ""; display: inline-block; width: 14px; height: 14px;
            background-image: url("{trash_svg}"); background-size: contain; background-repeat: no-repeat;
        }}

        /* Genel Popover İçi Butonlar */
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .stButton > button[kind="secondary"],
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .stDownloadButton > button[kind="secondary"] {{
            border-radius: 10px !important; font-size: 12.5px !important; font-weight: 700 !important;
            padding: 6px 10px !important; min-height: 36px !important; height: auto !important;
            background: #ffffff !important; color: #0f294d !important;
            border: 1px solid #cfe0f5 !important; width: 100% !important;
            box-shadow: 0 2px 6px rgba(15, 38, 74, 0.04) !important;
            transition: all 0.16s ease !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .stButton > button[kind="secondary"]:hover,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .stDownloadButton > button[kind="secondary"]:hover {{
            background: #eff6ff !important; border-color: #2563eb !important; color: #1d4ed8 !important;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.12) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .stButton > button[kind="primary"],
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .stDownloadButton > button[kind="primary"] {{
            border-radius: 10px !important; font-size: 12.5px !important; font-weight: 700 !important;
            padding: 6px 12px !important; min-height: 36px !important;
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
            color: #ffffff !important; border: none !important;
            box-shadow: 0 6px 16px rgba(37, 99, 235, 0.24) !important;
            transition: all 0.16s ease !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .stButton > button[kind="primary"]:hover,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .stDownloadButton > button[kind="primary"]:hover {{
            filter: brightness(1.06) !important;
            box-shadow: 0 8px 20px rgba(29, 78, 216, 0.32) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .stButton > button[kind="primary"] p,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .stDownloadButton > button[kind="primary"] p {{
            color: #ffffff !important; font-weight: 700 !important;
        }}

        /* Expander & Form Girdileri (-webkit-text-fill-color Korumalı) */
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stExpander"] {{
            background: #ffffff !important; border: 1px solid #dbe7f7 !important;
            border-radius: 14px !important; box-shadow: 0 4px 16px rgba(15, 52, 108, 0.045) !important;
            overflow: hidden !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stExpander"] summary {{
            color: #0b2447 !important; font-weight: 700 !important; font-size: 13.5px !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stTextInput"] [data-baseweb="input"],
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stSelectbox"] [data-baseweb="select"] > div,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stDateInput"] [data-baseweb="input"] {{
            background-color: #f3f7fd !important; border: 1px solid #dce6f5 !important;
            border-radius: 10px !important; box-shadow: none !important; color: #0f294d !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stTextArea"] [data-baseweb="textarea"],
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stTextArea"] [data-baseweb="base-input"] {{
            background-color: {ta_bg} !important;
            border-color: {ta_border} !important;
            border-radius: 11px !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stTextArea"] textarea {{
            background-color: {ta_bg} !important;
            border: 1px solid {ta_border} !important;
            border-radius: 11px !important;
            box-shadow: none !important;
            color: {ta_fg} !important;
            -webkit-text-fill-color: {ta_fg} !important;
            caret-color: #2695E8 !important;
            opacity: 1 !important;
            font-size: 13.6px !important;
            line-height: 1.6 !important;
            padding: 12px 14px !important;
            overflow-y: auto !important;
            resize: vertical !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stSelectbox"] [data-baseweb="select"] > div:focus-within,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stTextArea"] textarea:focus {{
            border-color: #2695E8 !important;
            box-shadow: 0 0 0 3px rgba(38, 149, 232, 0.16) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stRadio"] [role="radiogroup"] {{
            gap: 10px !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stRadio"] [role="radiogroup"] > label {{
            border: 1px solid #d8e5f6 !important; border-radius: 12px !important;
            padding: 8px 14px !important; background: #ffffff !important;
            box-shadow: 0 2px 8px rgba(15, 38, 74, 0.03) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stRadio"] [role="radiogroup"] > label:has(input:checked) {{
            border: 1.5px solid #2563eb !important;
            background: linear-gradient(135deg, #eff6ff 0%, #f8fbff 100%) !important;
        }}

        /* Sohbet Geçmişi Kartı */
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-ai_msg_scroll_box {{
            height: {chat_h} !important;
            min-height: 220px !important;
            max-height: calc(100vh - 220px) !important;
            background: #ffffff !important;
            border: 1px solid #dbe7f7 !important;
            border-radius: 16px !important;
            box-shadow: 0 8px 26px rgba(15, 52, 108, 0.05) !important;
            padding: 10px 14px !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) div[data-testid="stChatMessage"] {{
            background-color: #f8fbff !important; border: 1px solid #e2ecf8 !important;
            border-radius: 14px !important; padding: 12px 15px !important; margin-bottom: 10px !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
            background-color: #eff6ff !important; border: 1px solid #cfe1f8 !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) div[data-testid="stChatMessage"] table {{
            border-collapse: separate !important; border-spacing: 0 !important;
            border: 1px solid #dfeaf8 !important; border-radius: 10px !important; overflow: hidden !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) div[data-testid="stChatMessage"] th {{
            background-color: #e8f1fd !important; color: #0d264a !important; font-weight: 700 !important;
            border-bottom: 1px solid #d4e3f6 !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) div[data-testid="stChatMessage"] td {{
            background-color: #ffffff !important; border-bottom: 1px solid #edf2f9 !important;
        }}

        /* Birleşik Sohbet Yazma Barı */
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-chat_composer_bar {{
            background: #ffffff !important;
            border: 1.5px solid #c9ddf5 !important;
            border-radius: 999px !important;
            padding: 4px 8px !important;
            margin-top: 8px !important;
            box-shadow: 0 6px 18px rgba(15, 52, 108, 0.065) !important;
            transition: border-color 0.16s ease, box-shadow 0.16s ease !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-chat_composer_bar:focus-within {{
            border-color: #2563eb !important;
            box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12), 0 6px 18px rgba(15, 52, 108, 0.08) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-chat_composer_bar [data-testid="stHorizontalBlock"] {{
            flex-wrap: nowrap !important; align-items: center !important; gap: 6px !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-chat_composer_bar [data-testid="column"] {{
            min-width: 0 !important; display: flex !important; align-items: center !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-chat_composer_bar [data-testid="stForm"] {{
            border: none !important; padding: 0 !important; margin: 0 !important;
            background: transparent !important; width: 100% !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-chat_composer_bar [data-testid="stTextInput"] div[data-baseweb="input"] {{
            background: transparent !important; border: none !important; box-shadow: none !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-chat_composer_bar [data-testid="stTextInput"] input {{
            background: transparent !important; border: none !important; box-shadow: none !important;
            height: 38px !important; padding: 0 6px !important; font-size: 13.5px !important;
        }}

        /* Mavi Yuvarlak + ve ↑ Butonları */
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_toggle_qa button,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-chat_composer_bar [data-testid="stFormSubmitButton"] button {{
            width: 38px !important; min-width: 38px !important; max-width: 38px !important;
            height: 38px !important; min-height: 38px !important; max-height: 38px !important;
            border-radius: 50% !important;
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
            color: #ffffff !important; border: none !important;
            display: flex !important; align-items: center !important; justify-content: center !important;
            padding: 0 !important; margin: 0 auto !important;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.30) !important;
            transition: transform 0.15s ease, background 0.15s ease, box-shadow 0.15s ease !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_toggle_qa button:hover,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-chat_composer_bar [data-testid="stFormSubmitButton"] button:hover {{
            background: linear-gradient(135deg, #1d4ed8 0%, #1e40af 100%) !important;
            color: #ffffff !important; transform: scale(1.07) !important;
            box-shadow: 0 6px 16px rgba(29, 78, 216, 0.42) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-btn_toggle_qa button p,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-chat_composer_bar [data-testid="stFormSubmitButton"] button p {{
            color: #ffffff !important; font-size: 20px !important; font-weight: 700 !important;
            line-height: 1 !important; margin: 0 !important; padding: 0 !important;
        }}

        /* Açılır Hızlı Komutlar Kutusu */
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-qa_commands_panel {{
            background: #ffffff !important; border: 1px solid #dbe7f7 !important;
            border-radius: 16px !important; padding: 10px 12px !important; margin-top: 8px !important;
            box-shadow: 0 8px 22px rgba(15, 52, 108, 0.06) !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-qa_commands_panel .stButton > button {{
            background: #f3f7fd !important; border: 1px solid #d4e3f6 !important; color: #0f294d !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-qa_commands_panel .stButton > button:hover {{
            background: #e8f2fe !important; border-color: #2563eb !important; color: #1d4ed8 !important;
        }}

        /* Müşteri Geri Dönüşü Bilgi Şeridi ve Profesyonel Yanıt Editörü Kartı */
        .k360-ai-ctx-strip {{
            background: #ffffff; border: 1px solid #dbe7f7; border-radius: 12px;
            padding: 8px 13px; margin: 2px 0 8px 0;
            display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
            font-size: 12.2px; color: #334155; box-shadow: 0 3px 10px rgba(15, 52, 108, 0.04);
        }}
        .k360-ai-ctx-strip strong {{ color: #0b2447; }}
        .k360-ai-ctx-tag {{
            background: #eff6ff; border: 1px solid #cfe1f8; color: #1d4ed8;
            padding: 2px 8px; border-radius: 7px; font-weight: 700; font-size: 11.5px;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) .st-key-k360_draft_editor_card {{
            background: {"#222E3B" if dark else "#ffffff"} !important;
            border: 1.5px solid {"#344354" if dark else "#c9ddf5"} !important;
            border-radius: 16px !important;
            padding: 14px 16px 12px 16px !important;
            margin: 8px 0 10px 0 !important;
            box-shadow: {"0 8px 24px rgba(0,0,0,0.28)" if dark else "0 8px 24px rgba(15, 52, 108, 0.06)"} !important;
        }}
        .k360-draft-hdr {{
            display: flex; align-items: center; justify-content: space-between;
            gap: 10px; flex-wrap: wrap; margin-bottom: 8px;
        }}
        .k360-draft-hdr-title {{
            font-size: 0.98rem; font-weight: 800; color: {"#F1F5F9" if dark else "#0b2447"};
            display: inline-flex; align-items: center; gap: 7px; margin: 0;
        }}
        .k360-draft-chip {{
            display: inline-flex; align-items: center; gap: 5px;
            background: {"rgba(38, 149, 232, 0.18)" if dark else "#eff6ff"};
            border: 1px solid {"rgba(38, 149, 232, 0.42)" if dark else "#bfdbfe"};
            color: {"#7DD3FC" if dark else "#1d4ed8"};
            padding: 3px 9px; border-radius: 999px; font-size: 11.3px; font-weight: 750;
        }}
        .k360-draft-subj-bar {{
            background: {"#1B2531" if dark else "#f4f8fe"};
            border: 1px solid {"#344354" if dark else "#dbe7f7"};
            border-radius: 9px; padding: 6px 11px; margin-bottom: 8px;
            font-size: 12.2px; color: {"#F1F5F9" if dark else "#1e3a5f"};
            overflow-wrap: anywhere;
        }}
        .k360-draft-meta-bar {{
            background: {"#1B2531" if dark else "#f8fbff"};
            border: 1px solid {"#344354" if dark else "#dbe7f7"};
            border-radius: 10px; padding: 8px 12px; margin-top: 6px;
            display: flex; align-items: center; justify-content: space-between;
            gap: 8px 14px; flex-wrap: wrap;
            font-size: 12px; color: {"#A8B5C5" if dark else "#475569"};
        }}
        .k360-draft-meta-bar strong {{
            color: {"#F1F5F9" if dark else "#0b2447"};
        }}
    </style>""", unsafe_allow_html=True)


def render_copy_button(text_to_copy: str, key_suffix: str):
    dark = is_dark_mode()
    escaped = json.dumps(str(text_to_copy or ""))
    btn_bg = "#293746" if dark else "linear-gradient(180deg,#ffffff 0%,#eff6ff 100%)"
    btn_border = "#2695E8" if dark else "#93c5fd"
    btn_color = "#7DD3FC" if dark else "#1d4ed8"
    ok_bg = "rgba(34,197,94,0.20)" if dark else "#ecfdf5"
    ok_border = "#22C55E" if dark else "#16a34a"
    ok_color = "#86EFAC" if dark else "#15803d"

    components.html(f"""
        <div style="margin:0;padding:0;background:transparent;">
            <button id="copy_btn_{key_suffix}" type="button" style="width:100%;height:36px;border-radius:10px;border:1.5px solid {btn_border};background:{btn_bg};color:{btn_color};font-family:Inter,system-ui,-apple-system,sans-serif;font-size:12.5px;font-weight:700;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:6px;box-sizing:border-box;">
                📋 Kopyala
            </button>
        </div>
        <script>
        (function(){{
            const btn = document.getElementById("copy_btn_{key_suffix}");
            if (!btn) return;
            const payload = {escaped};
            function markSuccess() {{
                btn.innerText = "✓ Panoya Kopyalandı";
                btn.style.background = "{ok_bg}";
                btn.style.borderColor = "{ok_border}";
                btn.style.color = "{ok_color}";
                setTimeout(function() {{
                    btn.innerText = "📋 Kopyala";
                    btn.style.background = "{btn_bg}";
                    btn.style.borderColor = "{btn_border}";
                    btn.style.color = "{btn_color}";
                }}, 2200);
            }}
            function fallbackCopy(txt) {{
                const ta = document.createElement("textarea");
                ta.value = txt;
                ta.setAttribute("readonly", "");
                ta.style.position = "fixed";
                ta.style.left = "-9999px";
                document.body.appendChild(ta);
                ta.select();
                ta.setSelectionRange(0, txt.length);
                try {{ document.execCommand("copy"); markSuccess(); }} catch (e) {{}}
                document.body.removeChild(ta);
            }}
            btn.addEventListener("click", function() {{
                if (navigator.clipboard && navigator.clipboard.writeText) {{
                    navigator.clipboard.writeText(payload).then(markSuccess).catch(function() {{
                        fallbackCopy(payload);
                    }});
                }} else {{
                    fallbackCopy(payload);
                }}
            }});
        }})();
        </script>""", height=40)


def _sync_draft_ta_to_store(cid: int, ta_widget_key: str):
    """Kullanıcının metin editöründe yaptığı manuel değişiklikleri kalıcı session_state deposuna yazar."""
    store = st.session_state.setdefault("k360_draft_store", {})
    if cid in store and ta_widget_key in st.session_state:
        new_txt = str(st.session_state[ta_widget_key] or "")
        store[cid]["text"] = new_txt
        st.session_state[f"draft_editor_text_{cid}"] = new_txt


def _queue_draft_action(action_type: str, cid: int, **kwargs):
    """Buton tıklamalarını tek geçişte işlemek için aksiyon kuyruğuna kaydeder (ekstra rerun gerektirmez)."""
    payload = {"type": action_type, "cid": int(cid)}
    payload.update(kwargs)
    st.session_state["_k360_pending_draft_action"] = payload


def render_chat():
    global _ASSISTANT_TABLES_READY
    if "ai_chat_fullscreen" not in st.session_state:
        st.session_state.ai_chat_fullscreen = False
    if "use_ollama_ai" not in st.session_state:
        st.session_state.use_ollama_ai = True
    if "show_quick_commands" not in st.session_state:
        st.session_state.show_quick_commands = False
    if "ai_active_tab" not in st.session_state:
        st.session_state.ai_active_tab = "chat"

    is_fs = st.session_state.ai_chat_fullscreen
    qa_open = st.session_state.show_quick_commands
    inject_custom_css(is_fs, qa_open)

    if not _ASSISTANT_TABLES_READY:
        init_assistant_tables()
        _ASSISTANT_TABLES_READY = True

    user = st.session_state.get("user") or {}
    username = user.get("username", "misafir")

    if "ai_chat_history" not in st.session_state or st.session_state.get("ai_chat_user") != username:
        st.session_state.ai_chat_history = load_user_chat_history(username)
        st.session_state.ai_chat_user = username

    ollama_info = get_ollama_status()

    ai_chip_svg = (
        '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="6" y="6" width="12" height="12" rx="2"/>'
        '<path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 15h3M1 9h3M1 15h3"/>'
        '</svg>'
    )

    with st.container(key="k360_ai_fab_wrap"):
        with st.popover("🤖", help="Kalite360 Yapay Zekâ ve Müşteri İletişim Asistanı"):
            st.markdown('<span class="k360-ai-pop-marker" style="display:none;"></span>', unsafe_allow_html=True)
            hdr_c1, hdr_c2 = st.columns([7.4, 1.3] if is_fs else [4.2, 1.3])
            with hdr_c1:
                if ollama_info["available"] and st.session_state.use_ollama_ai:
                    eng_lbl = ollama_info["active_engine"]
                    mdl_lbl = (st.session_state.get("selected_ollama_model") if eng_lbl == "Ollama" else ollama_info["active_model"]) or ollama_info["active_model"]
                    status_pill = f'<span class="k360-ai-status-pill ready"><span class="k360-ai-status-dot"></span>{escape(str(eng_lbl))}: {escape(str(mdl_lbl))}</span>'
                else:
                    status_pill = '<span class="k360-ai-status-pill fallback"><span class="k360-ai-status-dot"></span>Yerleşik NLP (AI Ayarlarından Model Seçin)</span>'

                st.markdown(
                    f'<div class="k360-ai-hdr-wrap">'
                    f'<span class="k360-ai-hdr-badge">{ai_chip_svg}</span>'
                    f'<div><div class="k360-ai-hdr-title">Kalite360 AI Asistanı {status_pill}</div>'
                    f'<div class="k360-ai-hdr-sub">Canlı SQL &amp; RAG Destekli Kalite Mühendisi Yapay Zekâsı</div></div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            with hdr_c2:
                if st.button("Küçült" if is_fs else "Tam Ekran", key="btn_toggle_ai_fullscreen", help="Ekran boyutunu değiştir", use_container_width=True):
                    st.session_state.ai_chat_fullscreen = not is_fs
                    st.rerun()

            active_tab = st.session_state.ai_active_tab
            with st.container(key="k360_ai_seg_tabs"):
                tc1, tc2, tc3 = st.columns([1.0, 1.32, 1.0], gap="small")
                if tc1.button("💬 Sohbet & Analiz", key="btn_ai_tab_chat", type="primary" if active_tab == "chat" else "secondary", use_container_width=True):
                    st.session_state.ai_active_tab = "chat"
                    st.rerun()
                if tc2.button("✉️ Müşteri Geri Dönüşü Oluştur", key="btn_ai_tab_draft", type="primary" if active_tab == "draft" else "secondary", use_container_width=True):
                    st.session_state.ai_active_tab = "draft"
                    st.rerun()
                if tc3.button("🧩 6M & DÖF / 8D", key="btn_ai_tab_qe", type="primary" if active_tab == "qe" else "secondary", use_container_width=True):
                    st.session_state.ai_active_tab = "qe"
                    st.rerun()

            # --- SEKME 1: SOHBET & ANALİZ ---
            if active_tab == "chat":
                top_c1, top_c2, top_c3 = st.columns([3.2, 1.0, 0.9])
                top_c1.caption("Veritabanındaki tüm şikâyet, kök neden ve DÖF kayıtlarıyla anlık sohbet edin")
                st.session_state.use_ollama_ai = top_c2.toggle("AI Aktif", value=st.session_state.use_ollama_ai, key="tgl_ollama_mode")
                if top_c3.button("Temizle", key="btn_clear_ai_chat"):
                    clear_user_chat_history(username)
                    st.session_state.ai_chat_history = load_user_chat_history(username)
                    st.session_state.pop("ai_last_entities", None)
                    st.rerun()

                with st.expander("Yapay Zekâ Ayarları", expanded=not ollama_info["available"]):
                    saved_cfg = ollama_info.get("config", {})
                    prov_options = ["auto", "gemini", "openai_compat", "ollama"]
                    prov_labels = {
                        "auto": "Otomatik (Bulut API varsa onu, yoksa Yerel Ollama'yı kullan)",
                        "gemini": "Google Gemini API (Çok Yüksek Türkçe Zekâsı - Ücretsiz API Destekli)",
                        "openai_compat": "Groq / OpenAI / DeepSeek API (Llama-3.3-70B / GPT-4o Seviyesi)",
                        "ollama": "Yerel Ollama (İnternetsiz Bilgisayar Üzerinde Çalışır)"
                    }
                    curr_prov = saved_cfg.get("ai_provider", "auto")
                    if curr_prov not in prov_options:
                        curr_prov = "auto"
                    sel_prov = st.selectbox("Aktif Yapay Zekâ Motoru:", options=prov_options, index=prov_options.index(curr_prov), format_func=lambda x: prov_labels.get(x, x), key="ui_ai_provider_sel")

                    if sel_prov in ["gemini", "auto"]:
                        st.markdown("**1. Google Gemini Ayarları:**")
                        g_c1, g_c2 = st.columns([1.8, 1.2])
                        gem_key = g_c1.text_input("Gemini API Anahtarı (aistudio.google.com üzerinden alınır):", value=saved_cfg.get("gemini_api_key", ""), type="password", key="ui_gem_key")
                        avail_gem_models = _CACHED_GEMINI_MODELS.get(_clean_api_key(gem_key), []) or [
                            "gemini-3-flash-preview", "gemma-4-31b-it", "gemma-4-26b-a4b-it",
                            "gemini-flash-lite-latest", "gemini-2.5-flash-lite"
                        ]
                        curr_gem_mdl = saved_cfg.get("gemini_model", DEFAULT_GEMINI_MODEL)
                        if curr_gem_mdl not in avail_gem_models:
                            avail_gem_models = [curr_gem_mdl] + avail_gem_models
                        gem_mdl = g_c2.selectbox("Gemini Modeli (Anahtarınızda Açık Modeller):", options=avail_gem_models, index=avail_gem_models.index(curr_gem_mdl), key="ui_gem_mdl_select")
                        if st.button("Gemini Bağlantısını Test Et", key="btn_test_gem_conn", use_container_width=True):
                            ok_test, msg_test, avail_models = test_gemini_connection(gem_key, gem_mdl)
                            if ok_test:
                                st.success(f"✅ {msg_test}")
                            else:
                                st.error(f"❌ {msg_test}")
                                if avail_models:
                                    st.info(f"💡 Anahtarınızda açık olan modeller: `{', '.join(avail_models[:6])}`")
                    else:
                        gem_key, gem_mdl = saved_cfg.get("gemini_api_key", ""), saved_cfg.get("gemini_model", DEFAULT_GEMINI_MODEL)

                    if sel_prov == "openai_compat":
                        st.markdown("**2. Groq / OpenAI / DeepSeek API Ayarları:**")
                        o_c1, o_c2, o_c3 = st.columns([1.5, 1.5, 1])
                        oa_key = o_c1.text_input("API Key:", value=saved_cfg.get("openai_api_key", ""), type="password", key="ui_oa_key")
                        oa_url = o_c2.text_input("Base URL:", value=saved_cfg.get("openai_base_url", "https://api.groq.com/openai/v1"), key="ui_oa_url")
                        oa_mdl = o_c3.text_input("Model:", value=saved_cfg.get("openai_model", "llama-3.3-70b-versatile"), key="ui_oa_mdl")
                    else:
                        oa_key, oa_url, oa_mdl = saved_cfg.get("openai_api_key", ""), saved_cfg.get("openai_base_url", "https://api.groq.com/openai/v1"), saved_cfg.get("openai_model", "llama-3.3-70b-versatile")

                    if ollama_info["ollama_available"]:
                        sel_ol_mdl = st.selectbox("Yerel Ollama Modeli:", options=ollama_info["models"], index=ollama_info["models"].index(ollama_info["active_model"]) if ollama_info["active_model"] in ollama_info["models"] else 0, key="ui_ollama_mdl_sel")
                        st.session_state["selected_ollama_model"] = sel_ol_mdl
                    else:
                        sel_ol_mdl = saved_cfg.get("ollama_model", "qwen2.5:7b")

                    if st.button("Yapay Zekâ Motor Ayarlarını Kaydet", key="btn_save_ai_engine_cfg", type="primary", use_container_width=True):
                        save_company_settings({
                            "ai_ai_provider": sel_prov, "ai_gemini_api_key": gem_key.strip(),
                            "ai_gemini_model": gem_mdl.strip() or DEFAULT_GEMINI_MODEL, "ai_openai_api_key": oa_key.strip(),
                            "ai_openai_base_url": oa_url.strip(), "ai_openai_model": oa_mdl.strip(), "ai_ollama_model": sel_ol_mdl,
                        })
                        st.success("✅ Yapay Zekâ motor ayarları kaydedildi!")
                        st.rerun()

                box_px = (650 if is_fs else 485) if not qa_open else (475 if is_fs else 330)
                msg_container = st.container(height=box_px, border=True, key="ai_msg_scroll_box")
                with msg_container:
                    for msg in st.session_state.ai_chat_history:
                        with st.chat_message(msg["role"]):
                            st.markdown(msg["content"])

                c_prompt = None
                if qa_open:
                    with st.container(key="qa_commands_panel"):
                        st.markdown("<div class='k360-qa-hdr'>Hızlı Analiz &amp; Müşteri Yanıt Komutları</div>", unsafe_allow_html=True)
                        r1c1, r1c2 = st.columns(2)
                        if r1c1.button("En Çok Şikâyet", key="qa_1"): c_prompt = "Bu ay en çok hangi ürün için şikâyet aldık?"
                        if r1c2.button("En Sık Hatalar", key="qa_2"): c_prompt = "En sık karşılaşılan hata nedenlerini analiz et."
                        r2c1, r2c2 = st.columns(2)
                        if r2c1.button("6M Kök Neden", key="qa_3"): c_prompt = "Bu şikâyet için 6M kök neden analizi hazırla."
                        if r2c2.button("Açık & Gecikmiş DÖF", key="qa_4"): c_prompt = "Açık ve gecikmiş DÖF kayıtlarını listele."
                        r3c1, r3c2 = st.columns(2)
                        if r3c1.button("30 Günlük Trend", key="qa_5"): c_prompt = "Son 30 günlük şikâyet trendini değerlendir."
                        if r3c2.button("Geri Dönüş Hazırla", key="qa_6"): c_prompt = "Bu şikâyete uygun bir müşteri geri dönüş metni hazırla."
                        r4c1, r4c2 = st.columns(2)
                        if r4c1.button("İnceleme Sürüyor Maili", key="qa_7"): c_prompt = "Müşteriye incelemenin devam ettiğini bildiren bir e-posta yaz."
                        if r4c2.button("Eksik Bilgi Talep Et", key="qa_8"): c_prompt = "Müşteriden eksik teknik bilgileri talep eden bir mesaj oluştur."

                with st.container(key="chat_composer_bar"):
                    bar_c1, bar_c2 = st.columns([0.52, 6.48], gap="small")
                    with bar_c1:
                        toggle_symbol = "×" if qa_open else "+"
                        toggle_help = "Hızlı yanıt komutlarını gizle" if qa_open else "Hızlı yanıt komutlarını aç"
                        if st.button(toggle_symbol, key="btn_toggle_qa", help=toggle_help):
                            st.session_state.show_quick_commands = not qa_open
                            st.rerun()
                    with bar_c2:
                        with st.form("ai_chat_send_form", clear_on_submit=True):
                            in_col, btn_col = st.columns([6.0, 0.55], gap="small")
                            user_input = in_col.text_input(
                                "Mesaj",
                                placeholder="Bana istediğin gibi sor: 'Pareto analizi nedir?', 'Kök neden nedir?'...",
                                label_visibility="collapsed"
                            )
                            send_clicked = btn_col.form_submit_button("↑", help="Mesajı Gönder")

                active_prompt = c_prompt if c_prompt else (user_input.strip() if send_clicked and user_input.strip() else None)

                if active_prompt:
                    if c_prompt:
                        st.session_state.show_quick_commands = False
                    st.session_state.ai_chat_history.append({"role": "user", "content": active_prompt})
                    save_chat_message(username, "user", active_prompt)

                    with msg_container:
                        with st.chat_message("user"):
                            st.markdown(active_prompt)
                        with st.chat_message("assistant"):
                            spinner_txt = f"Kalite360 veritabanı ve {ollama_info['active_engine']} analiz ediyor..." if (ollama_info["available"] and st.session_state.use_ollama_ai) else "Kalite360 veritabanı değerlendiriliyor..."
                            with st.spinner(spinner_txt):
                                try:
                                    from ai_agent_engine import process_ai_query
                                    reply = process_ai_query(active_prompt, user)
                                except Exception as exc:
                                    reply = f"❌ İşlem sırasında bir hata oluştu: `{exc}`"
                                st.markdown(reply)

                    st.session_state.ai_chat_history.append({"role": "assistant", "content": reply})
                    save_chat_message(username, "assistant", reply)
                    st.rerun()

            # --- SEKME 2: MÜŞTERİ GERİ DÖNÜŞÜ OLUŞTUR (KALICI SESSION_STATE VE DOĞRUDAN EDİTÖR) ---
            elif active_tab == "draft":
                ok_auth, auth_msg = is_user_authorized(user)
                if not ok_auth:
                    st.error(f"🔒 {auth_msg}")
                    return

                id_list, label_map, _ = get_complaint_selector_options()
                if not id_list:
                    st.info("Sistemde henüz kayıtlı şikâyet bulunmuyor.")
                    return

                active_detail_id = st.session_state.get("detail_id")
                if active_detail_id and st.session_state.get("_last_synced_detail_id") != active_detail_id:
                    st.session_state["draft_selected_cid"] = int(active_detail_id)
                    st.session_state["_last_synced_detail_id"] = int(active_detail_id)

                default_cid = st.session_state.get("draft_selected_cid")
                if default_cid not in id_list:
                    default_cid = int(active_detail_id) if (active_detail_id and int(active_detail_id) in id_list) else id_list[0]

                selected_cid = st.selectbox(
                    "Şikâyet Kaydı (Detay sayfasından otomatik seçilir):",
                    options=id_list,
                    index=id_list.index(default_cid),
                    format_func=lambda x: label_map.get(x, str(x)),
                    key="draft_cid_selectbox",
                )
                cid = int(selected_cid)
                st.session_state["draft_selected_cid"] = cid
                current_item = get_complaint(cid)
                if not current_item:
                    st.warning("Seçilen şikâyet kaydı okunamadı.")
                    return
                ctx_preview = inspect_complaint_context(current_item)

                st.markdown(
                    f'<div class="k360-ai-ctx-strip">'
                    f'<span><strong>Müşteri:</strong> {escape(str(ctx_preview["customer"]))}</span>'
                    f'<span><strong>Durum:</strong> <span class="k360-ai-ctx-tag">{escape(str(ctx_preview["status"]))}</span></span>'
                    f'<span><strong>Öncelik:</strong> <span class="k360-ai-ctx-tag">{escape(str(ctx_preview["priority"]))}</span></span>'
                    f'<span><strong>Önerilen Tür:</strong> {escape(str(ctx_preview["auto_purpose"])[:34])}...</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

                # Kalıcı (widget'tan bağımsız) parametre ve metin deposu
                ui_prefs = st.session_state.setdefault(
                    "k360_draft_ui_prefs",
                    {
                        "purpose": RESPONSE_PURPOSES[0],
                        "channel": CHANNELS[0],
                        "tone": TONES[0],
                        "length_opt": "Standart",
                        "extra_inst": "",
                    },
                )
                if st.session_state.get("draft_purpose") in RESPONSE_PURPOSES:
                    ui_prefs["purpose"] = st.session_state.pop("draft_purpose")
                if st.session_state.get("draft_channel") in CHANNELS:
                    ui_prefs["channel"] = st.session_state.pop("draft_channel")
                if st.session_state.get("draft_tone") in TONES:
                    ui_prefs["tone"] = st.session_state.pop("draft_tone")
                if st.session_state.get("draft_length") in LENGTHS:
                    ui_prefs["length_opt"] = st.session_state.pop("draft_length")

                p_idx = RESPONSE_PURPOSES.index(ui_prefs["purpose"]) if ui_prefs["purpose"] in RESPONSE_PURPOSES else 0
                ch_idx = CHANNELS.index(ui_prefs["channel"]) if ui_prefs["channel"] in CHANNELS else 0
                tn_idx = TONES.index(ui_prefs["tone"]) if ui_prefs["tone"] in TONES else 0
                ln_idx = LENGTHS.index(ui_prefs["length_opt"]) if ui_prefs["length_opt"] in LENGTHS else 1

                purpose_sel = st.selectbox("Geri Dönüş Amacı:", RESPONSE_PURPOSES, index=p_idx, key="ui_draft_purpose")
                col_ch, col_tn, col_ln = st.columns(3)
                channel_sel = col_ch.selectbox("Kanal:", CHANNELS, index=ch_idx, key="ui_draft_channel")
                tone_sel = col_tn.selectbox("Üslup:", TONES, index=tn_idx, key="ui_draft_tone")
                length_sel = col_ln.selectbox("Uzunluk:", LENGTHS, index=ln_idx, key="ui_draft_length")
                extra_inst = st.text_input(
                    "Ek Talimat (İsteğe bağlı):",
                    value=ui_prefs.get("extra_inst", ""),
                    placeholder="Örn: Cihazın kargo kodu istensin, iade sözü verilmesin...",
                    key="ui_draft_extra",
                )
                ui_prefs.update({
                    "purpose": purpose_sel,
                    "channel": channel_sel,
                    "tone": tone_sel,
                    "length_opt": length_sel,
                    "extra_inst": extra_inst,
                })

                b1, b2, b3, b4, b5 = st.columns(5)
                b1.button(
                    "Oluştur",
                    key="btn_gen_main",
                    use_container_width=True,
                    on_click=_queue_draft_action,
                    args=("generate", cid),
                    kwargs={"purpose": purpose_sel, "channel": channel_sel, "tone": tone_sel, "length_opt": length_sel, "extra_inst": extra_inst, "use_llm": False},
                )
                b2.button(
                    "Daha Kısa",
                    key="btn_gen_short",
                    use_container_width=True,
                    on_click=_queue_draft_action,
                    args=("generate", cid),
                    kwargs={"purpose": purpose_sel, "channel": channel_sel, "tone": "Kısa ve Net", "length_opt": "Kısa", "extra_inst": extra_inst, "use_llm": False},
                )
                b3.button(
                    "Empatik",
                    key="btn_gen_emp",
                    use_container_width=True,
                    on_click=_queue_draft_action,
                    args=("generate", cid),
                    kwargs={"purpose": purpose_sel, "channel": channel_sel, "tone": "Empatik", "length_opt": length_sel, "extra_inst": extra_inst, "use_llm": False},
                )
                b4.button(
                    "Teknik",
                    key="btn_gen_tech",
                    use_container_width=True,
                    on_click=_queue_draft_action,
                    args=("generate", cid),
                    kwargs={"purpose": purpose_sel, "channel": channel_sel, "tone": "Teknik", "length_opt": "Detaylı", "extra_inst": extra_inst, "use_llm": False},
                )
                b5.button(
                    "AI ile Yaz",
                    key="btn_gen_llm",
                    type="primary",
                    use_container_width=True,
                    on_click=_queue_draft_action,
                    args=("generate", cid),
                    kwargs={"purpose": purpose_sel, "channel": channel_sel, "tone": tone_sel, "length_opt": length_sel, "extra_inst": extra_inst, "use_llm": True},
                )

                draft_store = st.session_state.setdefault("k360_draft_store", {})

                # Kuyruktaki oluşturma / yeniden oluşturma / taslak yükleme / düzenleme işlemlerini tek geçişte uygula
                pending_act = st.session_state.pop("_k360_pending_draft_action", None)
                if pending_act and int(pending_act.get("cid", -1)) == cid:
                    act_type = pending_act.get("type")
                    prev_entry = draft_store.get(cid) or {}
                    next_ver = int(prev_entry.get("ver", 0)) + 1

                    if act_type in ("generate", "regenerate"):
                        if act_type == "regenerate" and prev_entry:
                            p_arg = prev_entry.get("purpose_param", purpose_sel)
                            ch_arg = prev_entry.get("channel", channel_sel)
                            tn_arg = prev_entry.get("tone", tone_sel)
                            ln_arg = prev_entry.get("length_opt", length_sel)
                            ex_arg = prev_entry.get("extra_inst", extra_inst)
                            llm_flag = bool(prev_entry.get("use_llm", False))
                        else:
                            p_arg = pending_act.get("purpose", purpose_sel)
                            ch_arg = pending_act.get("channel", channel_sel)
                            tn_arg = pending_act.get("tone", tone_sel)
                            ln_arg = pending_act.get("length_opt", length_sel)
                            ex_arg = pending_act.get("extra_inst", extra_inst)
                            llm_flag = bool(pending_act.get("use_llm", False))

                        if llm_flag:
                            with st.spinner("Yapay zekâ müşteri geri dönüş metnini hazırlıyor..."):
                                new_res = generate_customer_response_draft(
                                    current_item, p_arg, ch_arg, tn_arg, ln_arg, ex_arg, use_llm=True
                                )
                        else:
                            new_res = generate_customer_response_draft(
                                current_item, p_arg, ch_arg, tn_arg, ln_arg, ex_arg, use_llm=False
                            )

                        draft_store[cid] = {
                            "text": str(new_res.get("draft_text") or "").strip(),
                            "subject": new_res.get("subject", ""),
                            "resolved_purpose": new_res.get("resolved_purpose", p_arg),
                            "purpose_param": p_arg,
                            "channel": new_res.get("channel", ch_arg),
                            "tone": new_res.get("tone", tn_arg),
                            "length_opt": new_res.get("length_opt", ln_arg),
                            "extra_inst": ex_arg,
                            "use_llm": llm_flag,
                            "llm_used": bool(new_res.get("llm_used", False)),
                            "llm_error": new_res.get("llm_error", ""),
                            "guardrail_warnings": new_res.get("guardrail_warnings", []),
                            "ver": next_ver,
                            "expanded_edit": bool(prev_entry.get("expanded_edit", False)),
                        }
                        st.session_state[f"draft_editor_text_{cid}"] = draft_store[cid]["text"]
                        st.session_state[f"draft_last_meta_{cid}"] = new_res

                    elif act_type == "toggle_edit":
                        if cid in draft_store:
                            draft_store[cid]["expanded_edit"] = not bool(draft_store[cid].get("expanded_edit", False))

                    elif act_type == "load_saved":
                        loaded_txt = str(pending_act.get("draft_text") or "").strip()
                        if loaded_txt:
                            draft_store[cid] = {
                                **prev_entry,
                                "text": loaded_txt,
                                "channel": pending_act.get("channel", channel_sel),
                                "tone": pending_act.get("tone", tone_sel),
                                "length_opt": pending_act.get("length_opt", length_sel),
                                "resolved_purpose": pending_act.get("purpose", purpose_sel),
                                "ver": next_ver,
                            }
                            st.session_state[f"draft_editor_text_{cid}"] = loaded_txt

                # İlk yüklemede veya boş kalma durumunda otomatik yanıt oluştur
                if cid not in draft_store or not str(draft_store[cid].get("text") or "").strip():
                    legacy_txt = str(st.session_state.get(f"draft_editor_text_{cid}") or "").strip()
                    legacy_meta = st.session_state.get(f"draft_last_meta_{cid}")
                    if legacy_txt and isinstance(legacy_meta, dict):
                        draft_store[cid] = {
                            "text": legacy_txt,
                            "subject": legacy_meta.get("subject", ""),
                            "resolved_purpose": legacy_meta.get("resolved_purpose", purpose_sel),
                            "purpose_param": purpose_sel,
                            "channel": legacy_meta.get("channel", channel_sel),
                            "tone": legacy_meta.get("tone", tone_sel),
                            "length_opt": legacy_meta.get("length_opt", length_sel),
                            "extra_inst": extra_inst,
                            "use_llm": bool(legacy_meta.get("llm_used", False)),
                            "llm_used": bool(legacy_meta.get("llm_used", False)),
                            "llm_error": legacy_meta.get("llm_error", ""),
                            "guardrail_warnings": legacy_meta.get("guardrail_warnings", []),
                            "ver": 1,
                            "expanded_edit": False,
                        }
                    else:
                        init_res = generate_customer_response_draft(
                            current_item, purpose_sel, channel_sel, tone_sel, length_sel, extra_inst
                        )
                        draft_store[cid] = {
                            "text": str(init_res.get("draft_text") or "").strip(),
                            "subject": init_res.get("subject", ""),
                            "resolved_purpose": init_res.get("resolved_purpose", purpose_sel),
                            "purpose_param": purpose_sel,
                            "channel": init_res.get("channel", channel_sel),
                            "tone": init_res.get("tone", tone_sel),
                            "length_opt": init_res.get("length_opt", length_sel),
                            "extra_inst": extra_inst,
                            "use_llm": False,
                            "llm_used": False,
                            "llm_error": "",
                            "guardrail_warnings": init_res.get("guardrail_warnings", []),
                            "ver": 1,
                            "expanded_edit": False,
                        }
                        st.session_state[f"draft_editor_text_{cid}"] = draft_store[cid]["text"]
                        st.session_state[f"draft_last_meta_{cid}"] = init_res

                entry = draft_store[cid]
                ta_ver = int(entry.get("ver", 1))
                ta_widget_key = f"k360_draft_ta_{cid}_{ta_ver}"
                is_expanded_edit = bool(entry.get("expanded_edit", False))
                ta_height = (430 if is_fs else 370) if is_expanded_edit else (360 if is_fs else 265)
                src_badge_txt = "✨ AI Motoru ile Yazıldı" if entry.get("llm_used") else "⚡ Kurumsal Şablon & NLP"

                # --- OLUŞTURULAN MÜŞTERİ YANITI (DOĞRUDAN GÖRÜNÜR PROFESYONEL İLETİŞİM EDİTÖRÜ) ---
                with st.container(key="k360_draft_editor_card"):
                    char_cnt = len(entry.get("text") or "")
                    st.markdown(
                        f'<div class="k360-draft-hdr">'
                        f'<div class="k360-draft-hdr-title">✉️ Oluşturulan Müşteri Yanıtı</div>'
                        f'<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">'
                        f'<span class="k360-draft-chip">{src_badge_txt}</span>'
                        f'<span class="k360-draft-chip">{char_cnt} karakter</span>'
                        f'</div></div>',
                        unsafe_allow_html=True,
                    )
                    if entry.get("subject") and entry.get("channel") == "E-posta":
                        st.markdown(
                            f'<div class="k360-draft-subj-bar"><strong>E-posta Konusu:</strong> {escape(str(entry["subject"]))}</div>',
                            unsafe_allow_html=True,
                        )
                    if entry.get("use_llm") and not entry.get("llm_used") and entry.get("llm_error"):
                        st.caption(f"ℹ️ {entry['llm_error']}")

                    edited_text = st.text_area(
                        "Müşteri İletişim Metni Editörü (Doğrudan düzenleyebilirsiniz):",
                        value=entry["text"],
                        height=ta_height,
                        key=ta_widget_key,
                        on_change=_sync_draft_ta_to_store,
                        args=(cid, ta_widget_key),
                    )
                    # Güncel metni senkron tut
                    if edited_text != entry["text"]:
                        entry["text"] = edited_text
                        st.session_state[f"draft_editor_text_{cid}"] = edited_text

                    act_c1, act_c2, act_c3, act_c4 = st.columns([0.95, 1.42, 0.93, 1.15], gap="small")
                    with act_c1:
                        render_copy_button(edited_text, f"cid_{cid}_{ta_ver}")
                    with act_c2:
                        st.button(
                            "🔄 Yeniden Oluştur",
                            key=f"btn_regen_draft_{cid}",
                            use_container_width=True,
                            help="Aynı parametrelerle yeni müşteri yanıtı üretir",
                            on_click=_queue_draft_action,
                            args=("regenerate", cid),
                        )
                    with act_c3:
                        edit_btn_lbl = "📐 Daralt" if is_expanded_edit else "✏️ Düzenle"
                        st.button(
                            edit_btn_lbl,
                            key=f"btn_edit_expand_{cid}",
                            use_container_width=True,
                            help="Metin editörünü genişletir ve düzenleme alanını büyütür",
                            on_click=_queue_draft_action,
                            args=("toggle_edit", cid),
                        )
                    with act_c4:
                        if st.button("💾 Kayda İşle", key="btn_save_draft_db", type="primary", use_container_width=True, help="Yanıtı bu şikâyet kaydının iletişim geçmişine taslak olarak kaydeder"):
                            draft_id = save_draft_to_db(
                                cid=cid,
                                c_no=ctx_preview["complaint_no"],
                                purpose=entry.get("resolved_purpose", purpose_sel),
                                channel=entry.get("channel", channel_sel),
                                tone=entry.get("tone", tone_sel),
                                length_opt=entry.get("length_opt", length_sel),
                                extra_inst=extra_inst,
                                subject=entry.get("subject", ""),
                                body_text=edited_text,
                                source_summary={
                                    "complaint_no": ctx_preview["complaint_no"],
                                    "status": ctx_preview["status"],
                                    "priority": ctx_preview["priority"],
                                    "has_root_cause": ctx_preview["has_root_cause"],
                                    "has_action_plan": ctx_preview["has_action_plan"],
                                    "missing_fields": ctx_preview["missing_fields"],
                                },
                                username=username,
                            )
                            st.success(f"✅ Taslak #{draft_id} `{ctx_preview['complaint_no']}` şikâyet kaydına işlendi!")

                    st.markdown(
                        f'<div class="k360-draft-meta-bar">'
                        f'<span>📡 <strong>İletişim Kanalı:</strong> {escape(str(entry.get("channel", channel_sel)))}</span>'
                        f'<span>🎯 <strong>Seçilen Üslup:</strong> {escape(str(entry.get("tone", tone_sel)))} ({escape(str(entry.get("length_opt", length_sel)))})</span>'
                        f'<span>🔖 <strong>İlgili Şikâyet No:</strong> {escape(str(ctx_preview["complaint_no"]))}</span>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                for w in entry.get("guardrail_warnings", []):
                    st.warning(w)
                if ctx_preview["missing_fields"]:
                    q_text_info = f" — *{ctx_preview['clarifying_questions'][0]}*" if ctx_preview["clarifying_questions"] else ""
                    st.info(f"🔍 **Eksik Kayıt Kontrolü:** `{', '.join(ctx_preview['missing_fields'])}` veritabanında bulunmadığı için metinde uydurulmamıştır.{q_text_info}")

                with st.expander("Metnin Dayandığı Şikâyet Verileri & Kayıtlı Taslaklar"):
                    plan_preview_str = (ctx_preview["action_plan"][:140] + "...") if ctx_preview["action_plan"] else "Veritabanında kayıtlı değil"
                    corp_label_str = "Kurumsal" if ctx_preview["is_corporate"] else "Bireysel"
                    st.markdown(
                        f"- **Şikâyet No & Tarih:** `{ctx_preview['complaint_no']}` ({ctx_preview['created_date']} · {ctx_preview['elapsed_days']} gün)\n"
                        f"- **Müşteri & Muhatap:** `{ctx_preview['customer']}` / `{ctx_preview['contact'] or '-'}` ({corp_label_str})\n"
                        f"- **İletişim:** `{ctx_preview['email']}` · `{ctx_preview['phone']}`\n"
                        f"- **Ürün & Seri/MDR No:** `{ctx_preview['product']}` · `{ctx_preview['order_no'] or 'Belirtilmemiş'}`\n"
                        f"- **Durum & Geçerlilik:** `{ctx_preview['status']}` · `{ctx_preview['validity']}`\n"
                        f"- **Doğrulanmış Kök Neden:** `{ctx_preview['root_cause'] or 'Veritabanında kayıtlı değil'}`\n"
                        f"- **Teknik Servis Planı:** `{plan_preview_str}`\n"
                        f"- **Önceki İletişim Sayısı:** `{ctx_preview['prev_contacts_count']}` kayıt | **Açık DÖF:** `{len(ctx_preview['open_actions'])}` adet"
                    )
                    saved_list = get_saved_drafts(cid)
                    if saved_list:
                        st.divider()
                        st.markdown("**Bu Şikâyet İçin Kaydedilmiş Son Taslaklar:**")
                        for d_row in saved_list[:3]:
                            st.caption(f"• **#{d_row['id']}** ({d_row['created_at'][:16]}) - {d_row['purpose']} [{d_row['channel']} / {d_row['tone']}] - Kaydeden: `{d_row['created_by']}`")
                            st.button(
                                f"Taslak #{d_row['id']} Metnini Editöre Yükle",
                                key=f"load_dr_{d_row['id']}",
                                on_click=_queue_draft_action,
                                args=("load_saved", cid),
                                kwargs={
                                    "draft_text": d_row["draft_text"],
                                    "channel": d_row.get("channel", channel_sel),
                                    "tone": d_row.get("tone", tone_sel),
                                    "length_opt": d_row.get("length_opt", length_sel),
                                    "purpose": d_row.get("purpose", purpose_sel),
                                },
                            )

                with st.expander("Kurumsal İmza ve Standart İletişim Ayarları"):
                    curr_comp = get_company_settings()
                    c_name = st.text_input("Şirket Unvanı", value=curr_comp["company_name"], key="cfg_cname")
                    c_sign = st.text_area("Standart Kapanış / İmza", value=curr_comp["closing_template"], height=68, key="cfg_csign")
                    c_info = st.text_input("İletişim Bilgileri", value=curr_comp["contact_info"], key="cfg_cinfo")
                    if st.button("Kurumsal İletişim Ayarlarını Kaydet", key="btn_save_comp_cfg", type="primary"):
                        save_company_settings({"company_name": c_name.strip(), "closing_template": c_sign.strip(), "contact_info": c_info.strip()})
                        st.success("Kurumsal imza ayarları güncellendi.")

            # --- SEKME 3: 6M & DÖF / 8D (SADECE BU SEKME SEÇİLİNCE ÇALIŞIR) ---
            elif active_tab == "qe":
                from ai_quality_engine import render_quality_engine_tab
                render_quality_engine_tab(user)
