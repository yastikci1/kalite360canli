"""Kalite360 Merkezi Tema Yönetimi (Açık & Karanlık Mod + Plotly + Mobil Uyumluluk)."""
import streamlit as st
import streamlit.components.v1 as components

DARK_TOKENS = {
    "mode": "dark",
    "bg_main": "#121820",
    "bg_secondary": "#1B2531",
    "bg_card": "#222E3B",
    "bg_input": "#293746",
    "border": "#344354",
    "text_primary": "#F1F5F9",
    "text_secondary": "#A8B5C5",
    "primary": "#2695E8",
    "success": "#22C55E",
    "warning": "#F59E0B",
    "error": "#EF4444",
    "grid": "rgba(168, 181, 197, 0.16)",
    "muted_bar": "#4B5D73",
}

LIGHT_TOKENS = {
    "mode": "light",
    "bg_main": "#F4F8FE",
    "bg_secondary": "#EFF5FD",
    "bg_card": "#FFFFFF",
    "bg_input": "#F3F7FD",
    "border": "#DBE7F7",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "primary": "#2563EB",
    "success": "#16A34A",
    "warning": "#F59E0B",
    "error": "#DC2626",
    "grid": "rgba(148, 163, 184, 0.22)",
    "muted_bar": "#CBD5E1",
}


def _get_native_streamlit_theme() -> str | None:
    try:
        ctx_theme = getattr(st.context, "theme", None)
        t_type = ctx_theme.get("type") if isinstance(ctx_theme, dict) else getattr(ctx_theme, "type", None)
        t_str = str(t_type or "").strip().lower()
        return t_str if t_str in ("dark", "light") else None
    except Exception:
        return None


def get_theme_mode() -> str:
    """Aktif temayı öncelik sırasıyla belirler: URL paramı > Manuel buton seçimi > Streamlit teması > Light."""
    try:
        qp_theme = str(st.query_params.get("theme", "")).strip().lower()
        if qp_theme in ("dark", "light"):
            st.session_state["k360_theme"] = qp_theme
            st.session_state["k360_theme_manual"] = qp_theme
            return qp_theme
    except Exception:
        pass

    manual = str(st.session_state.get("k360_theme_manual", "")).strip().lower()
    if manual in ("dark", "light"):
        st.session_state["k360_theme"] = manual
        return manual

    native = _get_native_streamlit_theme()
    if native in ("dark", "light"):
        st.session_state["k360_theme"] = native
        return native

    mode = str(st.session_state.get("k360_theme", "light")).lower()
    return "dark" if mode == "dark" else "light"


def is_dark_mode() -> bool:
    return get_theme_mode() == "dark"


def set_theme_mode(mode: str):
    clean = "dark" if str(mode).lower() == "dark" else "light"
    st.session_state["k360_theme"] = clean
    st.session_state["k360_theme_manual"] = clean
    try:
        st.query_params["theme"] = clean
    except Exception:
        pass


def toggle_theme_mode():
    set_theme_mode("light" if is_dark_mode() else "dark")


def get_theme_tokens() -> dict:
    return dict(DARK_TOKENS if is_dark_mode() else LIGHT_TOKENS)


def get_nlp_badge_colors(nlp_meta: dict) -> tuple[str, str, str]:
    """NLP rozetleri için aktif temaya uygun (bg, text, border) renk üçlüsü döndürür."""
    if not is_dark_mode():
        return (
            nlp_meta.get("bg_hex", "#f1f5f9"),
            nlp_meta.get("text_hex", "#475569"),
            nlp_meta.get("border_hex", "#cbd5e1"),
        )
    fam = nlp_meta.get("color_family", "gray")
    if fam == "red":
        return ("rgba(239, 68, 68, 0.18)", "#FCA5A5", "rgba(239, 68, 68, 0.45)")
    if fam == "green":
        return ("rgba(34, 197, 94, 0.18)", "#86EFAC", "rgba(34, 197, 94, 0.45)")
    return ("rgba(168, 181, 197, 0.16)", "#E2E8F0", "#344354")


def apply_plotly_theme(fig):
    """Tüm Plotly grafiklerini aktif açık/karanlık temaya uyumlu ve okunabilir hale getirir."""
    if fig is None:
        return fig
    tok = get_theme_tokens()
    dark = tok["mode"] == "dark"

    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            color=tok["text_primary"],
            family="Inter, Segoe UI, system-ui, sans-serif",
        ),
        hoverlabel=dict(
            bgcolor="#121820" if dark else "#0f172a",
            bordercolor="#344354" if dark else "#334155",
            font=dict(color="#F1F5F9", size=12.5, family="Inter, Segoe UI, sans-serif"),
        ),
    )

    axis_keys = [k for k in fig.layout if str(k).startswith("xaxis") or str(k).startswith("yaxis")]
    for ax_name in axis_keys:
        ax_obj = getattr(fig.layout, ax_name, None)
        if ax_obj is None:
            continue
        ax_obj.update(
            tickfont=dict(color=tok["text_secondary"]),
            title=dict(font=dict(color=tok["text_secondary"])),
            gridcolor=tok["grid"],
            zerolinecolor=tok["border"],
            linecolor=tok["border"],
        )

    if fig.layout.legend is not None:
        fig.layout.legend.update(
            bgcolor="rgba(0,0,0,0)",
            font=dict(color=tok["text_primary"]),
        )

    if fig.layout.annotations:
        for ann in fig.layout.annotations:
            txt = str(getattr(ann, "text", "") or "")
            if dark:
                txt = txt.replace("#64748b", "#A8B5C5").replace("#475569", "#A8B5C5").replace("#183458", "#F1F5F9")
            else:
                txt = txt.replace("#F1F5F9", "#0F172A").replace("#A8B5C5", "#475569")
            ann.update(text=txt, font=dict(color=tok["text_primary"]))

    for trace in fig.data:
        t_type = getattr(trace, "type", "")
        if t_type == "bar":
            trace.update(textfont=dict(color=tok["text_primary"]))
        elif t_type == "pie":
            pos = getattr(trace, "textposition", None)
            trace.update(
                marker=dict(line=dict(color=tok["bg_card"], width=2)),
                textfont=dict(color="#FFFFFF" if pos == "inside" else tok["text_primary"]),
            )
        elif t_type == "scatter":
            mk = getattr(trace, "marker", None)
            if mk and getattr(mk, "line", None) and getattr(mk.line, "width", 0):
                mk.line.color = tok["bg_card"]

    return fig


def inject_theme_css(factory_bg_url: str = ""):
    """Uygulama genelinde açık/karanlık mod stillerini ve mobil uyumluluk kurallarını merkezi olarak uygular."""
    dark = is_dark_mode()
    is_manual = bool(st.session_state.get("k360_theme_manual"))

    common_css = """<style id="k360-theme-common">
        html, body {
            overflow-x: hidden !important;
            max-width: 100vw !important;
        }
        iframe[title="streamlit_component"],
        div[data-testid="stElementContainer"]:has(iframe[height="0"]) {
            height: 0 !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }
        @media (max-width: 768px) {
            [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMainBlockContainer"],
            [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) .block-container {
                padding-left: 0.75rem !important;
                padding-right: 0.75rem !important;
                padding-top: 0.9rem !important;
            }
            div[data-testid="stPopoverBody"]:has(.k360-ai-pop-marker),
            div[data-baseweb="popover"]:has(.k360-ai-pop-marker) > div {
                width: calc(100vw - 16px) !important;
                min-width: calc(100vw - 16px) !important;
                max-width: calc(100vw - 16px) !important;
                height: calc(100dvh - 88px) !important;
                max-height: calc(100dvh - 88px) !important;
                padding: 12px 14px !important;
                border-radius: 16px !important;
            }
            .st-key-k360_ai_seg_tabs [data-testid="stHorizontalBlock"] {
                flex-wrap: wrap !important;
            }
            .k360-conv-tbl-wrap {
                overflow-x: auto !important;
                -webkit-overflow-scrolling: touch;
            }
            .k360-conv-tbl {
                min-width: 540px;
            }
            .k360-wf-kpi-grid {
                grid-template-columns: 1fr 1fr !important;
            }
        }
        @media (max-width: 480px) {
            .k360-wf-kpi-grid {
                grid-template-columns: 1fr !important;
            }
            .st-key-k360_fab_wrap,
            .st-key-k360_ai_fab_wrap,
            .st-key-k360_ai_fab_wrap div[data-testid="stPopover"] {
                bottom: 14px !important;
                right: 14px !important;
            }
        }
    </style>"""
    st.markdown(common_css, unsafe_allow_html=True)

    # =========================================================================
    # AÇIK MOD (LIGHT MODE) — TAM KAPSAMLI KURUMSAL STİL
    # =========================================================================
    light_css = """<style id="k360-theme-light">
        html[data-k360-theme="light"] {
            color-scheme: light !important;
            --k360-bg-main: #F4F8FE;
            --k360-bg-sec: #EFF5FD;
            --k360-bg-card: #FFFFFF;
            --k360-bg-input: #F3F7FD;
            --k360-border: #DBE7F7;
            --k360-text: #0F172A;
            --k360-text-sec: #475569;
            --k360-primary: #2563EB;
            --text-color: #0F172A !important;
            --background-color: #F4F8FE !important;
            --secondary-background-color: #EFF5FD !important;
            --primary-color: #2563EB !important;
            --gdg-bg-cell: #FFFFFF !important;
            --gdg-bg-cell-medium: #F8FBFF !important;
            --gdg-bg-header: #E8F1FD !important;
            --gdg-bg-header-has-focus: #DCE9FC !important;
            --gdg-bg-header-hovered: #E0ECFC !important;
            --gdg-text-dark: #0F172A !important;
            --gdg-text-medium: #475569 !important;
            --gdg-text-light: #64748B !important;
            --gdg-text-header: #0D264A !important;
            --gdg-text-header-selected: #0B2447 !important;
            --gdg-border-color: #E2ECF8 !important;
            --gdg-horizontal-border-color: #E2ECF8 !important;
            --gdg-accent-color: #2563EB !important;
            --gdg-accent-fg: #FFFFFF !important;
            --gdg-accent-light: rgba(37, 99, 235, 0.12) !important;
            --gdg-bg-bubble: #EFF6FF !important;
            --gdg-bg-bubble-selected: #2563EB !important;
        }

        /* 1. Ana Zemin ve Metinler (Giriş Ekranı Hariç) */
        html[data-k360-theme="light"]:not(:has(.st-key-login_left)),
        html[data-k360-theme="light"] body:not(:has(.st-key-login_left)),
        html[data-k360-theme="light"] .stApp:not(:has(.st-key-login_left)),
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)),
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stAppViewContainer"]:not(:has(.st-key-login_left)) [data-testid="stMain"] {
            background: linear-gradient(180deg, #F4F8FE 0%, #EEF4FC 100%) !important;
            color: #0F172A !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stHeader"] {
            background: transparent !important;
        }

        /* 2. Ferah Kurumsal Light Sidebar */
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"],
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] > div:first-child,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebarContent"] {
            background: linear-gradient(180deg, #FFFFFF 0%, #F1F6FD 100%) !important;
            border-right: 1px solid #D6E4F5 !important;
            color: #0F172A !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .kalite360-logo-title {
            color: #0B2447 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .kalite360-logo-title span {
            color: #0284C7 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .kalite360-logo-sub {
            color: #475569 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .sidebar-user-card {
            background: #FFFFFF !important;
            border: 1px solid #D6E4F5 !important;
            box-shadow: 0 4px 12px rgba(15, 52, 108, 0.05) !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .sidebar-user-title {
            color: #0B2447 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .sidebar-user-meta {
            color: #334155 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .sidebar-user-role {
            color: #2563EB !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="secondary"] {
            background: transparent !important;
            border: 1px solid transparent !important;
            color: #334155 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="secondary"] p,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="secondary"] span {
            color: #334155 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="secondary"]:hover {
            background: #E8F1FD !important;
            border-color: #C7DDF8 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="secondary"]:hover p {
            color: #1D4ED8 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="primary"] {
            background: linear-gradient(135deg, #EFF6FF 0%, #DBEAFE 100%) !important;
            border: 1px solid #60A5FA !important;
            box-shadow: 0 4px 12px rgba(37, 99, 235, 0.12) !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="primary"] p,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="primary"] span {
            color: #1D4ED8 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] .st-key-k360_theme_toggle_wrap button {
            background: #FFFFFF !important;
            border: 1px solid #C7DDF8 !important;
            color: #0F294D !important;
            justify-content: center !important;
            box-shadow: 0 2px 8px rgba(15, 52, 108, 0.05) !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] .st-key-k360_theme_toggle_wrap button p {
            color: #0F294D !important;
            font-weight: 700 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSidebar"] .st-key-k360_theme_toggle_wrap button:hover {
            background: #EFF6FF !important;
            border-color: #2563EB !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .sidebar-sync-card {
            background: #FFFFFF !important;
            border: 1px solid #D6E4F5 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .sidebar-sync-label,
        html[data-k360-theme="light"] body:not(#_k360_) .sidebar-sync-sub {
            color: #64748B !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .sidebar-sync-time {
            color: #0B2447 !important;
        }

        /* 3. Tipografi ve Etiketler (Koyu Banner Metinleri Hariç) */
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stMainBlockContainer"] [data-testid="stMarkdownContainer"] p:not(.kk-hero-text):not(.k360-ecard-s):not(.k360-sim-dna-sub):not(.k360-sim-dec-s):not(.k360-description),
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stMainBlockContainer"] [data-testid="stMarkdownContainer"] li,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stWidgetLabel"] p,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stWidgetLabel"] label,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stCheckbox"] label p,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stRadio"] label p {
            color: #0F172A !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .kk-hero-title,
        html[data-k360-theme="light"] body:not(#_k360_) .k360-ecard-t,
        html[data-k360-theme="light"] body:not(#_k360_) .k360-sim-dna-title,
        html[data-k360-theme="light"] body:not(#_k360_) .k360-sim-dec-t {
            color: #FFFFFF !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) .kk-hero-text,
        html[data-k360-theme="light"] body:not(#_k360_) .k360-ecard-s,
        html[data-k360-theme="light"] body:not(#_k360_) .k360-sim-dna-sub,
        html[data-k360-theme="light"] body:not(#_k360_) .k360-sim-dec-s {
            color: #DBEAFE !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stCaptionContainer"],
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stCaptionContainer"] p {
            color: #475569 !important;
        }

        /* 4. Form Girdileri, Selectbox, DateInput, TextArea */
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stTextInput"] [data-baseweb="input"],
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stNumberInput"] [data-baseweb="input"],
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stDateInput"] [data-baseweb="input"],
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stDateInputField"],
        html[data-k360-theme="light"] body:not(#_k360_) [data-baseweb="select"] > div,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stTextArea"] [data-baseweb="textarea"],
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stTextArea"] textarea {
            background-color: #F3F7FD !important;
            border-color: #D5E2F4 !important;
            color: #0F294D !important;
            -webkit-text-fill-color: #0F294D !important;
            caret-color: #2563EB !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stTextInput"] input,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stNumberInput"] input,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stDateInput"] input,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSelectbox"] input,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stMultiSelect"] input,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSelectbox"] [data-baseweb="select"] span,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stMultiSelect"] [data-baseweb="select"] span {
            color: #0F294D !important;
            -webkit-text-fill-color: #0F294D !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stSelectbox"] svg,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stMultiSelect"] svg,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stDateInput"] svg {
            color: #475569 !important;
            fill: currentColor !important;
        }

        /* 5. Açılır Menüler, Popover, Takvim, Expander, Alert */
        html[data-k360-theme="light"] body:not(#_k360_) div[data-baseweb="popover"]:not(:has(.k360-ai-pop-marker)) > div,
        html[data-k360-theme="light"] body:not(#_k360_) div[data-testid="stPopoverBody"]:not(:has(.k360-ai-pop-marker)),
        html[data-k360-theme="light"] body:not(#_k360_) div[data-baseweb="menu"],
        html[data-k360-theme="light"] body:not(#_k360_) ul[data-testid="stSelectboxVirtualDropdown"],
        html[data-k360-theme="light"] body:not(#_k360_) [role="listbox"],
        html[data-k360-theme="light"] body:not(#_k360_) [data-baseweb="calendar"],
        html[data-k360-theme="light"] body:not(#_k360_) [data-baseweb="datepicker"] {
            background-color: #FFFFFF !important;
            border: 1px solid #D6E4F5 !important;
            color: #0F172A !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [role="option"],
        html[data-k360-theme="light"] body:not(#_k360_) li[role="option"] {
            background-color: transparent !important;
            color: #0F172A !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [role="option"]:hover,
        html[data-k360-theme="light"] body:not(#_k360_) [role="option"][aria-selected="true"] {
            background-color: #EFF6FF !important;
            color: #1D4ED8 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stExpander"] {
            background: #FFFFFF !important;
            border: 1px solid #DBE7F7 !important;
            color: #0F172A !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stExpander"] summary,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stExpander"] summary p {
            color: #0B2447 !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stMainBlockContainer"] .stButton > button[kind="secondary"],
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stMainBlockContainer"] .stDownloadButton > button[kind="secondary"] {
            background: #FFFFFF !important;
            border: 1px solid #CFE0F5 !important;
            color: #0F294D !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stMainBlockContainer"] .stButton > button[kind="secondary"] p {
            color: #0F294D !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stAlert"] {
            background-color: #FFFFFF !important;
            border: 1px solid #DBE7F7 !important;
            color: #0F172A !important;
        }
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stFileUploader"] section,
        html[data-k360-theme="light"] body:not(#_k360_) [data-testid="stFileUploaderDropzone"] {
            background-color: #F8FBFF !important;
            border: 1.5px dashed #BFDBFE !important;
            color: #0F294D !important;
        }

        /* 6. Streamlit Native Dark iken kullanıcı Light moda geçtiyse DataFrame canvas uyumu */
        html[data-k360-theme="light"][data-k360-native-dark="1"] body:not(#_k360_) [data-testid="stDataFrame"] [data-testid="stDataFrameGlideDataEditor"],
        html[data-k360-theme="light"][data-k360-native-dark="1"] body:not(#_k360_) [data-testid="stDataFrame"] canvas {
            filter: invert(0.92) hue-rotate(180deg) contrast(0.96) !important;
        }

        /* 7. Plotly Anlık Light Mod Metin Uyumu */
        html[data-k360-theme="light"] body:not(#_k360_) .js-plotly-plot .xtick text,
        html[data-k360-theme="light"] body:not(#_k360_) .js-plotly-plot .ytick text,
        html[data-k360-theme="light"] body:not(#_k360_) .js-plotly-plot .legendtext,
        html[data-k360-theme="light"] body:not(#_k360_) .js-plotly-plot .gtitle,
        html[data-k360-theme="light"] body:not(#_k360_) .js-plotly-plot .xtitle,
        html[data-k360-theme="light"] body:not(#_k360_) .js-plotly-plot .ytitle {
            fill: #0F172A !important;
        }
    </style>"""
    st.markdown(light_css, unsafe_allow_html=True)

    login_left_bg = (
        f"linear-gradient(145deg, rgba(18, 24, 32, 0.93) 0%, rgba(27, 37, 49, 0.87) 52%, rgba(18, 24, 32, 0.96) 100%), "
        f"url('{factory_bg_url}') center/cover no-repeat"
        if factory_bg_url
        else "linear-gradient(145deg, #121820 0%, #1B2531 55%, #162231 100%)"
    )

    df_canvas_fallback_css = """
        html[data-k360-theme="dark"][data-k360-native-dark="0"] body:not(#_k360_) [data-testid="stDataFrame"] [data-testid="stDataFrameGlideDataEditor"],
        html[data-k360-theme="dark"][data-k360-native-dark="0"] body:not(#_k360_) [data-testid="stDataFrame"] canvas {
            filter: invert(0.88) hue-rotate(180deg) contrast(0.95) !important;
        }
        """

    dark_css = f"""<style id="k360-theme-dark">
        html[data-k360-theme="dark"] {{
            color-scheme: dark !important;
            --k360-bg-main: #121820;
            --k360-bg-sec: #1B2531;
            --k360-bg-card: #222E3B;
            --k360-bg-input: #293746;
            --k360-border: #344354;
            --k360-text: #F1F5F9;
            --k360-text-sec: #A8B5C5;
            --k360-primary: #2695E8;
            --k360-success: #22C55E;
            --k360-warning: #F59E0B;
            --k360-error: #EF4444;
            --text-color: #F1F5F9;
            --background-color: #121820;
            --secondary-background-color: #1B2531;
            --primary-color: #2695E8;
            --gdg-bg-cell: #222E3B !important;
            --gdg-bg-cell-medium: #1B2531 !important;
            --gdg-bg-header: #1B2531 !important;
            --gdg-bg-header-has-focus: #293746 !important;
            --gdg-bg-header-hovered: #293746 !important;
            --gdg-text-dark: #F1F5F9 !important;
            --gdg-text-medium: #A8B5C5 !important;
            --gdg-text-light: #94A3B8 !important;
            --gdg-text-header: #F1F5F9 !important;
            --gdg-text-header-selected: #FFFFFF !important;
            --gdg-border-color: #344354 !important;
            --gdg-horizontal-border-color: #344354 !important;
            --gdg-accent-color: #2695E8 !important;
            --gdg-accent-fg: #FFFFFF !important;
            --gdg-accent-light: rgba(38, 149, 232, 0.22) !important;
            --gdg-bg-bubble: #293746 !important;
            --gdg-bg-bubble-selected: #2695E8 !important;
            --gdg-bg-search-result: rgba(38, 149, 232, 0.25) !important;
            --gdg-link-color: #2695E8 !important;
        }}

        html[data-k360-theme="dark"],
        html[data-k360-theme="dark"] body,
        html[data-k360-theme="dark"] .stApp,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stAppViewContainer"],
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stAppViewContainer"]:has(.k360-dash-marker),
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stAppViewContainer"]:has(.sl-page-root),
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stAppViewContainer"]:has(.k360-detail-marker),
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stAppViewContainer"]:has(.va-page-root),
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stAppViewContainer"]:has(.yn-page-root),
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stAppViewContainer"]:has(.kk-page-root),
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stMain"] {{
            background: #121820 !important;
            background-image: none !important;
            color: #F1F5F9 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stHeader"] {{
            background: transparent !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-login_left {{
            background: {login_left_bg} !important;
            border-right: 1px solid #344354 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-login_right {{
            background: #121820 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-login_form_card {{
            background: #222E3B !important;
            border: 1px solid #344354 !important;
            box-shadow: 0 24px 56px rgba(0, 0, 0, 0.42) !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .k360-brand-name,
        html[data-k360-theme="dark"] body:not(#_k360_) h2.k360-welcome {{
            color: #F1F5F9 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .k360-brand-name span {{
            color: #2695E8 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .k360-brand-tag,
        html[data-k360-theme="dark"] body:not(#_k360_) .k360-subtitle,
        html[data-k360-theme="dark"] body:not(#_k360_) .k360-security {{
            color: #A8B5C5 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stSidebar"],
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stSidebar"] > div:first-child,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stSidebarContent"] {{
            background: #1B2531 !important;
            border-right: 1px solid #344354 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .kalite360-logo-title,
        html[data-k360-theme="dark"] body:not(#_k360_) .sidebar-user-title,
        html[data-k360-theme="dark"] body:not(#_k360_) .sidebar-sync-time {{
            color: #F1F5F9 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .kalite360-logo-sub,
        html[data-k360-theme="dark"] body:not(#_k360_) .sidebar-user-meta,
        html[data-k360-theme="dark"] body:not(#_k360_) .sidebar-sync-label,
        html[data-k360-theme="dark"] body:not(#_k360_) .sidebar-sync-sub {{
            color: #A8B5C5 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .sidebar-user-card,
        html[data-k360-theme="dark"] body:not(#_k360_) .sidebar-sync-card {{
            background: #222E3B !important;
            border: 1px solid #344354 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stSidebar"] .st-key-k360_theme_toggle_wrap button {{
            background: #222E3B !important;
            border: 1px solid #344354 !important;
            color: #F1F5F9 !important;
            justify-content: center !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stSidebar"] .st-key-k360_theme_toggle_wrap button p {{
            color: #F1F5F9 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="secondary"] p {{
            color: #A8B5C5 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="secondary"]:hover {{
            background: #222E3B !important;
            border-color: #344354 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="primary"] {{
            background: rgba(38, 149, 232, 0.18) !important;
            border: 1px solid #2695E8 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stSidebar"] button[kind="primary"] p {{
            color: #F1F5F9 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stMainBlockContainer"] h1:not(.k360-headline),
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stMainBlockContainer"] h2,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stMainBlockContainer"] h3,
        html[data-k360-theme="dark"] body:not(#_k360_) .dash-header-title,
        html[data-k360-theme="dark"] body:not(#_k360_) .sl-header-title,
        html[data-k360-theme="dark"] body:not(#_k360_) .va-header-title,
        html[data-k360-theme="dark"] body:not(#_k360_) .yn-header-title,
        html[data-k360-theme="dark"] body:not(#_k360_) .kk-header-title,
        html[data-k360-theme="dark"] body:not(#_k360_) .aligned-section-title,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stMarkdownContainer"] p,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stMarkdownContainer"] li,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stWidgetLabel"] p,
        html[data-k360-theme="dark"] body:not(#_k360_) .dash-fld-lbl,
        html[data-k360-theme="dark"] body:not(#_k360_) .sl-fld-lbl {{
            color: #F1F5F9 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .dash-header-sub,
        html[data-k360-theme="dark"] body:not(#_k360_) .sl-header-sub,
        html[data-k360-theme="dark"] body:not(#_k360_) .va-header-sub,
        html[data-k360-theme="dark"] body:not(#_k360_) .yn-header-sub,
        html[data-k360-theme="dark"] body:not(#_k360_) .kk-header-sub,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stCaptionContainer"] p {{
            color: #A8B5C5 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stTextInput"] [data-baseweb="input"],
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stNumberInput"] [data-baseweb="input"],
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stDateInput"] [data-baseweb="input"],
        html[data-k360-theme="dark"] body:not(#_k360_) [data-baseweb="select"] > div,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stTextArea"] [data-baseweb="textarea"],
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stTextArea"] textarea {{
            background-color: #293746 !important;
            border-color: #344354 !important;
            color: #F1F5F9 !important;
            -webkit-text-fill-color: #F1F5F9 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stTextInput"] input,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stDateInput"] input,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stSelectbox"] span {{
            color: #F1F5F9 !important;
            -webkit-text-fill-color: #F1F5F9 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-dash_filter_card_sikayet,
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-dash_filter_card_ariza,
        html[data-k360-theme="dark"] body:not(#_k360_) .kpi-card,
        html[data-k360-theme="dark"] body:not(#_k360_) [class*="st-key-dash_chart_"],
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-sl_filter_card,
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-sl_table_card,
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-sl_delete_card,
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-va_nav_card,
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-va_main_card,
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-va_sub_card,
        html[data-k360-theme="dark"] body:not(#_k360_) .yn-status-card,
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-yn_card_tr,
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-yn_card_clean,
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-yn_card_mail,
        html[data-k360-theme="dark"] body:not(#_k360_) .st-key-yn_card_users,
        html[data-k360-theme="dark"] body:not(#_k360_) .k360-v2-card,
        html[data-k360-theme="dark"] body:not(#_k360_) .k360-card,
        html[data-k360-theme="dark"] body:not(#_k360_) .kk-step-card,
        html[data-k360-theme="dark"] body:not(#_k360_) .kk-card,
        html[data-k360-theme="dark"] body:not(#_k360_) .kk-card-full,
        html[data-k360-theme="dark"] body:not(#_k360_) [data-testid="stExpander"] {{
            background: #222E3B !important;
            border-color: #344354 !important;
            color: #F1F5F9 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) div[data-baseweb="popover"]:not(:has(.k360-ai-pop-marker)) > div,
        html[data-k360-theme="dark"] body:not(#_k360_) [role="listbox"] {{
            background-color: #222E3B !important;
            border: 1px solid #344354 !important;
            color: #F1F5F9 !important;
        }}
        html[data-k360-theme="dark"] body:not(#_k360_) .js-plotly-plot .xtick text,
        html[data-k360-theme="dark"] body:not(#_k360_) .js-plotly-plot .ytick text,
        html[data-k360-theme="dark"] body:not(#_k360_) .js-plotly-plot .legendtext {{
            fill: #F1F5F9 !important;
        }}
        {df_canvas_fallback_css}
    </style>"""
    st.markdown(dark_css, unsafe_allow_html=True)

    # İstemci tarafı güvenli tema senkronizasyonu (Light modu ASLA OS dark moduna ezdırmez)
    init_dark_js = "true" if dark else "false"
    is_manual_js = "true" if is_manual else "false"
    components.html(
        f"""<script>
        (function() {{
            try {{
                var w = window.parent;
                var doc = w.document;
                var htmlEl = doc.documentElement;
                var pyInitDark = {init_dark_js};
                var pyIsManual = {is_manual_js};

                function detectStreamlitStorageTheme() {{
                    try {{
                        var keys = [];
                        for (var i = 0; i < w.localStorage.length; i++) {{
                            var k = w.localStorage.key(i);
                            if (k && k.indexOf("stActiveTheme") === 0) keys.push(k);
                        }}
                        // En güncel / spesifik anahtarı kontrol et
                        for (var j = keys.length - 1; j >= 0; j--) {{
                            var raw = w.localStorage.getItem(keys[j]);
                            if (!raw) continue;
                            var parsed = JSON.parse(raw);
                            var name = String((parsed && parsed.name) || "").trim().toLowerCase();
                            if (name.indexOf("light") !== -1) return false;
                            if (name.indexOf("dark") !== -1) return true;
                            if (name.indexOf("auto") !== -1 || name.indexOf("system") !== -1) {{
                                return !!(w.matchMedia && w.matchMedia("(prefers-color-scheme: dark)").matches);
                            }}
                            var base = parsed && parsed.themeInput && parsed.themeInput.base;
                            if (base === 0 || String(base).toLowerCase() === "light") return false;
                            if (base === 1 || String(base).toLowerCase() === "dark") return true;
                        }}
                    }} catch (e) {{}}
                    return null;
                }}

                function detectEffectiveTheme() {{
                    var stDark = detectStreamlitStorageTheme();
                    var isNativeDark = stDark === true;

                    // 1. URL query param (?theme=light veya ?theme=dark) her zaman kazanır
                    try {{
                        var sp = new URLSearchParams(w.location.search);
                        var qp = (sp.get("theme") || "").toLowerCase();
                        if (qp === "dark") return {{ dark: true, nativeDark: isNativeDark }};
                        if (qp === "light") return {{ dark: false, nativeDark: isNativeDark }};
                    }} catch (e) {{}}

                    // 2. Kullanıcı uygulama içindeki butondan manuel seçtiyse ona uy
                    if (pyIsManual) {{
                        return {{ dark: pyInitDark, nativeDark: isNativeDark }};
                    }}

                    // 3. Streamlit Settings -> Theme seçimi netse ona uy
                    if (stDark !== null) {{
                        return {{ dark: stDark, nativeDark: stDark }};
                    }}

                    // 4. Hiçbiri yoksa Python'ın (st.context.theme) değerine uy; OS dark moduna körü körüne düşme
                    return {{ dark: pyInitDark, nativeDark: pyInitDark }};
                }}

                function applyTheme() {{
                    var stt = detectEffectiveTheme();
                    var nextVal = stt.dark ? "dark" : "light";
                    var nextNative = stt.nativeDark ? "1" : "0";
                    if (htmlEl.getAttribute("data-k360-theme") !== nextVal) {{
                        htmlEl.setAttribute("data-k360-theme", nextVal);
                    }}
                    if (htmlEl.getAttribute("data-k360-native-dark") !== nextNative) {{
                        htmlEl.setAttribute("data-k360-native-dark", nextNative);
                    }}
                }}

                // Her rerun'da güncel Python state'ini window'a yaz ki eski interval eski değeri basmasın
                w.__k360ApplyTheme = applyTheme;
                applyTheme();

                if (!w.__k360ThemeWatcherInstalled) {{
                    w.__k360ThemeWatcherInstalled = true;
                    w.addEventListener("storage", function() {{
                        if (w.__k360ApplyTheme) w.__k360ApplyTheme();
                    }});
                    doc.addEventListener("click", function() {{
                        setTimeout(function() {{ if (w.__k360ApplyTheme) w.__k360ApplyTheme(); }}, 60);
                        setTimeout(function() {{ if (w.__k360ApplyTheme) w.__k360ApplyTheme(); }}, 220);
                    }}, true);
                    w.setInterval(function() {{
                        if (w.__k360ApplyTheme) w.__k360ApplyTheme();
                    }}, 500);
                }}
            }} catch (e) {{}}
        }})();
        </script>""",
        height=0,
    )