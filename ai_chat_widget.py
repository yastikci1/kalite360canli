import base64
import json
import streamlit as st
import streamlit.components.v1 as components
from db import get_complaint, get_complaint_selector_options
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
    trash_svg = _svg_uri(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#dc2626' stroke-width='2.1' stroke-linecap='round' stroke-linejoin='round'>"
        "<path d='M3 6h18'/><path d='M8 6V4a1.5 1.5 0 0 1 1.5-1.5h5A1.5 1.5 0 0 1 16 4v2'/>"
        "<path d='M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6'/><path d='M10 11v6M14 11v6'/></svg>"
    )
    expand_svg = _svg_uri(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#1d4ed8' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'>"
        "<polyline points='15 3 21 3 21 9'/><polyline points='9 21 3 21 3 15'/>"
        "<line x1='21' y1='3' x2='14' y2='10'/><line x1='3' y1='21' x2='10' y2='14'/></svg>"
    )
    compress_svg = _svg_uri(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='#1d4ed8' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'>"
        "<polyline points='4 14 10 14 10 20'/><polyline points='20 10 14 10 14 4'/>"
        "<line x1='14' y1='10' x2='21' y2='3'/><line x1='3' y1='21' x2='10' y2='14'/></svg>"
    )
    fs_icon_uri = compress_svg if is_fullscreen else expand_svg

    bg_surface = (
        "radial-gradient(ellipse 68% 48% at 88% 4%, rgba(203, 224, 252, 0.55) 0%, rgba(230, 241, 254, 0.24) 52%, transparent 78%),"
        "radial-gradient(ellipse 55% 45% at 96% 92%, rgba(214, 231, 253, 0.42) 0%, transparent 70%),"
        "linear-gradient(180deg, #f4f8fe 0%, #eff5fd 100%)"
    )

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
            background: {bg_surface} !important; color: #0f172a !important;
            width: calc(100vw - 20px) !important; min-width: calc(100vw - 20px) !important;
            max-width: calc(100vw - 20px) !important; height: calc(100vh - 100px) !important;
            max-height: calc(100vh - 100px) !important; border-radius: 20px !important;
            border: 1px solid #cfe0f5 !important;
            box-shadow: 0 24px 60px rgba(15, 38, 74, 0.28), 0 4px 16px rgba(15, 38, 74, 0.12) !important;
            padding: 18px 24px !important; overflow-y: auto !important;
        }}"""
    else:
        chat_h = "calc(85vh - 420px)" if qa_open else "calc(85vh - 260px)"
        popover_pos_css = f"""
        div[data-baseweb="popover"]:has(.k360-ai-pop-marker) {{ z-index: 999999 !important; }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker),
        div[data-baseweb="popover"]:has(.k360-ai-pop-marker) > div {{
            background: {bg_surface} !important; color: #0f172a !important;
            width: 52vw !important; min-width: min(580px, calc(100vw - 24px)) !important;
            max-width: calc(100vw - 24px) !important; height: 85vh !important;
            max-height: calc(100vh - 50px) !important; border-radius: 20px !important;
            border: 1px solid #cfe0f5 !important;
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
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
            color: #ffffff !important; border: 2px solid #ffffff !important;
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
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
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
        .k360-ai-status-pill.ready .k360-ai-status-dot {{ background: #10b981; }}
        .k360-ai-status-pill.fallback .k360-ai-status-dot {{ background: #f59e0b; }}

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
            font-size: 13px !important; font-weight: 700 !important; color: #0f294d !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) label[data-baseweb="checkbox"]:has(input:checked) > div:first-child {{
            background-color: #2563eb !important; border-color: #2563eb !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) label[data-baseweb="checkbox"]:not(:has(input:checked)) > div:first-child {{
            background-color: #cbd5e1 !important; border-color: #cbd5e1 !important;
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

        /* Expander & Form Girdileri */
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
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stDateInput"] [data-baseweb="input"],
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stTextArea"] textarea {{
            background-color: #f3f7fd !important; border: 1px solid #dce6f5 !important;
            border-radius: 10px !important; box-shadow: none !important; color: #0f294d !important;
        }}
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stSelectbox"] [data-baseweb="select"] > div:focus-within,
        div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker) [data-testid="stTextArea"] textarea:focus {{
            border-color: #2563eb !important; background-color: #f9fbff !important;
            box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.11) !important;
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
            height: 38px !important; padding: 0 6px !important; font-size: 13.5px !important; color: #0f294d !important;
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

        /* Müşteri Geri Dönüşü Bilgi Şeridi */
        .k360-ai-ctx-strip {{
            background: #ffffff; border: 1px solid #dbe7f7; border-radius: 12px;
            padding: 9px 14px; margin: 4px 0 10px 0;
            display: flex; align-items: center; gap: 14px; flex-wrap: wrap;
            font-size: 12.5px; color: #334155; box-shadow: 0 3px 10px rgba(15, 52, 108, 0.04);
        }}
        .k360-ai-ctx-strip strong {{ color: #0b2447; }}
        .k360-ai-ctx-tag {{
            background: #eff6ff; border: 1px solid #cfe1f8; color: #1d4ed8;
            padding: 2px 8px; border-radius: 7px; font-weight: 700; font-size: 11.5px;
        }}
    </style>""", unsafe_allow_html=True)


def render_copy_button(text_to_copy: str, key_suffix: str):
    escaped = json.dumps(text_to_copy)
    components.html(f"""
        <div style="margin:0;padding:0;">
            <button id="copy_btn_{key_suffix}" onclick='navigator.clipboard.writeText({escaped}).then(()=>{{
                const b=document.getElementById("copy_btn_{key_suffix}");
                b.innerText="✓ Panoya Kopyalandı!"; b.style.background="#ecfdf5";
                b.style.borderColor="#16a34a"; b.style.color="#15803d";
                setTimeout(()=>{{b.innerText="Metni Panoya Kopyala";b.style.background="linear-gradient(180deg,#ffffff 0%,#eff6ff 100%)";b.style.borderColor="#93c5fd";b.style.color="#1d4ed8";}},2000);
            }})' style="width:100%;height:36px;border-radius:10px;border:1.5px solid #93c5fd;background:linear-gradient(180deg,#ffffff 0%,#eff6ff 100%);color:#1d4ed8;font-family:Inter,system-ui,sans-serif;font-size:12.5px;font-weight:700;cursor:pointer;box-shadow:0 2px 6px rgba(37,99,235,0.08);">
                Metni Panoya Kopyala
            </button>
        </div>""", height=42)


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
                    status_pill = f'<span class="k360-ai-status-pill ready"><span class="k360-ai-status-dot"></span>{eng_lbl}: {mdl_lbl}</span>'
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
                        st.markdown("<div style='font-size:12px;font-weight:800;color:#0b2447;margin-bottom:6px;'>Hızlı Analiz &amp; Müşteri Yanıt Komutları</div>", unsafe_allow_html=True)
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

            # --- SEKME 2: MÜŞTERİ GERİ DÖNÜŞÜ OLUŞTUR (SADECE BU SEKME SEÇİLİNCE ÇALIŞIR) ---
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

                selected_cid = st.selectbox("Şikâyet Kaydı (Detay sayfasından otomatik seçilir):", options=id_list, index=id_list.index(default_cid), format_func=lambda x: label_map.get(x, str(x)), key="draft_cid_selectbox")
                st.session_state["draft_selected_cid"] = int(selected_cid)
                current_item = get_complaint(int(selected_cid))
                ctx_preview = inspect_complaint_context(current_item)

                st.markdown(
                    f'<div class="k360-ai-ctx-strip">'
                    f'<span><strong>Müşteri:</strong> {ctx_preview["customer"]}</span>'
                    f'<span><strong>Durum:</strong> <span class="k360-ai-ctx-tag">{ctx_preview["status"]}</span></span>'
                    f'<span><strong>Öncelik:</strong> <span class="k360-ai-ctx-tag">{ctx_preview["priority"]}</span></span>'
                    f'<span><strong>Önerilen Tür:</strong> {ctx_preview["auto_purpose"][:32]}...</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

                purpose_sel = st.selectbox("Geri Dönüş Amacı:", RESPONSE_PURPOSES, index=RESPONSE_PURPOSES.index(st.session_state.get("draft_purpose", RESPONSE_PURPOSES[0])) if st.session_state.get("draft_purpose") in RESPONSE_PURPOSES else 0, key="ui_draft_purpose")
                col_ch, col_tn, col_ln = st.columns(3)
                channel_sel = col_ch.selectbox("Kanal:", CHANNELS, key="ui_draft_channel")
                tone_sel = col_tn.selectbox("Üslup:", TONES, key="ui_draft_tone")
                length_sel = col_ln.selectbox("Uzunluk:", LENGTHS, index=1, key="ui_draft_length")
                extra_inst = st.text_input("Ek Talimat (İsteğe bağlı):", placeholder="Örn: Cihazın kargo kodu istensin, iade sözü verilmesin...", key="ui_draft_extra")

                editor_key, meta_key = f"draft_editor_text_{selected_cid}", f"draft_last_meta_{selected_cid}"
                if editor_key not in st.session_state:
                    init_res = generate_customer_response_draft(current_item, purpose_sel, channel_sel, tone_sel, length_sel, extra_inst)
                    st.session_state[editor_key], st.session_state[meta_key] = init_res["draft_text"], init_res

                b1, b2, b3, b4, b5 = st.columns(5)
                trigger_regen = None
                if b1.button("Oluştur", key="btn_gen_main"): trigger_regen = (purpose_sel, channel_sel, tone_sel, length_sel, False)
                if b2.button("Daha Kısa", key="btn_gen_short"): trigger_regen = (purpose_sel, channel_sel, "Kısa ve Net", "Kısa", False)
                if b3.button("Empatik", key="btn_gen_emp"): trigger_regen = (purpose_sel, channel_sel, "Empatik", length_sel, False)
                if b4.button("Teknik", key="btn_gen_tech"): trigger_regen = (purpose_sel, channel_sel, "Teknik", "Detaylı", False)
                if b5.button("AI ile Yaz", key="btn_gen_llm", type="primary"): trigger_regen = (purpose_sel, channel_sel, tone_sel, length_sel, True)

                if trigger_regen:
                    p_arg, ch_arg, tn_arg, ln_arg, llm_flag = trigger_regen
                    new_res = generate_customer_response_draft(current_item, p_arg, ch_arg, tn_arg, ln_arg, extra_inst, use_llm=llm_flag)
                    st.session_state[editor_key], st.session_state[meta_key] = new_res["draft_text"], new_res
                    st.rerun()

                last_meta = st.session_state.get(meta_key) or generate_customer_response_draft(current_item)
                for w in last_meta.get("guardrail_warnings", []):
                    st.warning(w)
                if ctx_preview["missing_fields"]:
                    q_text_info = f"\n\n❓ *{ctx_preview['clarifying_questions'][0]}*" if ctx_preview["clarifying_questions"] else ""
                    st.info(f"🔍 **Eksik Kayıt Kontrolü:** `{', '.join(ctx_preview['missing_fields'])}` veritabanında bulunmadığı için **uydurulmamıştır**.{q_text_info}")

                edited_text = st.text_area("Oluşturulan Müşteri Geri Dönüş Taslağı (Düzenlenebilir):", height=400 if is_fs else 290, key=editor_key)
                act_c1, act_c2 = st.columns(2)
                with act_c1:
                    render_copy_button(edited_text, f"cid_{selected_cid}")
                with act_c2:
                    if st.button("Taslak Olarak Kaydet", key="btn_save_draft_db", type="primary", use_container_width=True):
                        draft_id = save_draft_to_db(
                            cid=int(selected_cid), c_no=ctx_preview["complaint_no"],
                            purpose=last_meta.get("resolved_purpose", purpose_sel), channel=last_meta.get("channel", channel_sel),
                            tone=last_meta.get("tone", tone_sel), length_opt=last_meta.get("length_opt", length_sel),
                            extra_inst=extra_inst, subject=last_meta.get("subject", ""), body_text=edited_text,
                            source_summary={
                                "complaint_no": ctx_preview["complaint_no"], "status": ctx_preview["status"],
                                "priority": ctx_preview["priority"], "has_root_cause": ctx_preview["has_root_cause"],
                                "has_action_plan": ctx_preview["has_action_plan"], "missing_fields": ctx_preview["missing_fields"]
                            },
                            username=username
                        )
                        st.success(f"✅ Taslak #{draft_id} `{ctx_preview['complaint_no']}` kaydına işlendi!")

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
                    saved_list = get_saved_drafts(int(selected_cid))
                    if saved_list:
                        st.divider()
                        st.markdown("**Bu Şikâyet İçin Kaydedilmiş Son Taslaklar:**")
                        for d_row in saved_list[:3]:
                            st.caption(f"• **#{d_row['id']}** ({d_row['created_at'][:16]}) - {d_row['purpose']} [{d_row['channel']} / {d_row['tone']}] - Kaydeden: `{d_row['created_by']}`")
                            if st.button(f"Taslak #{d_row['id']} Metnini Editöre Yükle", key=f"load_dr_{d_row['id']}"):
                                st.session_state[editor_key] = d_row["draft_text"]
                                st.rerun()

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