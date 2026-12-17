import base64
import importlib
import os
import sys
from pathlib import Path as _Path
import streamlit as st


def _sync_hot_modules():
    """Çalışan Streamlit sunucusunda güncellenen alt modülleri yeniden başlatmaya gerek kalmadan tazeler."""
    base_dir = _Path(__file__).resolve().parent
    ordered_modules = [
        ("theme", base_dir / "theme.py"),
        ("nlp_engine", base_dir / "nlp_engine.py"),
        ("db", base_dir / "db.py"),
        ("model_registry", base_dir / "model_registry.py"),
        ("failure_classifier", base_dir / "failure_classifier.py"),
        ("services.mail_service", base_dir / "services" / "mail_service.py"),
        ("services.ai_service", base_dir / "services" / "ai_service.py"),
        ("utils", base_dir / "utils.py"),
        ("services.email_ingest", base_dir / "services" / "email_ingest.py"),
        ("services.fetch_fda", base_dir / "services" / "fetch_fda.py"),
        ("ai_response_drafter", base_dir / "ai_response_drafter.py"),
        ("ai_quality_engine", base_dir / "ai_quality_engine.py"),
        ("ai_agent_engine", base_dir / "ai_agent_engine.py"),
        ("ai_chat_widget", base_dir / "ai_chat_widget.py"),
        ("views.dashboard", base_dir / "views" / "dashboard.py"),
        ("views.sikayet_listesi", base_dir / "views" / "sikayet_listesi.py"),
        ("views.sikayet_detayi", base_dir / "views" / "sikayet_detayi.py"),
        ("views.veri_aktarimi", base_dir / "views" / "veri_aktarimi.py"),
        ("views.yonetim", base_dir / "views" / "yonetim.py"),
        ("views.kullanim_kilavuzu", base_dir / "views" / "kullanim_kilavuzu.py"),
    ]
    mtimes = getattr(sys, "_kalite360_mod_mtimes", None)
    first_sync = mtimes is None
    if first_sync:
        mtimes = {}
        setattr(sys, "_kalite360_mod_mtimes", mtimes)

    upstream_reloaded = False
    for mod_name, file_path in ordered_modules:
        if not file_path.is_file():
            continue
        cur_mtime = file_path.stat().st_mtime
        prev_mtime = mtimes.get(mod_name)
        mod_obj = sys.modules.get(mod_name)
        if mod_obj is not None and (first_sync or prev_mtime != cur_mtime or upstream_reloaded):
            try:
                importlib.reload(mod_obj)
                if mod_name in ("theme", "nlp_engine", "db", "utils", "failure_classifier", "model_registry"):
                    upstream_reloaded = True
            except Exception:
                pass
        mtimes[mod_name] = cur_mtime


if os.getenv("KALITE360_HOT_RELOAD", "0") == "1":
    _sync_hot_modules()

from db import init_db, authenticate, get_last_update_info, get_complaints_cache_token
from theme import is_dark_mode, inject_theme_css, toggle_theme_mode
st.set_page_config(page_title="Kalite360 Fabrika", page_icon="🏭", layout="wide")

init_db()


@st.cache_data(ttl=60, show_spinner=False)
def _get_cached_last_update_info(cache_token):
    return get_last_update_info()


@st.cache_data(show_spinner=False)
def _load_login_bg_urls():
    assets_dir = _Path(__file__).resolve().parent / "assets"
    canvas_jpg = assets_dir / "kalite360_login_canvas.jpg"
    factory_jpg = assets_dir / "kalite360_factory_bg.jpg"
    if canvas_jpg.is_file():
        canvas_url = "data:image/jpeg;base64," + base64.b64encode(canvas_jpg.read_bytes()).decode("ascii")
    elif factory_jpg.is_file():
        canvas_url = "data:image/jpeg;base64," + base64.b64encode(factory_jpg.read_bytes()).decode("ascii")
    else:
        canvas_url = ""
    if factory_jpg.is_file():
        factory_url = "data:image/jpeg;base64," + base64.b64encode(factory_jpg.read_bytes()).decode("ascii")
    else:
        factory_url = canvas_url
    return canvas_url, factory_url


if "user" not in st.session_state:
    st.session_state.user = None

if st.session_state.get("pending_page"):
    next_page = st.session_state.pop("pending_page")
    if next_page == "Yeni Şikâyet":
        st.session_state["page_nav"] = "Veri Aktarımı"
    elif next_page in ("Şikâyet Dashboard", "Arıza Dashboard"):
        st.session_state["page_nav"] = "Dashboard"
    else:
        st.session_state["page_nav"] = next_page

if "page_nav" not in st.session_state or st.session_state.get("page_nav") in ("Şikâyet Dashboard", "Arıza Dashboard"):
    st.session_state["page_nav"] = "Dashboard"

if st.session_state.get("page_nav") == "Yeni Şikâyet":
    st.session_state["page_nav"] = "Veri Aktarımı"

MENU_ICONS = {
    "Dashboard": "Dashboard",
    "Şikâyet Listesi": "Şikâyet Listesi",
    "Veri Aktarımı": "Veri Aktarımı",
    "Yönetim": "Yönetim",
    "Kullanım Kılavuzu": "Kullanım Kılavuzu",
}

VALID_PAGES = list(MENU_ICONS.keys()) + ["Şikâyet Detayı"]
if st.session_state.get("page_nav") not in VALID_PAGES:
    st.session_state["page_nav"] = "Dashboard"

# --- CSS VE YAN MENÜ (SIDEBAR) TASARIMI ---
_dark_active = is_dark_mode()
_tr_inner_fill = "#222E3B" if _dark_active else "#f8fbff"
_tr_title_fill = "#F1F5F9" if _dark_active else "#0f172a"
_tr_acc_fill = "#2695E8" if _dark_active else "#0284c7"
_tr_sub_fill = "#A8B5C5" if _dark_active else "#475569"

_TRANSITION_LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="290" height="86" viewBox="0 0 290 86" fill="none">'
    '<defs>'
    '<linearGradient id="k360_tr_g1" x1="16" y1="15" x2="68" y2="67" gradientUnits="userSpaceOnUse">'
    '<stop offset="0%" stop-color="#0ea5e9"/><stop offset="100%" stop-color="#0369a1"/>'
    '</linearGradient>'
    '<linearGradient id="k360_tr_g2" x1="20" y1="60" x2="58" y2="22" gradientUnits="userSpaceOnUse">'
    '<stop offset="0%" stop-color="#e0f2fe"/><stop offset="100%" stop-color="#0284c7"/>'
    '</linearGradient>'
    '</defs>'
    '<circle cx="42" cy="46" r="22" stroke="url(#k360_tr_g1)" stroke-width="10.5" stroke-linecap="round" stroke-dasharray="110 32"/>'
    f'<circle cx="42" cy="46" r="11.5" fill="{_tr_inner_fill}" stroke="url(#k360_tr_g2)" stroke-width="3.2"/>'
    '<circle cx="55" cy="33" r="3.8" fill="#0284c7"/>'
    '<circle cx="63.5" cy="24.5" r="4.8" fill="#0ea5e9"/>'
    '<path d="M47.5 40.5L55 33" stroke="#0284c7" stroke-width="2.7" stroke-linecap="round"/>'
    f'<text x="84" y="47" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="29" font-weight="800" letter-spacing="-0.6" fill="{_tr_title_fill}">'
    f'Kalite<tspan fill="{_tr_acc_fill}">360</tspan>'
    '</text>'
    f'<text x="85" y="66" font-family="Segoe UI, Inter, Arial, sans-serif" font-size="13.5" font-weight="600" fill="{_tr_sub_fill}">'
    'Veriden Kaliteye'
    '</text>'
    '</svg>'
)
_TRANSITION_LOGO_URI = "data:image/svg+xml;base64," + base64.b64encode(_TRANSITION_LOGO_SVG.encode("utf-8")).decode("ascii")

st.markdown("""<style>
    /* Sayfa geçişlerinde eski <style> kalktığında boyutsuz SVG ikonların devleşmesini engelle */
    :where([data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] svg:not(.js-plotly-plot svg):not([width])) {
        width: 22px;
        height: 22px;
    }
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-stale="true"] svg:not(.js-plotly-plot svg) {
        max-width: 52px !important;
        max-height: 52px !important;
    }

    /* Sayfalar arası geçiş yavaşladığında eski içeriği yumuşakça gizle ve arkada Kalite360 logosunu göster */
    @keyframes k360StaleDim {
        0% { opacity: 0.32; }
        100% { opacity: 0.03; filter: blur(1.5px); }
    }
    @keyframes k360TransitionLogoIn {
        0% { opacity: 0; transform: translate(-50%, -48%) scale(0.96); }
        100% { opacity: 1; transform: translate(-50%, -50%) scale(1); }
    }
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"]:has([data-stale="true"]) [data-stale="true"] {
        animation: k360StaleDim 0.16s ease 0.06s forwards !important;
        pointer-events: none !important;
    }
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMain"]:has([data-stale="true"])::after,
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMain"]:not(:has([data-testid="stElementContainer"]))::after {
        content: "";
        position: fixed;
        top: 50%;
        left: calc(50% + 125px);
        transform: translate(-50%, -50%);
        width: 332px;
        height: 118px;
        border-radius: 24px;
        background-color: rgba(255, 255, 255, 0.92);
        background-image: url("__TRANSITION_LOGO_URI__");
        background-repeat: no-repeat;
        background-position: center;
        background-size: 266px 79px;
        border: 1px solid rgba(191, 219, 254, 0.9);
        box-shadow: 0 20px 50px rgba(15, 38, 74, 0.12), 0 4px 14px rgba(2, 132, 199, 0.08);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        z-index: 9990;
        pointer-events: none;
        animation: k360TransitionLogoIn 0.18s ease 0.08s both;
    }
    @media (max-width: 992px) {
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMain"]:has([data-stale="true"])::after,
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMain"]:not(:has([data-testid="stElementContainer"]))::after {
            left: 50%;
        }
    }

    /* Üst ve yan boşlukları azaltarak ekran alanını verimli kullanma + Küçültme/Büyütme (Zoom) Kararlılığı */
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stHeader"] {
        background: transparent !important;
        height: 2.2rem !important;
    }
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"],
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) .block-container {
        padding-top: 1.25rem !important;
        padding-bottom: 2.2rem !important;
        padding-left: clamp(1rem, 2vw, 2.2rem) !important;
        padding-right: clamp(1rem, 2vw, 2.2rem) !important;
        max-width: 1540px !important;
        width: 100% !important;
        margin-left: auto !important;
        margin-right: auto !important;
        box-sizing: border-box !important;
    }
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] > [data-testid="column"] {
        min-width: 0 !important;
    }
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-baseweb="tab-list"] {
        overflow-x: auto !important;
        overflow-y: hidden !important;
        scrollbar-width: thin;
        max-width: 100% !important;
    }
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stHeaderActionElements"],
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) h1 a,
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) h2 a,
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) h3 a,
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) h4 a {
        display: none !important;
    }
    @media (max-width: 1180px) {
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important;
        }
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] > [data-testid="column"] {
            flex: 1 1 220px !important;
            min-width: min(220px, 100%) !important;
        }
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:has([class*="st-key-dash_chart_"]),
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] > [data-testid="column"]:has([class*="st-key-dash_chart_"]),
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:has([class*="st-key-sd_card_ch"]),
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] > [data-testid="column"]:has([class*="st-key-sd_card_ch"]),
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:has(.st-key-sim_table_wrap),
        [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:has(.st-key-sim_diff_panel_card) {
            flex: 1 1 420px !important;
            min-width: min(420px, 100%) !important;
        }
        .st-key-chat_composer_bar [data-testid="stHorizontalBlock"] {
            flex-wrap: nowrap !important;
        }
        .st-key-chat_composer_bar [data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
        .st-key-chat_composer_bar [data-testid="stHorizontalBlock"] > [data-testid="column"] {
            flex: initial !important;
            min-width: 0 !important;
        }
    }
    [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) h1 {
        padding-top: 0 !important;
        margin-top: 0 !important;
    }</style>""".replace("__TRANSITION_LOGO_URI__", _TRANSITION_LOGO_URI), unsafe_allow_html=True)

st.markdown("""<style>

    /* 1. Yan Menü (Sidebar) Ana Arka Plan (Beau Mavisi) */
    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div:first-child,
    [data-testid="stSidebarContent"] {
        background: #BCD4E6 !important;
        border-right: 1px solid #A6C4DB !important;
    }

    [data-testid="stSidebar"] button[kind="header"],
    [data-testid="collapsedControl"] {
        color: #1e293b !important;
    }

    /* 2. Üst Logo Alanı (Kalite360 - Veriden Kaliteye) */
    .kalite360-logo-wrap {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 4px 6px 16px 6px;
        margin-bottom: 4px;
    }
    .kalite360-logo-title {
        font-size: 1.6rem;
        font-weight: 800;
        letter-spacing: -0.5px;
        line-height: 1.1;
        color: #0f172a !important;
        margin: 0;
    }
    .kalite360-logo-title span {
        color: #0284c7 !important;
    }
    .kalite360-logo-sub {
        font-size: 0.80rem;
        color: #334155 !important;
        margin-top: 3px;
        font-weight: 600;
    }

    /* 3. Kullanıcı Bilgi Kartı */
    .sidebar-user-card {
        background: #A6C4DB !important;
        border: 1px solid #8CB4D1 !important;
        border-radius: 12px;
        padding: 12px 14px;
        margin-bottom: 10px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
    }
    with st.sidebar.container(key="k360_theme_toggle_wrap"):
    btn_theme_lbl = "☀️ Açık Moda Geç" if is_dark_mode() else "🌙 Karanlık Moda Geç"
    if st.button(btn_theme_lbl, key="btn_toggle_theme_sidebar", use_container_width=True):
        toggle_theme_mode()
        st.rerun()
    .sidebar-user-title {
        font-size: 1.02rem;
        font-weight: 800;
        color: #0f172a;
        margin-bottom: 3px;
    }
    .sidebar-user-meta {
        font-size: 0.84rem;
        color: #1e293b;
        font-weight: 600;
    }
    .sidebar-user-role {
        color: #0284c7;
        font-weight: 700;
    }

    /* 4. Şık Menü Sekme Butonları (Yuvarlak Noktasız, Sola Hizalı, Net Yazılı) */
    [data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
        gap: 6px !important;
    }

    /* Seçili Olmayan (Normal) Menü Sekmeleri */
    [data-testid="stSidebar"] button[kind="secondary"] {
        background: transparent !important;
        border: 1px solid transparent !important;
        border-radius: 10px !important;
        padding: 11px 16px !important;
        width: 100% !important;
        display: flex !important;
        justify-content: flex-start !important;
        align-items: center !important;
        text-align: left !important;
        color: #1e293b !important;
        box-shadow: none !important;
        transition: all 0.18s ease-in-out !important;
        margin: 0 !important;
    }
    [data-testid="stSidebar"] button[kind="secondary"] > div {
        display: flex !important;
        justify-content: flex-start !important;
        align-items: center !important;
        width: 100% !important;
    }
    [data-testid="stSidebar"] button[kind="secondary"] p,
    [data-testid="stSidebar"] button[kind="secondary"] span {
        color: #1e293b !important;
        font-size: 15px !important;
        font-weight: 600 !important;
        margin: 0 !important;
        text-align: left !important;
    }

    /* Üzerine Gelindiğinde (Hover) - Biraz daha koyusu */
    [data-testid="stSidebar"] button[kind="secondary"]:hover {
        background: #A6C4DB !important;
        border-color: #92B9D6 !important;
        transform: translateX(4px) !important;
        box-shadow: 0 3px 10px rgba(0, 0, 0, 0.08) !important;
    }
    [data-testid="stSidebar"] button[kind="secondary"]:hover p,
    [data-testid="stSidebar"] button[kind="secondary"]:hover span {
        color: #0f172a !important;
        font-weight: 700 !important;
    }

    /* Seçili (Aktif) Menü Sekmesi - En koyu vurgu */
    [data-testid="stSidebar"] button[kind="primary"] {
        background: #8CB4D1 !important;
        border: 1px solid #729FBF !important;
        border-radius: 10px !important;
        padding: 11px 16px !important;
        width: 100% !important;
        display: flex !important;
        justify-content: flex-start !important;
        align-items: center !important;
        text-align: left !important;
        color: #0f172a !important;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.1) !important;
        transition: all 0.18s ease-in-out !important;
        margin: 0 !important;
    }
    [data-testid="stSidebar"] button[kind="primary"] > div {
        display: flex !important;
        justify-content: flex-start !important;
        align-items: center !important;
        width: 100% !important;
    }
    [data-testid="stSidebar"] button[kind="primary"] p,
    [data-testid="stSidebar"] button[kind="primary"] span {
        color: #0f172a !important;
        font-size: 15px !important;
        font-weight: 800 !important;
        margin: 0 !important;
        text-align: left !important;
    }

    /* 5. Alt Ayırıcı Çizgi, Son Güncelleme Kartı ve Çıkış Yap Butonu */
    .sidebar-sync-card {
        background: rgba(255, 255, 255, 0.42);
        border: 1px solid #8CB4D1;
        border-radius: 10px;
        padding: 9px 12px;
        margin-top: 16px;
        line-height: 1.35;
    }
    .sidebar-sync-label {
        font-size: 11px;
        font-weight: 700;
        color: #334155;
        text-transform: uppercase;
        letter-spacing: 0.02em;
    }
    .sidebar-sync-time {
        font-size: 13.5px;
        font-weight: 800;
        color: #0f172a;
        margin-top: 2px;
    }
    .sidebar-sync-sub {
        font-size: 11px;
        color: #475569;
        margin-top: 1px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .sidebar-bottom-divider {
        border-top: 1px solid rgba(0, 0, 0, 0.1);
        margin-top: 12px;
        padding-top: 10px;
    }
    [data-testid="stSidebar"] .st-key-btn_logout_sidebar button {
        border-radius: 10px !important;
        border: 1px solid rgba(239, 68, 68, 0.45) !important;
        background: rgba(239, 68, 68, 0.1) !important;
        color: #b91c1c !important;
        justify-content: center !important;
        text-align: center !important;
        padding: 10px 16px !important;
        margin-top: 4px !important;
        transform: none !important;
    }
    [data-testid="stSidebar"] .st-key-btn_logout_sidebar button > div {
        justify-content: center !important;
    }
    [data-testid="stSidebar"] .st-key-btn_logout_sidebar button p {
        color: #b91c1c !important;
        font-weight: 700 !important;
        text-align: center !important;
    }
    [data-testid="stSidebar"] .st-key-btn_logout_sidebar button:hover {
        background: #ef4444 !important;
        border-color: #dc2626 !important;
        transform: none !important;
    }
    [data-testid="stSidebar"] .st-key-btn_logout_sidebar button:hover p {
        color: #ffffff !important;
    }
</style>""", unsafe_allow_html=True)


def login():
    """Kalite360 kurumsal giriş sayfası (kavisli dalga + bulanık fabrika arka planı). Kimlik doğrulama mantığı değişmez."""
    from textwrap import dedent

    canvas_url, factory_url = _load_login_bg_urls()
    ic_stroke = "#A8B5C5" if is_dark_mode() else "#2b466b"

    user_svg = "data:image/svg+xml;base64," + base64.b64encode(
        (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' "
         f"fill='none' stroke='{ic_stroke}' stroke-width='1.9' "
         "stroke-linecap='round' stroke-linejoin='round'>"
         "<circle cx='12' cy='8' r='4'/>"
         "<path d='M5 20v-1.2a7 7 0 0 1 14 0V20'/>"
         "</svg>").encode("utf-8")
    ).decode("ascii")
    lock_svg = "data:image/svg+xml;base64," + base64.b64encode(
        (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' "
         f"fill='none' stroke='{ic_stroke}' stroke-width='1.9' "
         "stroke-linecap='round' stroke-linejoin='round'>"
         "<rect x='5' y='11' width='14' height='10' rx='2.2'/>"
         "<path d='M8 11V7.5a4 4 0 0 1 8 0V11'/>"
         f"<circle cx='12' cy='16' r='1.1' fill='{ic_stroke}'/>"
         "</svg>").encode("utf-8")
    ).decode("ascii")
    login_btn_svg = "data:image/svg+xml;base64," + base64.b64encode(
        ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' "
         "fill='none' stroke='#ffffff' stroke-width='2.2' "
         "stroke-linecap='round' stroke-linejoin='round'>"
         "<path d='M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4'/>"
         "<path d='M10 17l5-5-5-5'/>"
         "<path d='M15 12H4'/>"
         "</svg>").encode("utf-8")
    ).decode("ascii")

    css = """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap');
      #MainMenu, footer, header, [data-testid="stHeader"] {visibility:hidden !important; height:0 !important;}
      [data-testid="stSidebar"], [data-testid="collapsedControl"] {display:none !important;}
      html:has(.st-key-login_left), body:has(.st-key-login_left) {
        margin:0 !important;
        padding:0 !important;
        overflow-x:hidden !important;
        background:#0b3d78 !important;
      }
      [data-testid="stAppViewContainer"]:has(.st-key-login_left) {
        font-family:'Inter',system-ui,-apple-system,sans-serif !important;
        background:url("__CANVAS_URL__") center center / 100% 100% no-repeat !important;
        width:100% !important;
        min-height:100vh !important;
        min-height:100dvh !important;
        margin:0 !important;
        padding:0 !important;
      }
      [data-testid="stAppViewContainer"]:has(.st-key-login_left) [data-testid="stHeaderActionElements"] {
        display:none !important;
      }
      [data-testid="stAppViewContainer"]:has(.st-key-login_left) [data-testid="stMain"] {
        width:100% !important;
        margin:0 !important;
        padding:0 !important;
        background:transparent !important;
      }
      [data-testid="stAppViewContainer"]:has(.st-key-login_left) [data-testid="stMainBlockContainer"],
      [data-testid="stAppViewContainer"]:has(.st-key-login_left) .block-container {
        max-width:none !important;
        width:100% !important;
        min-height:100vh !important;
        min-height:100dvh !important;
        margin:0 !important;
        padding:0 !important;
        background:transparent !important;
      }
      [data-testid="stMainBlockContainer"]:has(.st-key-login_left) [data-testid="stVerticalBlock"]:has(.st-key-login_left) {
        gap:0 !important;
      }

      [data-testid="stHorizontalBlock"]:has(.st-key-login_left) {
        position:relative !important;
        z-index:2 !important;
        gap:0 !important;
        column-gap:0 !important;
        align-items:stretch !important;
        width:100% !important;
        margin:0 !important;
      }
      [data-testid="stHorizontalBlock"]:has(.st-key-login_left) > [data-testid="column"],
      [data-testid="stHorizontalBlock"]:has(.st-key-login_left) > [data-testid="stColumn"] {
        min-width:0 !important;
        padding:0 !important;
        margin:0 !important;
        background:transparent !important;
      }
      .st-key-login_left, .st-key-login_right {
        min-height:100vh !important;
        min-height:100dvh !important;
        width:100%;
        box-sizing:border-box;
        position:relative;
        background:transparent !important;
      }

      /* SOL PANEL İÇERİĞİ */
      .st-key-login_left {
        padding:clamp(34px,4.5vh,56px) clamp(28px,3.2vw,56px) clamp(28px,4vh,48px) clamp(42px,5.6vw,108px) !important;
      }
      .st-key-login_left > div {height:100%;}
      .k360-left-layout {
        display:flex;
        flex-direction:column;
        justify-content:space-between;
        min-height:calc(100dvh - 104px);
        height:100%;
      }
      .k360-brand {
        display:flex;
        align-items:center;
        gap:16px;
        margin-top:8px;
      }
      .k360-mark {width:78px;height:78px;flex:0 0 78px;filter:drop-shadow(0 4px 10px rgba(8,52,108,.10));}
      .k360-brand-name {
        font-size:clamp(32px,2.5vw,42px) !important;
        line-height:1.04 !important;
        letter-spacing:-1.1px !important;
        color:#08254c !important;
        font-weight:800 !important;
        margin:0 !important;
      }
      .k360-brand-name span {color:#0c94d8 !important;font-weight:800 !important;}
      .k360-brand-tag {
        color:#1c3d66 !important;
        font-size:16.5px !important;
        margin-top:6px !important;
        font-weight:500 !important;
        letter-spacing:-0.1px;
      }

      .k360-left-copy {
        margin-top:auto;
        margin-bottom:auto;
        padding:18px 0 12px 0;
      }
      .k360-eyebrow {
        width:44px;
        height:4px;
        border-radius:99px;
        background:#5cc8ff;
        margin-bottom:26px;
        box-shadow:0 0 14px rgba(92,200,255,.65);
      }
      [data-testid="stAppViewContainer"] h1.k360-headline,
      h1.k360-headline {
        font-size:clamp(30px,2.55vw,43px) !important;
        letter-spacing:-0.95px !important;
        line-height:1.22 !important;
        color:#ffffff !important;
        font-weight:400 !important;
        margin:0 0 20px 0 !important;
        padding:0 !important;
        max-width:560px;
        text-shadow:0 2px 16px rgba(3,28,68,.28);
      }
      h1.k360-headline .k360-hl-row2 {
        display:block;
        margin-top:3px;
      }
      h1.k360-headline .k360-hl-accent {
        color:#4ec3ff !important;
        font-weight:800 !important;
      }
      h1.k360-headline .k360-hl-bold {
        color:#ffffff !important;
        font-weight:800 !important;
      }
      .k360-description {
        font-size:clamp(15px,1.08vw,17px) !important;
        line-height:1.58 !important;
        color:rgba(241,248,255,.94) !important;
        font-weight:400 !important;
        max-width:490px;
        margin:0 0 38px 0 !important;
        text-shadow:0 1px 10px rgba(3,28,68,.24);
      }

      .k360-features {
        display:grid;
        grid-template-columns:repeat(4,minmax(0,1fr));
        max-width:470px;
        gap:14px;
      }
      .k360-feature {
        display:flex;
        flex-direction:column;
        align-items:center;
        gap:10px;
        text-align:center;
        color:#f4f9ff !important;
        font-size:13px !important;
        font-weight:500 !important;
        letter-spacing:-0.1px;
        white-space:nowrap;
      }
      .k360-feature-icon {
        width:66px;
        height:64px;
        display:flex;
        align-items:center;
        justify-content:center;
        background:rgba(6,48,104,.46);
        backdrop-filter:blur(8px);
        -webkit-backdrop-filter:blur(8px);
        border:1.2px solid rgba(132,206,255,.42);
        border-radius:15px;
        box-shadow:0 8px 20px rgba(2,24,60,.24), inset 0 1px 1px rgba(255,255,255,.18);
      }
      .k360-feature-icon svg {
        width:30px;
        height:30px;
        color:#ffffff;
      }
      .k360-left-spacer {height:12px;}

      /* SAĞ GİRİŞ KARTI */
      .st-key-login_right {
        display:flex;
        align-items:center;
        justify-content:center;
        padding:36px clamp(24px,4vw,72px) 36px clamp(12px,2vw,36px) !important;
      }
      .st-key-login_right > div {width:100%;}
      .st-key-login_form_card {
        position:relative;
        max-width:490px;
        width:100%;
        margin:0 auto;
        border:1px solid rgba(219,232,248,.92) !important;
        border-radius:20px !important;
        padding:38px clamp(26px,2.8vw,44px) 28px !important;
        background:#ffffff !important;
        box-shadow:0 24px 56px rgba(16,55,112,.11), 0 4px 14px rgba(16,55,112,.04) !important;
      }
      .k360-form-brand {
        display:flex;
        align-items:center;
        justify-content:center;
        gap:14px;
        margin-bottom:6px;
      }
      .k360-form-brand .k360-mark {width:64px;height:64px;flex:0 0 64px;filter:none;}
      .k360-form-brand .k360-brand-name {font-size:34px !important;}
      .k360-form-brand .k360-brand-tag {font-size:14.5px !important;margin-top:3px !important;color:#1e3f68 !important;}
      .k360-form-divider {
        height:1px;
        background:#edf2f8;
        margin:20px 0 24px;
      }
      [data-testid="stAppViewContainer"] h2.k360-welcome,
      h2.k360-welcome {
        text-align:center !important;
        color:#092142 !important;
        font-weight:800 !important;
        font-size:27px !important;
        letter-spacing:-0.6px !important;
        margin:0 0 6px 0 !important;
        padding:0 !important;
      }
      .k360-subtitle {
        text-align:center !important;
        color:#647896 !important;
        font-size:13.5px !important;
        font-weight:400 !important;
        margin:0 0 24px 0 !important;
      }
      .k360-subtitle strong {
        color:#253d61 !important;
        font-weight:600 !important;
      }

      .st-key-login_form_card [data-testid="stForm"] {
        border:0 !important;
        box-shadow:none !important;
        padding:0 !important;
        background:transparent !important;
      }
      .st-key-login_form_card [data-testid="stTextInput"] {
        margin-bottom:12px !important;
      }
      .st-key-login_form_card [data-testid="stTextInput"] [data-baseweb="input"] {
        position:relative !important;
        background-color:#f4f7fb !important;
        border:1px solid #dfe7f2 !important;
        border-radius:10px !important;
        box-shadow:none !important;
        transition:border-color .18s ease, box-shadow .18s ease !important;
      }
      .st-key-login_form_card [data-testid="stTextInput"] [data-baseweb="input"]:focus-within {
        border-color:#0c8ce9 !important;
        background-color:#f9fbff !important;
        box-shadow:0 0 0 3px rgba(12,140,233,.12) !important;
      }
      .st-key-login_form_card [data-testid="stTextInput"] [data-baseweb="base-input"] {
        background:transparent !important;
        border:0 !important;
      }
      .st-key-login_form_card [data-testid="stTextInput"] input {
        border:0 !important;
        border-radius:10px !important;
        background-color:transparent !important;
        color:#122f57 !important;
        height:49px !important;
        box-shadow:none !important;
        font-size:14px !important;
        font-weight:500 !important;
        padding-left:48px !important;
        background-repeat:no-repeat !important;
        background-position:left 16px center !important;
        background-size:20px 20px !important;
      }
      .st-key-login_form_card [data-testid="stTextInput"] input::placeholder {
        color:#697d9b !important;
        font-weight:400 !important;
        opacity:1;
      }
      .st-key-login_form_card [data-testid="stTextInput"] button {
        background:transparent !important;
        border:0 !important;
        color:#475569 !important;
        box-shadow:none !important;
      }
      .st-key-login_form_card [data-testid="stTextInput"] button svg {
        color:#475569 !important;
        fill:#475569 !important;
      }
      .st-key-login_form_card .st-key-login_username input,
      .st-key-login_form_card input[aria-label="Kullanıcı Adı"],
      .st-key-login_form_card input[placeholder="Kullanıcı Adı"] {
        background-image:url("__USER_SVG__") !important;
      }
      .st-key-login_form_card .st-key-login_password input,
      .st-key-login_form_card input[aria-label="Şifre"],
      .st-key-login_form_card input[placeholder="Şifre"] {
        background-image:url("__LOCK_SVG__") !important;
      }

      .st-key-login_form_card button[kind="primaryFormSubmit"] {
        width:100% !important;
        min-height:50px !important;
        margin-top:6px !important;
        border:0 !important;
        border-radius:10px !important;
        background:linear-gradient(90deg,#0c8ef0 0%,#0670d6 55%,#0357b6 100%) !important;
        color:#ffffff !important;
        font-size:15px !important;
        font-weight:700 !important;
        box-shadow:0 10px 22px rgba(6,108,212,.26) !important;
        transition:filter .18s ease, transform .12s ease !important;
      }
      .st-key-login_form_card button[kind="primaryFormSubmit"]:hover {
        filter:brightness(1.06) !important;
        border:0 !important;
      }
      .st-key-login_form_card button[kind="primaryFormSubmit"] p {
        color:#ffffff !important;
        font-weight:700 !important;
        font-size:15px !important;
        display:inline-flex !important;
        align-items:center !important;
        gap:9px !important;
        margin:0 !important;
      }
      .st-key-login_form_card button[kind="primaryFormSubmit"] p::before {
        content:"";
        display:inline-block;
        width:18px;
        height:18px;
        background-image:url("__LOGIN_BTN_SVG__");
        background-size:contain;
        background-repeat:no-repeat;
        background-position:center;
      }

      .k360-security {
        display:flex;
        align-items:center;
        justify-content:center;
        gap:10px;
        color:#607596 !important;
        font-size:12px !important;
        font-weight:500 !important;
        white-space:nowrap;
        margin-top:24px;
      }
      .k360-security::before,
      .k360-security::after {
        content:"";
        flex:1;
        height:1px;
        background:#e7eff8;
      }
      .k360-security-inner {
        display:inline-flex;
        align-items:center;
        gap:7px;
        padding:0 4px;
      }
      .k360-security svg {
        width:17px;
        height:17px;
        flex:0 0 17px;
        fill:#1e80d8;
      }
      .st-key-login_form_card [data-testid="stAlert"] {border-radius:10px;margin-top:12px;}

      @media (max-width:640px) {
        [data-testid="stAppViewContainer"]:has(.st-key-login_left) {
          background:#eef5fd !important;
        }
        .st-key-login_left {
          min-height:auto !important;
          padding:32px 24px !important;
          background:
            radial-gradient(circle at 18% 16%, rgba(240,248,255,.92) 0%, rgba(12,68,132,.65) 42%, rgba(4,42,92,.94) 100%),
            url('__FACTORY_URL__') center/cover no-repeat !important;
        }
        .st-key-login_right {
          min-height:auto !important;
          padding:28px 18px 40px !important;
          background:linear-gradient(160deg,#f5f9ff 0%,#e6f0fc 100%) !important;
        }
        .k360-left-layout {min-height:auto;gap:28px;}
        .k360-features {max-width:100%;gap:8px;}
        .k360-feature {font-size:11.5px !important;white-space:normal;}
        .k360-feature-icon {width:54px;height:54px;}
      }
    </style>
    """
    css = (css.replace("__CANVAS_URL__", canvas_url)
              .replace("__FACTORY_URL__", factory_url)
              .replace("__USER_SVG__", user_svg)
              .replace("__LOCK_SVG__", lock_svg)
              .replace("__LOGIN_BTN_SVG__", login_btn_svg))
    st.markdown(dedent(css), unsafe_allow_html=True)

    mark_fill = "#222E3B" if is_dark_mode() else "#f3f9ff"
    logo_svg = f"""<svg class="k360-mark" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
      <defs><linearGradient id="k360_login_grad" x1="8" y1="8" x2="56" y2="56" gradientUnits="userSpaceOnUse"><stop stop-color="#089fe0"/><stop offset="1" stop-color="#0667b2"/></linearGradient></defs>
      <circle cx="30" cy="34" r="21" stroke="url(#k360_login_grad)" stroke-width="10" stroke-linecap="round" stroke-dasharray="105 30"/>
      <circle cx="30" cy="34" r="11" fill="{mark_fill}" stroke="#7ccdf0" stroke-width="3"/>
      <circle cx="42" cy="22" r="3.5" fill="#078cc8"/>
      <circle cx="50" cy="14" r="4.5" fill="#0ea5e9"/>
      <path d="M35 29L42 22" stroke="#0284c7" stroke-width="2.5" stroke-linecap="round"/>
    </svg>"""

    with st.container():
        left_col, right_col = st.columns([1.06, 0.94], gap="small")
        with left_col:
            with st.container(key="login_left"):
                left_html = """
                <div class="k360-left-layout notranslate" translate="no" lang="tr">
                  <div class="k360-brand">__LOGO__<div>
                    <div class="k360-brand-name">Kalite<span>360</span></div>
                    <div class="k360-brand-tag">Veriden Kaliteye</div>
                  </div></div>
                  <div class="k360-left-copy">
                    <div class="k360-eyebrow"></div>
                    <h1 class="k360-headline">Daha Kaliteli Bir Gelecek İçin<span class="k360-hl-row2"><span class="k360-hl-accent">Akıllı</span> <span class="k360-hl-bold">Çözümler</span></span></h1>
                    <p class="k360-description">Şikâyetlerinizi yönetin, verilerinizi analiz edin,<br>kaliteyi bir adım öteye taşıyın.</p>
                    <div class="k360-features">
                      <div class="k360-feature"><span class="k360-feature-icon"><svg viewBox="0 0 24 24" fill="currentColor"><rect x="4.5" y="13" width="3.6" height="6.5" rx="1.4"/><rect x="10.2" y="6.5" width="3.6" height="13" rx="1.4"/><rect x="15.9" y="9.8" width="3.6" height="9.7" rx="1.4"/></svg></span>Analiz</div>
                      <div class="k360-feature"><span class="k360-feature-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3L19.5 6.3V11.8C19.5 16.5 16.3 19.6 12 21.4C7.7 19.6 4.5 16.5 4.5 11.8V6.3L12 3Z"/><path d="M8.8 12.1L11.1 14.4L15.6 9.8"/></svg></span>Takip</div>
                      <div class="k360-feature"><span class="k360-feature-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3.2"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.08a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.08a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg></span>Çözüm</div>
                      <div class="k360-feature"><span class="k360-feature-icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M4 15.5L9.5 10L13.2 13.5L19.5 6.8"/><path d="M15 6.8H19.5V11.3"/><path d="M6 19.5V17M11 19.5V15.8M16 19.5V13.5" stroke-opacity="0.55" stroke-width="1.8"/></svg></span>Sürekli İyileştirme</div>
                    </div>
                  </div>
                  <div class="k360-left-spacer"></div>
                </div>
                """.replace("__LOGO__", logo_svg)
                st.markdown(dedent(left_html), unsafe_allow_html=True)

        with right_col:
            with st.container(key="login_right"):
                with st.container(key="login_form_card"):
                    right_html = """
                    <div class="notranslate" translate="no" lang="tr">
                      <div class="k360-form-brand">__LOGO__<div>
                        <div class="k360-brand-name">Kalite<span>360</span></div>
                        <div class="k360-brand-tag">Veriden Kaliteye</div>
                      </div></div>
                      <div class="k360-form-divider"></div>
                      <h2 class="k360-welcome">Hoş Geldiniz</h2>
                      <p class="k360-subtitle">Hesabınıza giriş yaparak <strong>Kalite360</strong>’a erişin</p>
                    </div>
                    """.replace("__LOGO__", logo_svg)
                    st.markdown(dedent(right_html), unsafe_allow_html=True)

                    with st.form("login", clear_on_submit=False):
                        username = st.text_input(
                            "Kullanıcı Adı", placeholder="Kullanıcı Adı",
                            label_visibility="collapsed", key="login_username"
                        )
                        password = st.text_input(
                            "Şifre", type="password", placeholder="Şifre",
                            label_visibility="collapsed", key="login_password"
                        )
                        submitted = st.form_submit_button(
                            "Giriş Yap", type="primary", use_container_width=True
                        )

                    if submitted:
                        u = authenticate(username, password)
                        if u:
                            st.session_state.user = u
                            st.rerun()
                        else:
                            st.error("Kullanıcı adı veya şifre hatalı.")

                    st.markdown(dedent("""
                    <div class="k360-security notranslate" translate="no" lang="tr">
                      <span class="k360-security-inner">
                        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2 20 5.2v6c0 5.1-3.5 9.1-8 10.8-4.5-1.7-8-5.7-8-10.8v-6L12 2Z"/><path d="m8.4 12 2.5 2.4 4.9-4.9" fill="none" stroke="#fff" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/></svg>
                        Güvenli ve Kurumsal Platform
                      </span>
                    </div>
                    """), unsafe_allow_html=True)

    inject_theme_css(factory_bg_url=factory_url)


if not st.session_state.user:
    login()
    st.stop()

user = st.session_state.user

# Kalite360 Logosu + Kullanıcı Kartı
_sb_logo_fill = "#222E3B" if is_dark_mode() else "#f8fafc"
st.sidebar.markdown(f"""
<div class="kalite360-logo-wrap">
    <svg width="52" height="52" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
        <defs>
            <linearGradient id="k360_grad1" x1="8" y1="8" x2="56" y2="56" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stop-color="#0284c7"/>
                <stop offset="100%" stop-color="#0369a1"/>
            </linearGradient>
            <linearGradient id="k360_grad2" x1="12" y1="48" x2="48" y2="12" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stop-color="#e0f2fe"/>
                <stop offset="100%" stop-color="#0284c7"/>
            </linearGradient>
        </defs>
        <circle cx="30" cy="34" r="21" stroke="url(#k360_grad1)" stroke-width="10" stroke-linecap="round" stroke-dasharray="105 30"/>
        <circle cx="30" cy="34" r="11" fill="{_sb_logo_fill}" stroke="url(#k360_grad2)" stroke-width="3"/>
        <circle cx="42" cy="22" r="3.5" fill="#0284c7"/>
        <circle cx="50" cy="14" r="4.5" fill="#0ea5e9"/>
        <path d="M35 29L42 22" stroke="#0284c7" stroke-width="2.5" stroke-linecap="round"/>
    </svg>
    <div>
        <div class="kalite360-logo-title">Kalite<span>360</span></div>
        <div class="kalite360-logo-sub">Veriden Kaliteye</div>
    </div>
</div>
<div class="sidebar-user-card">
    <div class="sidebar-user-title">Kalite360</div>
    <div class="sidebar-user-meta">{user["full_name"]} <span class="sidebar-user-role">• {user["role"]}</span></div>
</div>
""", unsafe_allow_html=True)

# Şık Menü Sekmeleri ("Şikâyet Detayı" yan menüde yer almaz)
for menu_key, menu_label in MENU_ICONS.items():
    is_active = (st.session_state["page_nav"] == menu_key)
    if st.sidebar.button(
        menu_label,
        key=f"nav_btn_{menu_key}",
        type="primary" if is_active else "secondary",
        use_container_width=True
    ):
        st.session_state["page_nav"] = menu_key
        st.rerun()

page = st.session_state["page_nav"]

last_upd = _get_cached_last_update_info(get_complaints_cache_token())
st.sidebar.markdown(
    f'<div class="sidebar-sync-card" title="Son işlem: {last_upd["source"]}">'
    f'<div class="sidebar-sync-label">Son Güncelleme Zamanı</div>'
    f'<div class="sidebar-sync-time">{last_upd["formatted"]}</div>'
    f'<div class="sidebar-sync-sub">{last_upd["source"]}</div>'
    f'</div>',
    unsafe_allow_html=True,
)

st.sidebar.markdown('<div class="sidebar-bottom-divider"></div>', unsafe_allow_html=True)
if st.sidebar.button("Çıkış yap", key="btn_logout_sidebar", use_container_width=True):
    st.session_state.user = None
    st.rerun()

if page not in ("Şikâyet Detayı", "Dashboard", "Şikâyet Listesi", "Veri Aktarımı", "Yönetim", "Kullanım Kılavuzu"):
    st.title(page)

# --- ROUTER (YÖNLENDİRİCİ) ---
if page == "Dashboard":
    import views.dashboard as v_dashboard
    v_dashboard.render()
elif page == "Şikâyet Listesi":
    import views.sikayet_listesi as v_sikayet_listesi
    v_sikayet_listesi.render()
elif page == "Şikâyet Detayı":
    import views.sikayet_detayi as v_sikayet_detayi
    v_sikayet_detayi.render(user)
elif page == "Veri Aktarımı":
    import views.veri_aktarimi as v_veri_aktarimi
    v_veri_aktarimi.render(user)
elif page == "Yönetim":
    import views.yonetim as v_yonetim
    v_yonetim.render()
elif page == "Kullanım Kılavuzu":
    import views.kullanim_kilavuzu as v_kullanim_kilavuzu
    v_kullanim_kilavuzu.render()

# SOHBET ASİSTANI BİLEŞENİ
import ai_chat_widget
ai_chat_widget.render_chat()

# MERKEZİ TEMA YÖNETİMİ (TÜM SAYFA VE ALT BİLEŞENLERDE TUTARLI KARANLIK / AÇIK MOD)
inject_theme_css()