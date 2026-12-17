import streamlit as st


def render():
    st.markdown("""<style>
        [data-testid="stAppViewContainer"]:has(.kk-page-root) {
            background:
                radial-gradient(ellipse 68% 48% at 88% 4%, rgba(203, 224, 252, 0.52) 0%, rgba(230, 241, 254, 0.22) 52%, transparent 78%),
                radial-gradient(ellipse 55% 45% at 96% 92%, rgba(214, 231, 253, 0.40) 0%, transparent 70%),
                linear-gradient(180deg, #f4f8fe 0%, #eff5fd 100%) !important;
        }
        [data-testid="stAppViewContainer"]:has(.kk-page-root) [data-testid="stHeaderActionElements"] {
            display: none !important;
        }

        /* Üst Başlık */
        .kk-page-header {
            display: flex; align-items: center; gap: 15px;
            margin: 0 0 16px 0; padding: 2px 0 4px 0;
        }
        .kk-header-badge {
            width: 52px; height: 52px; flex: 0 0 52px;
            border-radius: 14px;
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
            box-shadow: 0 8px 20px rgba(37, 99, 235, 0.24), inset 0 1px 1px rgba(255, 255, 255, 0.28);
            display: flex; align-items: center; justify-content: center; color: #ffffff;
        }
        .kk-header-badge svg { width: 27px; height: 27px; }
        .kk-header-title {
            font-size: 1.9rem !important; font-weight: 800 !important;
            color: #0b2447 !important; letter-spacing: -0.55px !important;
            line-height: 1.12 !important; margin: 0 !important; padding: 0 !important;
        }
        .kk-header-sub {
            font-size: 0.92rem !important; font-weight: 500 !important;
            color: #5a7194 !important; margin: 3px 0 0 0 !important;
        }

        /* Ana Sekme (Tab) Barı */
        .block-container:has(.kk-page-root) [data-baseweb="tab-list"] {
            gap: 18px !important;
            background: linear-gradient(90deg, #ffffff 0%, #eef5fd 68%, #e1effc 100%) !important;
            border: 1px solid #dbe7f5 !important;
            border-radius: 14px !important;
            padding: 4px 18px 0 18px !important;
            margin-bottom: 16px !important;
            box-shadow: 0 3px 12px rgba(15, 38, 74, 0.04) !important;
        }
        .block-container:has(.kk-page-root) [data-baseweb="tab"] {
            padding: 11px 4px 12px 4px !important;
            background: transparent !important;
            white-space: nowrap !important;
            font-size: 0.88rem !important;
            font-weight: 600 !important;
            color: #475569 !important;
        }
        .block-container:has(.kk-page-root) [data-baseweb="tab"][aria-selected="true"],
        .block-container:has(.kk-page-root) [role="tab"][aria-selected="true"] {
            color: #155eef !important;
            font-weight: 750 !important;
        }
        .block-container:has(.kk-page-root) [data-baseweb="tab-highlight"],
        .block-container:has(.kk-page-root) .react-aria-SelectionIndicator {
            background: #155eef !important;
            height: 3px !important;
            border-radius: 3px 3px 0 0 !important;
        }

        /* Alt Pencere (Buton Görünümlü Sekme) Tasarımı */
        .st-key-kk_sub_pages [data-baseweb="tab-list"],
        .st-key-kk_sub_algo [data-baseweb="tab-list"] {
            gap: 8px !important;
            background: #e9f2fc !important;
            border: 1px solid #d4e3f6 !important;
            border-radius: 14px !important;
            padding: 6px !important;
            margin-top: 2px !important;
            margin-bottom: 16px !important;
            box-shadow: inset 0 1px 3px rgba(15, 38, 74, 0.05) !important;
        }
        .st-key-kk_sub_pages [data-baseweb="tab-border"],
        .st-key-kk_sub_pages [data-baseweb="tab-highlight"],
        .st-key-kk_sub_pages .react-aria-SelectionIndicator,
        .st-key-kk_sub_algo [data-baseweb="tab-border"],
        .st-key-kk_sub_algo [data-baseweb="tab-highlight"],
        .st-key-kk_sub_algo .react-aria-SelectionIndicator {
            display: none !important;
        }
        .st-key-kk_sub_pages [data-baseweb="tab"],
        .st-key-kk_sub_pages [role="tab"],
        .st-key-kk_sub_algo [data-baseweb="tab"],
        .st-key-kk_sub_algo [role="tab"] {
            flex: 1 1 auto !important;
            justify-content: center !important;
            padding: 9px 14px !important;
            border-radius: 10px !important;
            background: #ffffff !important;
            border: 1px solid #d4e3f6 !important;
            white-space: nowrap !important;
            font-size: 0.85rem !important;
            font-weight: 700 !important;
            color: #1e3a5f !important;
            box-shadow: 0 2px 6px rgba(15, 38, 74, 0.04) !important;
            transition: all 0.16s ease !important;
        }
        .st-key-kk_sub_pages [data-baseweb="tab"]:hover,
        .st-key-kk_sub_pages [role="tab"]:hover,
        .st-key-kk_sub_algo [data-baseweb="tab"]:hover,
        .st-key-kk_sub_algo [role="tab"]:hover {
            background: #eff6ff !important;
            border-color: #93c5fd !important;
            color: #1d4ed8 !important;
            transform: translateY(-1px) !important;
        }
        .st-key-kk_sub_pages [data-baseweb="tab"][aria-selected="true"],
        .st-key-kk_sub_pages [role="tab"][aria-selected="true"],
        .st-key-kk_sub_algo [data-baseweb="tab"][aria-selected="true"],
        .st-key-kk_sub_algo [role="tab"][aria-selected="true"] {
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
            border: 1px solid #1d4ed8 !important;
            color: #ffffff !important;
            box-shadow: 0 6px 14px rgba(37, 99, 235, 0.26) !important;
            transform: none !important;
        }
        .st-key-kk_sub_pages [role="tab"][aria-selected="true"] p,
        .st-key-kk_sub_pages [role="tab"][aria-selected="true"] span,
        .st-key-kk_sub_pages [role="tab"][aria-selected="true"] svg,
        .st-key-kk_sub_algo [role="tab"][aria-selected="true"] p,
        .st-key-kk_sub_algo [role="tab"][aria-selected="true"] span,
        .st-key-kk_sub_algo [role="tab"][aria-selected="true"] svg {
            color: #ffffff !important;
            fill: currentColor !important;
            font-weight: 750 !important;
        }

        /* Hero Bilgi Bannerı */
        .kk-hero {
            background: linear-gradient(135deg, #092c5e 0%, #124891 58%, #1d62bd 100%);
            border: 1px solid #0c3973;
            border-radius: 18px;
            padding: 20px 24px;
            color: #ffffff;
            box-shadow: 0 10px 28px rgba(9, 44, 94, 0.14);
            margin-bottom: 16px;
        }
        .kk-hero-title { font-size: 1.15rem; font-weight: 800; color: #ffffff; margin: 0 0 6px 0; }
        .kk-hero-text { font-size: 0.88rem; color: #dbeafe; margin: 0; line-height: 1.55; }

        /* 4 Adımlı Hızlı Başlangıç Grid */
        .kk-step-grid {
            display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 14px; margin-bottom: 16px;
        }
        .kk-step-card {
            background: #ffffff; border: 1px solid #dbe7f7; border-radius: 16px;
            padding: 18px 18px 16px 18px;
            box-shadow: 0 8px 24px rgba(15, 52, 108, 0.05);
            border-top: 3.5px solid #2563eb;
        }
        .kk-step-num {
            display: inline-flex; align-items: center; justify-content: center;
            width: 28px; height: 28px; border-radius: 8px;
            background: #e8f2fe; color: #1d4ed8; font-size: 0.82rem; font-weight: 800;
            margin-bottom: 10px;
        }
        .kk-step-t { font-size: 0.96rem; font-weight: 800; color: #0b2447; margin: 0 0 6px 0; }
        .kk-step-d { font-size: 0.82rem; color: #475569; line-height: 1.5; margin: 0; }

        /* Rehber Kartları */
        .kk-card-grid {
            display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 16px; margin-bottom: 16px;
        }
        .kk-card-grid-3 {
            display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px; margin-bottom: 16px;
        }
        .kk-card {
            background: #ffffff; border: 1px solid #dbe7f7; border-radius: 18px;
            padding: 20px 22px; box-shadow: 0 8px 24px rgba(15, 52, 108, 0.05);
        }
        .kk-card-full {
            background: #ffffff; border: 1px solid #dbe7f7; border-radius: 18px;
            padding: 20px 22px; box-shadow: 0 8px 24px rgba(15, 52, 108, 0.05);
            margin-bottom: 16px;
        }
        .kk-card-hdr {
            display: flex; align-items: center; gap: 11px; margin-bottom: 12px;
            padding-bottom: 10px; border-bottom: 1px solid #ebf1fa;
        }
        .kk-card-ic {
            width: 36px; height: 36px; flex: 0 0 36px; border-radius: 10px;
            background: #e8f2fe; color: #2563eb; border: 1px solid #cfe1f8;
            display: inline-flex; align-items: center; justify-content: center;
        }
        .kk-card-ic svg { width: 19px; height: 19px; }
        .kk-card-title { font-size: 1.04rem; font-weight: 800; color: #0b2447; margin: 0; }
        .kk-card-sub { font-size: 0.79rem; color: #64748b; margin: 2px 0 0 0; }
        .kk-list {
            margin: 0; padding-left: 18px; color: #334155; font-size: 0.85rem; line-height: 1.62;
        }
        .kk-list li { margin-bottom: 6px; }
        .kk-list strong { color: #0f294d; }

        /* Bilgi / İpucu Şeridi */
        .kk-callout {
            background: #eff6ff; border: 1px solid #cfe1f8; border-left: 4px solid #2563eb;
            border-radius: 12px; padding: 12px 15px; margin-top: 12px;
            font-size: 0.83rem; color: #1e3a5f; line-height: 1.55;
        }
        .kk-callout.warn {
            background: #fffbeb; border-color: #fde68a; border-left-color: #d97706; color: #78350f;
        }
        .kk-inner-box {
            background: #f8fbff; border: 1px solid #dfeaf8; border-radius: 13px; padding: 14px 16px;
        }
        .kk-prose-p {
            font-size: 0.84rem; color: #334155; line-height: 1.58; margin: 0 0 10px 0;
        }

        /* Formül ve Örnek Kutuları */
        .kk-nlp-split {
            display: grid; grid-template-columns: minmax(0, 1.12fr) minmax(0, 0.95fr);
            gap: 18px; margin-top: 14px;
        }
        .kk-sub-title {
            font-size: 0.84rem; font-weight: 800; color: #0b2447;
            text-transform: uppercase; letter-spacing: 0.03em;
            margin: 0 0 8px 0;
        }
        .kk-formula-box {
            background: #f8fbff; border: 1px solid #d4e3f6; border-left: 4px solid #2563eb;
            border-radius: 12px; padding: 12px 15px; margin-bottom: 10px;
        }
        .kk-formula-lbl {
            font-size: 0.76rem; font-weight: 750; color: #1d4ed8;
            text-transform: uppercase; letter-spacing: 0.03em; margin-bottom: 4px;
        }
        .kk-formula-eq {
            font-family: 'Consolas', 'Courier New', monospace;
            font-size: 0.84rem; font-weight: 700; color: #0b2447;
            background: #ffffff; border: 1px solid #e2ecf8;
            border-radius: 8px; padding: 7px 11px; margin: 4px 0 5px 0;
            overflow-x: auto;
        }
        .kk-formula-note {
            font-size: 0.78rem; color: #526784; line-height: 1.45; margin: 0;
        }

        .kk-example-box {
            background: linear-gradient(135deg, #f3f8ff 0%, #eef5ff 100%);
            border: 1px solid #c9ddf6; border-radius: 14px;
            padding: 16px 18px; margin-top: 14px;
        }
        .kk-example-hdr {
            display: flex; align-items: center; justify-content: space-between;
            gap: 10px; flex-wrap: wrap; margin-bottom: 10px;
        }
        .kk-example-title {
            font-size: 0.94rem; font-weight: 800; color: #0b2447; margin: 0;
        }
        .kk-example-scenario {
            font-size: 0.84rem; color: #1e3a5f; line-height: 1.55;
            background: #ffffff; border: 1px solid #dbe7f7;
            border-radius: 10px; padding: 10px 13px; margin-bottom: 12px;
        }
        .kk-example-steps {
            display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 10px;
        }
        .kk-ex-step {
            background: #ffffff; border: 1px solid #dbe7f7; border-radius: 11px;
            padding: 11px 13px;
        }
        .kk-ex-step-num {
            font-size: 0.72rem; font-weight: 800; color: #2563eb;
            text-transform: uppercase; letter-spacing: 0.03em; margin-bottom: 4px;
        }
        .kk-ex-step-calc {
            font-family: 'Consolas', 'Courier New', monospace;
            font-size: 0.80rem; font-weight: 700; color: #0f294d;
            margin-bottom: 4px; line-height: 1.4;
        }
        .kk-ex-step-desc {
            font-size: 0.78rem; color: #475569; line-height: 1.46; margin: 0;
        }

        /* Doğruluk Analizi Vaka Örnek Kartları */
        .kk-case-grid {
            display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px; margin-top: 10px;
        }
        .kk-case-card {
            background: #ffffff; border: 1px solid #dbe7f7; border-radius: 13px;
            padding: 14px 15px; display: flex; flex-direction: column; gap: 8px;
        }
        .kk-case-card.ok { border-top: 3.5px solid #ea580c; }
        .kk-case-card.no { border-top: 3.5px solid #16a34a; }
        .kk-case-card.wait { border-top: 3.5px solid #0284c7; }
        .kk-case-top {
            display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: wrap;
        }
        .kk-case-lbl { font-size: 0.82rem; font-weight: 800; color: #0b2447; }
        .kk-case-quote {
            background: #f8fbff; border: 1px solid #e2ecf8; border-radius: 9px;
            padding: 8px 10px; font-size: 0.78rem; color: #243b59; line-height: 1.45;
        }
        .kk-case-quote strong { color: #0f294d; display: block; font-size: 0.74rem; margin-bottom: 2px; }
        .kk-case-why {
            font-size: 0.79rem; color: #334155; line-height: 1.5; margin: 0;
        }
        .kk-case-why strong { color: #0b2447; }

        /* Rozetler */
        .kk-pill-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
        .kk-pill {
            display: inline-flex; align-items: center; gap: 6px;
            padding: 4px 11px; border-radius: 999px; font-size: 0.77rem; font-weight: 750;
        }
        .kk-pill.kritik { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }
        .kk-pill.yuksek { background: #fef3c7; color: #92400e; border: 1px solid #fde68a; }
        .kk-pill.orta { background: #e0f2fe; color: #0369a1; border: 1px solid #bae6fd; }
        .kk-pill.dusuk { background: #dcfce7; color: #166534; border: 1px solid #86efac; }
        .kk-pill.notr { background: #f1f5f9; color: #475569; border: 1px solid #cbd5e1; }

        /* Tablo Stili */
        .kk-table {
            width: 100%; max-width: 100%; box-sizing: border-box;
            border-collapse: separate; border-spacing: 0;
            border: 1px solid #dfeaf8; border-radius: 12px; overflow: hidden;
            font-size: 0.82rem; margin-top: 6px;
        }
        .kk-table th {
            background: #e8f1fd; color: #0d264a; font-weight: 750;
            padding: 8px 12px; text-align: left; border-bottom: 1px solid #d4e3f6;
        }
        .kk-table td {
            background: #ffffff; color: #243b59; padding: 8px 12px;
            border-bottom: 1px solid #edf2f9; line-height: 1.45; overflow-wrap: anywhere;
        }
        .kk-table tr:last-child td { border-bottom: none; }
        .kk-wt-neg { font-weight: 800; color: #dc2626; white-space: nowrap; }
        .kk-wt-pos { font-weight: 800; color: #16a34a; white-space: nowrap; }
        .kk-wt-blue { font-weight: 800; color: #1d4ed8; white-space: nowrap; }

        /* SSS Bölüm Başlığı & Expander */
        .kk-faq-title {
            font-size: 1.06rem; font-weight: 800; color: #0b2447;
            margin: 18px 0 10px 2px; display: flex; align-items: center; gap: 8px;
        }
        [data-testid="stAppViewContainer"]:has(.kk-page-root) [data-testid="stExpander"] {
            background: #ffffff !important; border: 1px solid #dbe7f7 !important;
            border-radius: 14px !important; box-shadow: 0 4px 14px rgba(15, 52, 108, 0.04) !important;
            margin-bottom: 10px !important;
        }
        [data-testid="stAppViewContainer"]:has(.kk-page-root) [data-testid="stExpander"] summary {
            color: #0b2447 !important; font-weight: 700 !important; font-size: 0.91rem !important;
        }

        @media (max-width: 1050px) {
            .kk-step-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
            .kk-card-grid, .kk-card-grid-3, .kk-nlp-split, .kk-example-steps, .kk-case-grid { grid-template-columns: 1fr; }
        }
        @media (max-width: 640px) {
            .kk-step-grid { grid-template-columns: 1fr; }
        }
    </style>""", unsafe_allow_html=True)

    # Üst Sayfa Başlığı
    st.markdown(
        '<div class="kk-page-root kk-page-header">'
        '<div class="kk-header-badge">'
        '<svg width="27" height="27" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/>'
        '<path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>'
        '<line x1="9" y1="7" x2="16" y2="7"/><line x1="9" y1="11" x2="16" y2="11"/>'
        '</svg></div>'
        '<div><h1 class="kk-header-title">Kullanım Kılavuzu</h1>'
        '<p class="kk-header-sub">Kalite360 sayfalarının nasıl kullanıldığını ve sistemdeki puanlama, eşleşme, sınıflandırma ve doğrulama kurallarını sade bir dille öğrenin</p></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    tab_start, tab_pages, tab_algo, tab_roles, tab_about = st.tabs([
        ":material/rocket_launch: Hızlı Başlangıç",
        ":material/menu_book: Sayfa Rehberleri",
        ":material/psychology: Sistem Nasıl Hesaplar?",
        ":material/verified_user: Roller & Sık Sorulanlar",
        ":material/groups: Biz Kimiz?",
    ])

    # İkonlar
    ic_dash = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="17" height="17" rx="3"/><path d="M8 16v-4"/><path d="M12 16V9"/><path d="M16 16v-6"/></svg>'
    ic_list = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17.5" rx="2.5"/><path d="m8.5 10.5 1.4 1.4 2.6-2.6"/><path d="M14.5 10.5h2"/><path d="m8.5 15.2 1.4 1.4 2.6-2.6"/><path d="M14.5 15.2h2"/></svg>'
    ic_detail = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/></svg>'
    ic_upload = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>'
    ic_cog = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.08a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.08a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>'
    ic_ai = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 15h3M1 9h3M1 15h3"/></svg>'
    ic_shield = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.5 19.5 5.8v5.6c0 5-3.4 8.8-7.5 10.6-4.1-1.8-7.5-5.6-7.5-10.6V5.8L12 2.5Z"/><path d="m8.8 12 2.2 2.2 4.4-4.4"/></svg>'
    ic_layers = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 12 12 17 22 12"/><polyline points="2 17 12 22 22 17"/></svg>'
    ic_match = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5" fill="currentColor"/><path d="M12 3v3M21 12h-3M12 12l6-6"/></svg>'

    # =========================================================================
    # SEKME 1: HIZLI BAŞLANGIÇ
    # =========================================================================
    with tab_start:
        st.markdown(
            '<div class="kk-hero">'
            '<div class="kk-hero-title">Kalite360’a Hoş Geldiniz</div>'
            '<p class="kk-hero-text">Kalite360; tıbbi cihaz üreticileri için farklı kanallardan gelen şikâyetleri tek bir arayüzde toplayan, inceleme, kategorilendirme ve analiz süreçlerini otomatikleştirerek kalite mühendisliği faaliyetlerini tek merkezden yönetmenizi sağlayan platformdur.</p>'
            '</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            '<div class="kk-step-grid">'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">1</div>'
            '<div class="kk-step-t">Kayıt Ekleyin</div>'
            '<p class="kk-step-d"><b>Veri Aktarımı</b> sayfasından el ile form doldurarak, metin yapıştırarak, Excel yükleyerek, e-postadan çekerek veya FDA güncellemesiyle kayıt ekleyin.</p>'
            '</div>'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">2</div>'
            '<div class="kk-step-t">Dashboard’dan İzleyin</div>'
            '<p class="kk-step-d"><b>Müşteri Şikâyetleri</b> ve <b>Teknik Arıza Analizi</b> sekmelerinde aylık gidişatı, en sık arızaları, kelime bulutunu ve %80 Pareto grafiğini görün.</p>'
            '</div>'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">3</div>'
            '<div class="kk-step-t">Detay &amp; Takip Yapın</div>'
            '<p class="kk-step-d"><b>Şikâyet Listesi</b>’nde bir satıra tıklayıp detaya girin; doğruluk analizi yapın, <b>İş Akışı</b> başlatın, geçmişteki benzer vakalarla yan yana karşılaştırın.</p>'
            '</div>'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">4</div>'
            '<div class="kk-step-t">Rapor Alın &amp; AI Kullanın</div>'
            '<p class="kk-step-d"><b>Raporlama</b> sekmesinden tek tıkla <b>PDF raporu</b> indirin; sağ alttaki <b>AI Asistanı</b> ile 6M analizi, DÖF taslağı ve müşteriye dönüş metni hazırlayın.</p>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            '<div class="kk-card-full">'
            '<div class="kk-card-hdr">'
            f'<span class="kk-card-ic">{ic_shield}</span>'
            '<div><div class="kk-card-title">Bilinmesi Gereken 4 Temel Kavram</div>'
            '<div class="kk-card-sub">Ekranlardaki sayı ve etiketleri doğru okumak için kısa özet</div></div>'
            '</div>'
            '<ul class="kk-list">'
            '<li><strong>Müşteri Şikâyeti:</strong> Hastane, klinik veya müşteriden gelen her türlü bildirimdir. Her şikâyet cihazın kesin arızalı olduğu anlamına gelmez.</li>'
            '<li><strong>Şikâyet Doğru (Doğrulanan Arıza):</strong> Üretici veya teknik servis cihazı test ettiğinde gerçekten bir kırık, aşınma veya arıza bulduysa bu kayıt "Şikâyet Doğru" sayılır.</li>'
            '<li><strong>Şikâyet Yanlış (Yanlış Bildirim / Hata Yok):</strong> Cihaz test edildiğinde hiçbir kusur bulunmadıysa ve her şey normal çalıştıysa kayıt "Şikâyet Yanlış" olarak işaretlenir.</li>'
            '<li><strong>Arıza Türü ile Kök Neden Farkı:</strong> Sistemin yazdığı alt arıza türü (ör. <i>Rulman yerinden ayrılması</i>) raporda <b>ne olduğunu</b> gösterir; bunun <b>neden olduğunu</b> (kesin kök nedeni) ise teknik inceleme ve DÖF süreci belirler.</li>'
            '</ul>'
            '</div>',
            unsafe_allow_html=True,
        )

    # =========================================================================
    # SEKME 2: SAYFA REHBERLERİ (HER SAYFA İÇİN AYRI ALT PENCERE)
    # =========================================================================
    with tab_pages:
        with st.container(key="kk_sub_pages"):
            pg_dash, pg_list, pg_detail, pg_import, pg_admin, pg_ai = st.tabs([
                ":material/dashboard: Dashboard",
                ":material/list_alt: Şikâyet Listesi",
                ":material/article: Şikâyet Detayı",
                ":material/cloud_upload: Veri Aktarımı",
                ":material/settings: Yönetim",
                ":material/smart_toy: AI Asistanı",
            ])

            # --- 2.1 DASHBOARD ---
            with pg_dash:
                st.markdown(
                    '<div class="kk-card-full">'
                    f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_dash}</span>'
                    '<div><div class="kk-card-title">Dashboard — Müşteri Şikâyetleri ve Teknik Arıza Analizi</div>'
                    '<div class="kk-card-sub">Genel özet kartları, aylık grafikler ve en sık tekrarlanan arızalar</div></div></div>'
                    '<div class="kk-card-grid" style="margin-bottom:0;">'
                    '<div>'
                    '<div class="kk-sub-title">1. Müşteri Şikâyetleri Sekmesi</div>'
                    '<ul class="kk-list">'
                    '<li><strong>Üst Filtreler:</strong> Ürün modeli, tarih aralığı, öncelik sınıfı ve doğrulama durumuna göre sayfadaki tüm kart ve grafikleri anında daraltabilirsiniz.</li>'
                    '<li><strong>Akıllı Özet Kartları:</strong> Toplam şikâyet, kritik/yüksek öncelik sayısı, doğrulanan arıza ve yanlış/bekleyen sayıları görünür. Öncelik filtresinde <b>Orta</b> veya <b>Düşük</b> seçtiğinizde <i>Kritik &amp; Yüksek Öncelik</i> kartı sıfır göstermemesi için otomatik gizlenir.</li>'
                    '<li><strong>Şikâyet Trendi &amp; Doğrulama Grafiği:</strong> Aylık şikâyet sayılarının gidişatını ortalama çizgisiyle birlikte; doğrulama durumlarını ise yan tarafta yatay çubuklarla görürsünüz.</li>'
                    '<li><strong>Kategori Kutuları &amp; Öncelik Pastası:</strong> Müşterilerin en çok hangi konudan şikâyet ettiğini büyükten küçüğe renkli kutularla ve öncelik dağılımını halka grafikle gösterir.</li>'
                    '<li><strong>Ürün Bazlı Ortalama Öncelik Skoru:</strong> En çok şikâyet alan ürünleri 0–100 puan üzerinden kıyaslar. Çubukların üzerine fareyle geldiğinizde o ürünün ortalama öncelik puanı, ortalama NLP skoru ve şikâyet adedi açılır.</li>'
                    '<li><strong>Şikâyet – Arıza Dönüşüm Tablosu:</strong> Hangi şikâyet konusunda kaç başvuru geldiğini ve bunların yüzde kaçının gerçekten arıza çıktığını gösterir. Başlık veya sayıların üzerine gelerek hesaplama formülünü görebilirsiniz.</li>'
                    '</ul>'
                    '</div>'
                    '<div>'
                    '<div class="kk-sub-title">2. Teknik Arıza Analizi Sekmesi</div>'
                    '<ul class="kk-list">'
                    '<li><strong>Teknik Filtreler:</strong> Model ve tarihe ek olarak <b>Ana Arıza Grubu</b> (9 grup), <b>Dağılım Düzeyi</b> (<i>Alt arıza türü / Ana arıza grubu</i>) ve <b>Sayım Kapsamı</b> (<i>Birincil arıza / Tüm bulgular</i>) seçebilirsiniz.</li>'
                    '<li><strong>Birincil Arıza vs. Tüm Bulgular:</strong> <i>Birincil arıza</i> her kaydı tek bir ana arıza türünde sayar. <i>Tüm bulgular</i> ise aynı cihazda çıkan 2. veya 3. arızaları da sayımlara ekler.</li>'
                    '<li><strong>Grafiğe Tıklayarak Filtreleme:</strong> Arıza Dağılımı grafiğinde herhangi bir çubuğa tıkladığınızda sayfadaki diğer tüm grafikler sadece o arızaya odaklanır. Normale dönmek için grafikte boş bir yere tıklayın.</li>'
                    '<li><strong>Üretici Raporu Kelime Bulutu:</strong> Teknik servis raporlarında en sık geçen parça ve hasar kelimelerini (ör. rulman, aşınma, korozyon) vaka sayılarıyla birlikte gösterir.</li>'
                    '<li><strong>Arıza Pareto Grafiği (80/20):</strong> Tüm arızaların %80’ini oluşturan en önemli ilk arıza türlerini turuncu çubuklarla öne çıkarır.</li>'
                    '<li><strong>Kanıt Kaynağı &amp; Kök Neden Durumu:</strong> Arıza etiketinin hangi metinden çıkarıldığını ve üreticinin nedeni bulup bulamadığını özetler.</li>'
                    '</ul>'
                    '</div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            # --- 2.2 ŞİKÂYET LİSTESİ ---
            with pg_list:
                st.markdown(
                    '<div class="kk-card-full">'
                    f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_list}</span>'
                    '<div><div class="kk-card-title">Şikâyet Listesi — Arama, Filtreleme, Excel ve Silme</div>'
                    '<div class="kk-card-sub">Tüm kayıtları tek tabloda arayın, indirin veya toplu silin</div></div></div>'
                    '<div class="kk-card-grid" style="margin-bottom:0;">'
                    '<div>'
                    '<div class="kk-sub-title">Arama, Filtreleme ve Detaya Geçiş</div>'
                    '<ul class="kk-list">'
                    '<li><strong>5’li Filtre Çubuğu:</strong> Arama kutusuna şikâyet numarası, ürün adı veya metinden bir kelime yazabilirsiniz. Yanındaki kutulardan ürün modeli, doğruluk durumu, ana arıza grubu ve alt arıza türünü seçebilirsiniz.</li>'
                    '<li><strong>Satıra Tıklayıp Detay Açma:</strong> Normal görünümde tablodaki herhangi bir satıra tek tıkladığınızda doğrudan o kaydın <b>Şikâyet Detayı</b> sayfası açılır.</li>'
                    '<li><strong>Kesintisiz Kaydırma:</strong> Sayfa sayfa gezmek zorunda kalmadan, filtrelenen tüm kayıtları tablo içinde aşağı kaydırarak inceleyebilirsiniz.</li>'
                    '</ul>'
                    '</div>'
                    '<div>'
                    '<div class="kk-sub-title">Excel İndirme ve Kayıt Silme</div>'
                    '<ul class="kk-list">'
                    '<li><strong>Excel Olarak İndir:</strong> Ekranda o an listelenen kayıtları tüm arıza ve açıklama sütunlarıyla birlikte <code>Kalite360_Sikayet_Listesi.xlsx</code> dosyası olarak indirir.</li>'
                    '<li><strong>Kayıt Silme Modu (Kalite &amp; Yönetici):</strong> Araç çubuğundaki <b>Kayıt Silme Modu</b> anahtarını açtığınızda satırların solunda seçim kutucukları çıkar; tek tek veya toplu silme yapabilirsiniz.</li>'
                    '<li><strong>Alt Kısımdan Hızlı Silme:</strong> Sayfanın altındaki <b>Şikâyet Kaydı Silme</b> alanından şikâyet numarasını aratıp doğrudan seçerek silebilirsiniz. Silme işlemleri kayıt altına alınır.</li>'
                    '</ul>'
                    '</div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            # --- 2.3 ŞİKÂYET DETAYI ---
            with pg_detail:
                st.markdown(
                    '<div class="kk-card-full">'
                    f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_detail}</span>'
                    '<div><div class="kk-card-title">Şikâyet Detayı — 7 Sekme ile Tek Kayıt Yönetimi</div>'
                    '<div class="kk-card-sub">Bir şikâyetin tüm bilgileri, inceleme adımları, benzerleri ve PDF raporu</div></div></div>'
                    '<div class="kk-callout" style="margin-top:0;margin-bottom:14px;">'
                    '<strong>Üst Çubuk:</strong> Soldan <b>Şikâyet Listesine Dön</b> butonuna basabilir, bir benzer kayda geçiş yaptıysanız <b>Önceki Kayda Dön</b> ile geri dönebilir, sağda kaydın <b>Durum</b> ve <b>Sorumlu</b> bilgisini görüp yetkiniz varsa <b>Bu Kaydı Sil</b> ile silebilirsiniz.'
                    '</div>'
                    '<div class="kk-card-grid" style="margin-bottom:0;">'
                    '<div>'
                    '<ul class="kk-list">'
                    '<li><strong>1. Genel Bilgiler:</strong> Ürün bilgileri, 0–100 öncelik puanı, arıza sınıflandırması ve -1/+1 NLP göstergesi yer alır. Alt kısımda İngilizce metinleri tek tıkla <b>Türkçeye Çevir</b>, <b>Üretici Raporu Ekle / Güncelle</b> ve <b>Durum / Kök Neden / DÖF Yönetimi</b> bulunur.</li>'
                    '<li><strong>2. Doğruluk Analizi:</strong> Müşterinin söylediği ile üretici raporunu yan yana koyar. <b>Doğruluk Analizini Başlat</b> butonuna bastığınızda şikâyetin haklı mı, yersiz mi yoksa sonuçsuz mu olduğunu gerekçesiyle açıklar.</li>'
                    '<li><strong>3. İletişim Takibi:</strong> Acil dönüş gerekiyorsa üstte kırmızı uyarı verir. Telefon, e-posta veya SMS görüşmelerinizi notlarıyla birlikte kaydedebilirsiniz.</li>'
                    '<li><strong>4. İş Akışı ve Takip:</strong> Kayıt için iş akışı açıp sorumlu departman, atanan kişi, durum, öncelik ve hedef tarih belirleyebilirsiniz. Yapılan her güncelleme otomatik olarak <b>İşlem Geçmişi</b>’ne yazılır.</li>'
                    '</ul>'
                    '</div>'
                    '<div>'
                    '<ul class="kk-list">'
                    '<li><strong>5. İşlem Geçmişi:</strong> Bu kayıt üzerinde kim, ne zaman, ne işlem yaptıysa (oluşturma, rapor ekleme, iş akışı, iletişim, DÖF) hepsini tarih sırasıyla gösterir.</li>'
                    '<li><strong>6. Tarihçe ve Benzerlik:</strong> Bu kayda en çok benzeyen geçmiş vakaları eşleşme yüzdesiyle listeler. Herhangi bir satıra tıkladığınızda yan tarafta <b>Karşılaştırma Paneli</b> açılır; ortak kelimeler mavi, farklı kelimeler krem renkle gösterilir.</li>'
                    '<li><strong>7. Raporlama:</strong> Müşteri, ürün, inceleme, DÖF ve kapatma alanları hazır doldurulmuş formu isteğinize göre düzenleyip tek tıkla <b>PDF Raporu</b> olarak indirebilirsiniz.</li>'
                    '</ul>'
                    '</div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            # --- 2.4 VERİ AKTARIMI ---
            with pg_import:
                st.markdown(
                    '<div class="kk-card-full">'
                    f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_upload}</span>'
                    '<div><div class="kk-card-title">Veri Aktarımı — 4 Farklı Yoldan Kayıt Ekleme</div>'
                    '<div class="kk-card-sub">Elle giriş, Excel yükleme, e-posta bağlantısı ve FDA MAUDE güncellemesi</div></div></div>'
                    '<div class="kk-card-grid" style="margin-bottom:0;">'
                    '<div>'
                    '<div class="kk-sub-title">1. Manuel Şikâyet Kaydı</div>'
                    '<ul class="kk-list">'
                    '<li><strong>Form Doldurma:</strong> Müşteri, Ürün ve Açıklama (*) alanlarını doldurup kaydedin; kayıt açılır açılmaz detay ekranına geçer.</li>'
                    '<li><strong>Metin Yapıştırma:</strong> Müşteriden gelen maili veya notu yapıştırıp <b>Metni Analiz Et</b> dediğinizde form alanları otomatik doldurulur; kontrol edip kaydedersiniz.</li>'
                    '</ul>'
                    '<div class="kk-sub-title" style="margin-top:12px;">2. Excel / CSV Yükleme</div>'
                    '<ul class="kk-list">'
                    '<li><strong>Örnek Şablon:</strong> Örnek Excel dosyasını indirip doldurun. Dosyada en az <b>Müşteri/Firma</b> ve <b>Açıklama</b> sütunlarının olması yeterlidir.</li>'
                    '<li><strong>Aynı Kaydı Tekrar Eklemez:</strong> Sistemde aynı Sipariş/MDR numarası varsa otomatik atlanır, eski kayıtlarınız silinmez.</li>'
                    '</ul>'
                    '</div>'
                    '<div>'
                    '<div class="kk-sub-title">3. E-posta Senkronizasyonu</div>'
                    '<ul class="kk-list">'
                    '<li><strong>Kolay Kurulum:</strong> E-posta adresinizi ve 16 haneli uygulama parolanızı girmeniz yeterlidir; sunucu ayarları adresinizden otomatik bulunur.</li>'
                    '<li><strong>Kişisel Mailler Güvende:</strong> Sadece konusunda belirlediğiniz etiket (varsayılan: <code>[SIKAYET]</code>) yazan mailler içeri alınır; diğer maillere dokunulmaz.</li>'
                    '</ul>'
                    '<div class="kk-sub-title" style="margin-top:12px;">4. FDA MAUDE Veritabanı</div>'
                    '<ul class="kk-list">'
                    '<li><strong>Tek Tıkla Güncelleme:</strong> Takip listesindeki tüm modellerin yeni FDA kayıtlarını indirir, zaten mevcut olanları atlar.</li>'
                    '<li><strong>Model Listesi &amp; Özel Arama:</strong> Takip edilen modelleri düzenleyebilir veya marka, ürün kodu, üretici ve tarih seçerek özel arama yapabilirsiniz.</li>'
                    '</ul>'
                    '</div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            # --- 2.5 YÖNETİM ---
            with pg_admin:
                st.markdown(
                    '<div class="kk-card-full">'
                    f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_cog}</span>'
                    '<div><div class="kk-card-title">Yönetim — Sistem Durumu, Bakım ve Kullanıcı Ayarları</div>'
                    '<div class="kk-card-sub">Kalite ve Yönetici hesapları için bakım ve yetki ayarları</div></div></div>'
                    '<div class="kk-card-grid" style="margin-bottom:0;">'
                    '<div>'
                    '<ul class="kk-list">'
                    '<li><strong>Servis Durum Kartları:</strong> Yerel yapay zekâ, giden bildirim e-postası ve Türkçe çeviri servisinin çalışıp çalışmadığını en üstte gösterir.</li>'
                    '<li><strong>Çeviri Hafızası:</strong> Kaç kaydın Türkçeye çevrilip kaydedildiğini gösterir; Yönetici isterse kayıtlı çevirileri sıfırlayabilir.</li>'
                    '<li><strong>Boş Kayıt Temizliği:</strong> Dolu kayıtlarınıza dokunmadan sadece hem açıklaması hem üretici raporu tamamen boş olan kayıtları temizler.</li>'
                    '</ul>'
                    '</div>'
                    '<div>'
                    '<ul class="kk-list">'
                    '<li><strong>Şirket Bildirim E-postası:</strong> Yeni şikâyet girildiğinde kalite ekibine ve müşteriye otomatik bilgi maili gitmesini sağlar.</li>'
                    '<li><strong>Kullanıcı ve Rol Yönetimi (Yönetici):</strong> Yeni personel hesabı açabilir, mevcut kullanıcıların rolünü, şifresini veya aktiflik durumunu güncelleyebilirsiniz.</li>'
                    '</ul>'
                    '</div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            # --- 2.6 AI ASİSTANI ---
            with pg_ai:
                st.markdown(
                    '<div class="kk-card-full">'
                    f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_ai}</span>'
                    '<div><div class="kk-card-title">Kalite360 AI Asistanı — Sağ Alt Sohbet Penceresi</div>'
                    '<div class="kk-card-sub">Hangi sayfada olursanız olun sağ alttaki mavi butondan açabileceğiniz 3 sekmeli yardımcı</div></div></div>'
                    '<div class="kk-card-grid-3" style="margin-bottom:0;">'
                    '<div class="kk-inner-box">'
                    '<div class="kk-sub-title">1. Sohbet &amp; Analiz</div>'
                    '<ul class="kk-list">'
                    '<li>Veritabanındaki canlı şikâyetler, ürünler, müşteriler ve DÖF kayıtları hakkında günlük dille soru sorabilirsiniz.</li>'
                    '<li>Sol alttaki <b>+</b> butonuna basarak 8 hazır soruyu tek tıkla gönderebilirsiniz.</li>'
                    '<li>Sağ üstten <b>Tam Ekran / Küçült</b> yapabilir, ayarlardan Gemini, Groq veya yerel Ollama modelini seçebilirsiniz.</li>'
                    '</ul>'
                    '</div>'
                    '<div class="kk-inner-box">'
                    '<div class="kk-sub-title">2. Müşteri Geri Dönüşü Oluştur</div>'
                    '<ul class="kk-list">'
                    '<li>Açık olan şikâyeti otomatik seçer; E-posta veya SMS için <i>Kurumsal, Empatik, Teknik, Kısa</i> tonlarda mesaj taslağı yazar.</li>'
                    '<li><b>Uydurma Bilgi Engeli:</b> Kayıtta seri no, kök neden veya çözüm yoksa bunları kesinlikle uydurmaz, eksik olduğunu size bildirir.</li>'
                    '<li>Metni düzenleyip tek tıkla kopyalayabilir veya kayda taslak olarak ekleyebilirsiniz.</li>'
                    '</ul>'
                    '</div>'
                    '<div class="kk-inner-box">'
                    '<div class="kk-sub-title">3. 6M &amp; DÖF / 8D</div>'
                    '<ul class="kk-list">'
                    '<li><b>6M Analizi:</b> Benzer kayıtları tarayarak doğrulanmış bulguları ve araştırılması gereken 6M ihtimallerini çıkarır, <b>HTML</b> raporu indirmenizi sağlar.</li>'
                    '<li><b>DÖF / 8D Taslağı:</b> Taslak hazırlar; siz onay kutusunu işaretlemeden veritabanında gerçek DÖF açmaz.</li>'
                    '<li>Hazırlanan DÖF/8D planını <b>PDF</b> veya <b>Excel</b> olarak indirebilirsiniz.</li>'
                    '</ul>'
                    '</div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

    # =========================================================================
    # SEKME 3: SİSTEM NASIL HESAPLAR? (4 AYRINTILI ALT PENCERE - SADE DİL)
    # =========================================================================
    with tab_algo:
        with st.container(key="kk_sub_algo"):
            alg_nlp, alg_sim, alg_cls, alg_val = st.tabs([
                ":material/speed: NLP & Öncelik Skoru",
                ":material/hub: Eşleşme Sistemi (%)",
                ":material/category: Arıza Sınıflandırması",
                ":material/fact_check: Doğruluk Analizi",
            ])

            # --- 3.1 NLP & ÖNCELİK SKORU ---
            with alg_nlp:
                st.markdown(
                    '<div class="kk-card-full">'
                    f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_shield}</span>'
                    '<div><div class="kk-card-title">NLP ve Öncelik Skoru Nasıl Hesaplanır? (ISO 14971)</div>'
                    '<div class="kk-card-sub">Müşteri şikâyeti ve üretici raporunu birlikte okuyarak 0–100 arası aciliyet puanı çıkaran sistem</div></div></div>'
                    '<ul class="kk-list">'
                    '<li><strong>Olumsuz Cümle Kontrolü:</strong> Önce FDA raporlarının sonundaki standart yasal yazılar temizlenir. Ardından yakalanan her risk kelimesinin önündeki ve arkasındaki sözcüklere bakılır. <i>"Hasta zararı yok"</i>, <i>"no patient injury"</i>, <i>"doğrulanmadı"</i> veya <i>"olası / eğer"</i> gibi ifadeler varsa bu kelime <b>risk sayılmaz</b>.</li>'
                    '<li><strong>İki Metne Birden Bakılır:</strong> Hem müşteri şikâyeti hem üretici inceleme raporu taranır. Üretici raporunda da doğrulanan teknik arızaların puanı <b>%15 artırılır (× 1,15)</b>. Raporda 3 veya daha fazla ayrı teknik arıza doğrulanırsa ek <b>-0.07</b> risk puanı eklenir.</li>'
                    '<li><strong>Puan Şişmesini Önleyen Kural:</strong> Aynı kayıtta birden çok arıza varsa hepsi tam puanla toplanmaz. En ağır bulgu tam (<b>%100</b>), diğer yan bulgular ise <b>%62</b> oranında eklenir. Böylece birkaç küçük arıza birleşip ölüm/yaralanma kadar yüksek puana çıkmaz.</li>'
                    '<li><strong>Riski Düşüren (Koruyucu) Durumlar:</strong> Olayda gerçek bir hasta zararı yoksa; testlerde kusur çıkmaması, sorunun ameliyat öncesi bakımda fark edilmesi veya hasta zararı olmaması puanı aşağı çeker.</li>'
                    '</ul>'
                    '<div class="kk-nlp-split">'
                    '<div>'
                    '<div class="kk-sub-title">Risk Puanları ve Koruyucu Puanlar Tablosu</div>'
                    '<table class="kk-table">'
                    '<thead><tr><th>Grup</th><th>Metinde Yakalanan Durum</th><th>Puan</th></tr></thead>'
                    '<tbody>'
                    '<tr><td><b>Klinik Risk</b></td><td>Ölüm / hayati tehlike (<i>Death</i>)</td><td class="kk-wt-neg">-0.66</td></tr>'
                    '<tr><td><b>Klinik Risk</b></td><td>Dural yırtık / sinir hasarı / beyin zarı</td><td class="kk-wt-neg">-0.52</td></tr>'
                    '<tr><td><b>Klinik Risk</b></td><td>Ciddi yaralanma, yanık, kanama, müdahale</td><td class="kk-wt-neg">-0.42</td></tr>'
                    '<tr><td><b>Klinik Risk</b></td><td>Ameliyat esnasında gerçekleşen olay</td><td class="kk-wt-neg">-0.16</td></tr>'
                    '<tr><td><b>Teknik Arıza</b></td><td>Elektrik kaçağı / kısa devre / duman / kıvılcım</td><td class="kk-wt-neg">-0.30</td></tr>'
                    '<tr><td><b>Teknik Arıza</b></td><td>Aşırı ısınma / yanma / erime</td><td class="kk-wt-neg">-0.25</td></tr>'
                    '<tr><td><b>Teknik Arıza</b></td><td>Kesici uç veya parça kırılması / kontrol kaybı</td><td class="kk-wt-neg">-0.24</td></tr>'
                    '<tr><td><b>Teknik Arıza</b></td><td>Rulman dağılması / yerinden çıkması</td><td class="kk-wt-neg">-0.15</td></tr>'
                    '<tr><td><b>Teknik Arıza</b></td><td>Mekanik sıkışma / pens kilidi / tüp eğilmesi</td><td class="kk-wt-neg">-0.12</td></tr>'
                    '<tr><td><b>Teknik Arıza</b></td><td>Aşınma, paslanma, titreşim, ses, güç kaybı</td><td class="kk-wt-neg">-0.08</td></tr>'
                    '<tr><td><b>Operasyonel</b></td><td>Vaka iptali veya 30+ dakika gecikme</td><td class="kk-wt-neg">-0.22</td></tr>'
                    '<tr><td><b>Operasyonel</b></td><td>Acil ton / acil dönüş / gecikme / tekrar</td><td class="kk-wt-neg">-0.06 .. -0.18</td></tr>'
                    '<tr><td><b>Koruyucu (+)</b></td><td>Testlerde kusur bulunmadı (cihaz normal çalıştı)</td><td class="kk-wt-pos">+0.26</td></tr>'
                    '<tr><td><b>Koruyucu (+)</b></td><td>Bakım, sterilizasyon veya kullanım öncesi fark edildi</td><td class="kk-wt-pos">+0.15</td></tr>'
                    '<tr><td><b>Koruyucu (+)</b></td><td>Metinde açıkça "hasta zararı yok" yazıyor</td><td class="kk-wt-pos">+0.13</td></tr>'
                    '<tr><td><b>Koruyucu (+)</b></td><td>Cihaz iade edilmedi (ek ağır bulgu yoksa)</td><td class="kk-wt-pos">+0.08</td></tr>'
                    '</tbody></table>'
                    '</div>'
                    '<div>'
                    '<div class="kk-sub-title">Hesaplama Formülleri</div>'
                    '<div class="kk-formula-box">'
                    '<div class="kk-formula-lbl">1. Ham Risk Puanı</div>'
                    '<div class="kk-formula-eq">Ham_Risk = En_Ağır_Bulgu + 0.62 × (Diğer_Bulgular_Toplamı)</div>'
                    '<p class="kk-formula-note">Üretici raporunda doğrulanan teknik bulgular bu adımdan önce <b>× 1.15</b> ile çarpılır.</p>'
                    '</div>'
                    '<div class="kk-formula-box">'
                    '<div class="kk-formula-lbl">2. NLP Skoru (-1 ile +1 Arası)</div>'
                    '<div class="kk-formula-eq">NLP_Skoru = sınırla(Ham_Risk + Koruyucu_Puanlar, -0.98, +0.75)</div>'
                    '<p class="kk-formula-note"><b>-1’e yaklaştıkça</b> riskli/negatif (kırmızı), <b>0.00</b> nötr (gri), <b>+1’e yaklaştıkça</b> koruyucu/pozitif (yeşil) anlam taşır.</p>'
                    '</div>'
                    '<div class="kk-formula-box">'
                    '<div class="kk-formula-lbl">3. 0–100 Öncelik Puanına Çevirme</div>'
                    '<div class="kk-formula-eq">Öncelik_Puanı = sınırla(50 − (NLP_Skoru × 64), 8.0, 99.0)</div>'
                    '<p class="kk-formula-note">Nötr bir kayıt (0.00) tam <b>50 puan</b> alır. NLP skoru eksildikçe öncelik puanı 50’nin üstüne çıkar, artınca altına iner.</p>'
                    '</div>'
                    '<div class="kk-sub-title" style="margin-top:12px;">Öncelik Sınıfı Sınırları</div>'
                    '<div class="kk-pill-row" style="margin-top:6px;">'
                    '<span class="kk-pill kritik">Kritik: 78 – 99 (Hasta zararı varsa ≥ 72)</span>'
                    '<span class="kk-pill yuksek">Yüksek: 62 – 77.9</span>'
                    '<span class="kk-pill orta">Orta: 46 – 61.9</span>'
                    '<span class="kk-pill dusuk">Düşük: 8 – 45.9</span>'
                    '</div>'
                    '</div>'
                    '</div>'
                    '<div class="kk-example-box">'
                    '<div class="kk-example-hdr">'
                    '<div class="kk-example-title">Adım Adım Örnek Hesaplama</div>'
                    '<span class="kk-pill orta">Sonuç: 56.4 / 100 · Orta Öncelik</span>'
                    '</div>'
                    '<div class="kk-example-scenario">'
                    '<strong>Örnek Vaka:</strong> Üretici teknik servis raporunda <b>rulman dağılması</b> (-0.15) ve yanında <b>mekanik aşınma</b> (-0.08) doğrulanmış; '
                    'ancak kayıtta açıkça <b>"hasta zararı yok"</b> (+0.13) yazıyor.'
                    '</div>'
                    '<div class="kk-example-steps">'
                    '<div class="kk-ex-step">'
                    '<div class="kk-ex-step-num">Adım 1 · Üretici Çarpanı &amp; Ham Risk</div>'
                    '<div class="kk-ex-step-calc">1. Bulgu = -0.15 × 1.15 = -0.1725<br>2. Bulgu = -0.08 × 1.15 = -0.0920<br>Ham = -0.1725 + (0.62 × -0.0920) = -0.2295</div>'
                    '<p class="kk-ex-step-desc">İki bulgu da üretici raporunda doğrulandığı için ×1.15 alır; ikinci bulgu puanı şişirmemek için %62 oranıyla eklenir.</p>'
                    '</div>'
                    '<div class="kk-ex-step">'
                    '<div class="kk-ex-step-num">Adım 2 · Koruyucu Puan &amp; NLP Skoru</div>'
                    '<div class="kk-ex-step-calc">NLP = -0.2295 + 0.13 = -0.0995<br>Yuvarlanmış NLP Skoru = -0.10</div>'
                    '<p class="kk-ex-step-desc">Hasta zararı olmadığı için +0.13 koruyucu puan eklenir ve NLP skoru -0.10’a düşer.</p>'
                    '</div>'
                    '<div class="kk-ex-step">'
                    '<div class="kk-ex-step-num">Adım 3 · 0–100 Puan &amp; Etiket</div>'
                    '<div class="kk-ex-step-calc">Puan = 50 − (-0.10 × 64)<br>Puan = 50 + 6.4 = 56.4 / 100</div>'
                    '<p class="kk-ex-step-desc">56.4 puanı <b>46 – 61.9</b> aralığında olduğu için kayıt <b>Orta Öncelik</b> etiketi alır.</p>'
                    '</div>'
                    '</div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            # --- 3.2 EŞLEŞME SİSTEMİ (%) ---
            with alg_sim:
                st.markdown(
                    '<div class="kk-card-full">'
                    f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_match}</span>'
                    '<div><div class="kk-card-title">Benzerlik ve Eşleşme Yüzdesi (%) Nasıl Hesaplanır?</div>'
                    '<div class="kk-card-sub">Şikâyet Detayı → Tarihçe ve Benzerlik ekranındaki 100 puanlık karşılaştırma sistemi</div></div></div>'
                    '<ul class="kk-list">'
                    '<li><strong>5 Başlıkta 100 Üzerinden Puanlama:</strong> İncelediğiniz şikâyet, veritabanındaki diğer her kayıtla 5 başlıkta (<i>Ürün Modeli, Arıza Türü, Ek Bulgu ve Parça, Yazı Benzerliği, Öncelik ve Doğruluk</i>) karşılaştırılır. Puanlar toplanarak <b>%5 ile %100</b> arasında bir eşleşme yüzdesi çıkar.</li>'
                    '<li><strong>Türkçe ve İngilizce Arasında da Eşleşir:</strong> Kayıtlardan biri İngilizce, diğeri Türkçe olsa bile sistem 14 ortak teknik kavramı (<i>rulman çıkması, aşırı ısınma, pens sıkışması, tüp eğilmesi, kablo hasarı vb.</i>) tanıdığı için benzerliği yine yakalar.</li>'
                    '<li><strong>3 Farklı Liste Seçeneği:</strong> Üstteki kutulardan <i>Tam Eşleşme</i> (aynı model + aynı arıza), <i>Model Havuzu</i> (aynı modelin tüm şikâyetleri) veya <i>Arıza Havuzu</i> (tüm modellerde aynı arıza) arasında tek tıkla geçiş yapabilirsiniz.</li>'
                    '<li><strong>Otomatik DÖF Uyarısı:</strong> Aynı modelde ve aynı alt arızada <b>10 veya daha fazla</b> benzer kayıt varsa ve bunların <b>en az yarısı (%50)</b> doğrulandıysa sistem otomatik olarak <b>DÖF Önerilir</b> uyarısı çıkarır.</li>'
                    '</ul>'
                    '<div class="kk-nlp-split">'
                    '<div>'
                    '<div class="kk-sub-title">100 Puanın Dağılım Tablosu</div>'
                    '<table class="kk-table">'
                    '<thead><tr><th>Kriter</th><th>Hangi Durumda Puan Alır?</th><th>Puan</th></tr></thead>'
                    '<tbody>'
                    '<tr><td><b>1. Ürün Modeli</b></td><td>Birebir aynı model koduysa (ör. ikisi de <code>MR8-AVA15</code>)</td><td class="kk-wt-blue">+30</td></tr>'
                    '<tr><td><b>1. Ürün Modeli</b></td><td>Farklı model ama aynı seriden geliyorsa (ör. ikisi de <code>MR8-...</code>)</td><td class="kk-wt-blue">+12</td></tr>'
                    '<tr><td><b>2. Arıza Türü</b></td><td>Birincil alt arıza türü birebir aynıysa</td><td class="kk-wt-blue">+30</td></tr>'
                    '<tr><td><b>2. Arıza Türü</b></td><td>Alt arıza farklı ama aynı ana arıza grubundaysa</td><td class="kk-wt-blue">+16</td></tr>'
                    '<tr><td><b>3. Ek Bulgular</b></td><td>İki kayıttaki yan bulguların ne kadarının ortak olduğuna göre (ikisinde de ek bulgu yoksa ve alt arıza aynıysa: +3)</td><td class="kk-wt-blue">0 .. +6</td></tr>'
                    '<tr><td><b>3. Hasarlı Parça</b></td><td>Aynı parçada hasar varsa (ör. ikisi de <i>Rulman Grubu</i>)</td><td class="kk-wt-blue">+4</td></tr>'
                    '<tr><td><b>4. Metin Benzerliği</b></td><td>Şikâyet ve rapor yazılarındaki ortak kelime ve ortak kavram benzerliğine göre</td><td class="kk-wt-blue">0 .. +24</td></tr>'
                    '<tr><td><b>5. Öncelik</b></td><td>İkisi de aynı öncelik sınıfındaysa (ör. <i>Orta</i>)</td><td class="kk-wt-blue">+3</td></tr>'
                    '<tr><td><b>5. Doğruluk</b></td><td>İkisinin de doğruluk sonucu aynıysa (ör. <i>Şikâyet Doğru</i>)</td><td class="kk-wt-blue">+3</td></tr>'
                    '</tbody></table>'
                    '</div>'
                    '<div>'
                    '<div class="kk-sub-title">Puanlama Formülü</div>'
                    '<div class="kk-formula-box">'
                    '<div class="kk-formula-lbl">1. Metin ve Kavram Benzerliği (0 ile 1 Arası)</div>'
                    '<div class="kk-formula-eq">Metin_Benzerliği = max(0.65 × Kelime_Benzerliği + 0.35 × Kavram_Benzerliği, 0.80 × Kavram_Benzerliği)</div>'
                    '<p class="kk-formula-note">Aynı dildeki yazılarda hem kelimeler hem teknik kavramlar birlikte sayılır. Biri Türkçe biri İngilizceyse ortak teknik kavramlar puanı belirler.</p>'
                    '</div>'
                    '<div class="kk-formula-box">'
                    '<div class="kk-formula-lbl">2. Metin Puanı (En Fazla 24 Puan)</div>'
                    '<div class="kk-formula-eq">Metin_Puanı = min(24, (Metin_Benzerliği ^ 0.72) × 28)</div>'
                    '<p class="kk-formula-note">İki kayıt neredeyse aynı cümlelerle anlatılmışsa bu bölümden 24’e yakın tam puan gelir.</p>'
                    '</div>'
                    '<div class="kk-formula-box">'
                    '<div class="kk-formula-lbl">3. Toplam Eşleşme Yüzdesi</div>'
                    '<div class="kk-formula-eq">Eşleşme (%) = Model + Arıza + Ek_Bulgu_ve_Parça + Metin + Öncelik_Doğruluk</div>'
                    '<p class="kk-formula-note">Tablodan bir satıra tıklayıp açtığınız <b>Karşılaştırma Paneli</b>’nde iki kayıtta ortak geçen kelimeler <span style="background:#dff0fe;color:#124275;padding:1px 5px;border-radius:4px;font-weight:700;">mavi</span>, sadece birinde geçenler <span style="background:#fef4de;color:#7c4b09;padding:1px 5px;border-radius:4px;font-weight:700;">krem</span> renkle gösterilir.</p>'
                    '</div>'
                    '</div>'
                    '</div>'
                    '<div class="kk-example-box">'
                    '<div class="kk-example-hdr">'
                    '<div class="kk-example-title">Örnek Hesaplama (Neden Biri %100, Diğeri %98 Çıkar?)</div>'
                    '<span class="kk-pill kritik">Sonuç: %98 Eşleşme</span>'
                    '</div>'
                    '<div class="kk-example-scenario">'
                    '<strong>Örnek Vaka:</strong> İki kayıt da <b>MR8-AVA15</b> modelinde, ikisinde de ana arıza <b>Rulman yerinden ayrılması</b>, hasarlı parça <b>Rulman Grubu</b>, öncelik <b>Orta</b> ve sonuç <b>Şikâyet Doğru</b>. '
                    'Tek farkları, yan bulguların 3’te 2’sinin ortak olması (0.67) ve metinlerinin birbirine çok yakın olması (0.82).'
                    '</div>'
                    '<div class="kk-example-steps">'
                    '<div class="kk-ex-step">'
                    '<div class="kk-ex-step-num">Adım 1 · Ortak Temel Bilgiler</div>'
                    '<div class="kk-ex-step-calc">Model: +30 | Alt Arıza: +30<br>Parça: +4 | Öncelik+Doğruluk: +6<br>Ara Toplam = 70 puan</div>'
                    '<p class="kk-ex-step-desc">Model, ana arıza, hasarlı parça, öncelik ve doğruluk birebir aynı olduğu için doğrudan 70 puan gelir.</p>'
                    '</div>'
                    '<div class="kk-ex-step">'
                    '<div class="kk-ex-step-num">Adım 2 · Ek Bulgu &amp; Yazı Benzerliği</div>'
                    '<div class="kk-ex-step-calc">Ek Bulgu: 6 × 0.67 = +4 puan<br>Metin: min(24, 0.82^0.72 × 28) = +24 puan</div>'
                    '<p class="kk-ex-step-desc">Ek bulguların büyük kısmı ortak olduğu için 6 yerine 4 puan, yazılar neredeyse aynı olduğu için tam 24 puan eklenir.</p>'
                    '</div>'
                    '<div class="kk-ex-step">'
                    '<div class="kk-ex-step-num">Adım 3 · Toplam Yüzde</div>'
                    '<div class="kk-ex-step-calc">Toplam = 70 + 4 + 24 = %98</div>'
                    '<p class="kk-ex-step-desc">Ek bulgular da birebir aynı olsaydı (+6 puan) sonuç <b>%100</b> çıkardı.</p>'
                    '</div>'
                    '</div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            # --- 3.3 ARIZA SINIFLANDIRMASI ---
            with alg_cls:
                st.markdown(
                    '<div class="kk-card-full">'
                    f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_layers}</span>'
                    '<div><div class="kk-card-title">Arıza Sınıflandırması Nasıl Çalışır? (9 Ana Grup · 41 Alt Tür)</div>'
                    '<div class="kk-card-sub">Metinlerdeki parça ve hasar ifadelerini okuyarak her kaydı doğru arıza grubuna yerleştiren kurallar</div></div></div>'
                    '<div class="kk-nlp-split" style="margin-top:4px;">'
                    '<div>'
                    '<div class="kk-sub-title">Sistem Etiketi Nasıl Seçer?</div>'
                    '<ul class="kk-list">'
                    '<li><strong>Parça ve Hasar Birlikte Aranır:</strong> Metinde tek başına <i>"rulman"</i> veya <i>"sıcaklık"</i> kelimesi geçmesi yetmez. Parça adı ile arıza ifadesinin aynı cümlede birlikte geçmesi gerekir (ör. <i>"distal bearings are detached"</i> → <b>Rulman yerinden ayrılması</b>).</li>'
                    '<li><strong>Olumsuz Cümleler Elenir:</strong> <i>"Isınma görülmedi (no overheating)"</i>, <i>"doğrulanmadı"</i>, <i>"şartname içi çalıştı"</i> veya <i>"eğer / olabilir"</i> gibi cümleler arıza olarak sayılmaz.</li>'
                    '<li><strong>Hangi Metne Öncelik Verilir?</strong> Aynı kayıtta birden fazla metin varsa en güvenilir teknik kaynağa öncelik verilir:<br>'
                    '<b>1. Üretici / Servis Raporu (100 puan)</b> → <b>2. Kayıtlı Neden Alanı (95 puan)</b> → <b>3. Müşteri Şikâyet Metni (60 puan)</b>.</li>'
                    '<li><strong>Birincil Alt Arıza ve Ek Bulgular:</strong> Raporda <i>"Ayrıca not edildi (It was also noted)"</i> diye eklenen yan bulguların puanı düşürülür (-55 puan). Böylece asıl arızanın önüne geçmez ama kaybolmasın diye <b>Ek Bulgular</b> satırına yazılır.</li>'
                    '<li><strong>Net Hasar, Genel İfadeden Önceliklidir:</strong> Aynı cümlede hem <i>"Rulman kırılması"</i> hem de genel <i>"Çalışmıyor"</i> ifadesi varsa sistem net olan <b>Rulman kırılması</b> etiketini öne alır.</li>'
                    '<li><strong>Rapordaki Neden Açıklaması Ayrı Gösterilir:</strong> Metinde <i>"olası neden (likely cause / root cause)"</i> geçen cümle ayrı olarak en alt satıra alınır. Üretici nedeni bulamadıysa <i>"Üretici nedeni belirleyememiş"</i> olarak işlenir.</li>'
                    '</ul>'
                    '<div class="kk-callout warn">'
                    '<strong>Önemli Hatırlatma:</strong> Arıza sınıflandırması metinde <b>ne olduğunu</b> özetler, kesin kök neden kanıtı değildir. Detay ekranındaki <i>"Sınıflandırma dayanaklarını göster"</i> kutusunu açarak her etiketin tam olarak hangi cümleden alındığını görebilirsiniz.'
                    '</div>'
                    '</div>'
                    '<div>'
                    '<div class="kk-sub-title">9 Ana Arıza Grubu ve Alt Türler</div>'
                    '<table class="kk-table">'
                    '<thead><tr><th>Ana Arıza Grubu</th><th>İçindeki Alt Arıza Türleri (Toplam 41)</th></tr></thead>'
                    '<tbody>'
                    '<tr><td><b>1. Rulman sistemi</b></td><td>Yerinden ayrılma, kırılma/dağılma, aşınma, korozyon, sıkışma/pürüzlü çalışma, hizalama/yataklama, türü belirtilmemiş hasar</td></tr>'
                    '<tr><td><b>2. Uç ve kilitleme</b></td><td>Uç takılamaması, çıkarılamaması, kilitleme/tutma kaybı, pens/kilit hasarı, aksesuar oturma uyumsuzluğu</td></tr>'
                    '<tr><td><b>3. Tüp ve hareket</b></td><td>Tüp uzatma/geri çekme sorunu, ayar halkası/hareket sertliği</td></tr>'
                    '<tr><td><b>4. Mil ve dişli</b></td><td>Mil/dişli aşınması, kırılması, korozyonu</td></tr>'
                    '<tr><td><b>5. Gövde ve yapısal</b></td><td>Tüp/gövde eğilmesi, kırılması/çatlağı, uç/gövde aşınması, kesici uç kırılması, parça gevşemesi, ölçü/tolerans uygunsuzluğu</td></tr>'
                    '<tr><td><b>6. Termal sorunlar</b></td><td>Aşırı ısınma, ısıl hasar/yanma bulgusu</td></tr>'
                    '<tr><td><b>7. Elektrik ve bağlantı</b></td><td>Kablo/konnektör hasarı, bağlantı temassızlığı, elektrik kaçağı/izolasyon (HiPot), elektronik/sargı, duman/kıvılcım/kısa devre</td></tr>'
                    '<tr><td><b>8. Fonksiyon ve hareket</b></td><td>Çalışmama/ani durma, güç/devir kaybı, anormal ses, titreşim/salgı</td></tr>'
                    '<tr><td><b>9. Yüzey ve sızdırmazlık</b></td><td>Tüp/gövde korozyonu, diğer oksitlenme, işaret/renk halkası silinmesi, kirlenme/yabancı madde, sıvı/hava kaçağı</td></tr>'
                    '<tr><td><b>Sınıflandırılamayan</b></td><td>Belirli arıza bulgusu yok (metinde somut bir parça-hasar ifadesi yoksa)</td></tr>'
                    '</tbody></table>'
                    '</div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

            # --- 3.4 DOĞRULUK ANALİZİ (DETAYLI VE SOMUT ÖRNEKLERLE) ---
            with alg_val:
                st.markdown(
                    '<div class="kk-card-full">'
                    f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_shield}</span>'
                    '<div><div class="kk-card-title">Doğruluk Analizi Nasıl Çalışır? (Müşteri Şikâyeti vs. Üretici Raporu)</div>'
                    '<div class="kk-card-sub">Müşterinin bildirdiği sorun gerçekten cihazda var mı? Sistemin karar adımları ve gerçek vaka örnekleri</div></div></div>'
                    '<div class="kk-nlp-split" style="margin-top:4px;">'
                    # SOL SÜTUN: ADIM ADIM KARAR SIRASI VE 4 SONUÇ SINIFI
                    '<div>'
                    '<div class="kk-sub-title">1. Sistem Kararı Hangi Sırayla Verir?</div>'
                    '<ul class="kk-list">'
                    '<li><strong>Adım 1 — Elle Verilen Karar Her Zaman Önceliklidir:</strong> Kalite personeli kayıt detayından elle <i>"Geçerli şikâyet"</i> veya <i>"Yersiz / yanlış şikâyet"</i> seçtiyse sistem otomatik tahmini bırakır, doğrudan bu kararı gösterir.</li>'
                    '<li><strong>Adım 2 — Rapor Temizliği Yapılır:</strong> Elle karar yoksa üretici raporuna bakılır. Raporun sonundaki standart yasal metinler kesilir. Ayrıca raporda müşterinin iddiasını tekrar eden cümleler (<i>"Müşteri şunu bildirdi / it was reported..."</i>) ve olumsuz ifadeler (<i>"görülmedi / no / not"</i>) ayıklanır; böylece müşterinin iddiası yanlışlıkla üretici tespiti sanılmaz.</li>'
                    '<li><strong>Adım 3 — 4 Sonuçtan Biri Seçilir:</strong> Temizlenen üretici raporunda hangi kanıtların geçtiğine göre aşağıdaki 4 etiketten biri atanır:</li>'
                    '</ul>'
                    '<table class="kk-table" style="margin-top:8px;">'
                    '<thead><tr><th>Sonuç Etiketi</th><th>Ne Zaman Bu Sonuç Çıkar?</th></tr></thead>'
                    '<tbody>'
                    '<tr><td><span class="kk-pill yuksek">Şikâyet Doğru</span></td><td>Raporda <i>doğrulandı (confirmed), kırık (broken), aşınmış (worn), yerinden çıkmış (detached), korozyon, değiştirildi, onarıldı</i> gibi somut bir hasar tespiti varsa.</td></tr>'
                    '<tr><td><span class="kk-pill dusuk">Şikâyet Yanlış</span></td><td>Hiçbir hasar bulunmamış ve raporda <i>doğrulanmadı (not confirmed), tekrarlanamadı, hata bulunamadı (no defect found), şartnameye uygun çalıştı (within specification)</i> yazıyorsa.</td></tr>'
                    '<tr><td><span class="kk-pill orta">İnceleme Yapılıyor</span></td><td>Cihaz inceleme için henüz gönderilmediyse (<i>not returned / iade edilmedi</i>) veya laboratuvar incelemesi hâlâ sürüyorsa.</td></tr>'
                    '<tr><td><span class="kk-pill notr">Çözüm Belirtilmemiş</span></td><td>Üretici inceleme raporu alanı tamamen boşsa veya sadece <i>"henüz girilmemiş"</i> yazıyorsa.</td></tr>'
                    '</tbody></table>'
                    '</div>'
                    # SAĞ SÜTUN: DETAY SAYFASINDAKİ BUTON NASIL ÇALIŞIR?
                    '<div>'
                    '<div class="kk-sub-title">2. "Doğruluk Analizini Başlat" Butonu Ne Yapar?</div>'
                    '<p class="kk-prose-p">'
                    '<b>Şikâyet Detayı → Doğruluk Analizi</b> sekmesinde müşteri şikâyeti ile üretici raporu yan yana gösterilir. '
                    'Sağdaki mavi <b>Doğruluk Analizini Başlat</b> butonuna bastığınızda sistem iki kademeli çalışır:'
                    '</p>'
                    '<div class="kk-formula-box">'
                    '<div class="kk-formula-lbl">1. Önce Yapay Zekâ İncelemesi (Bağlıysa)</div>'
                    '<p class="kk-formula-note">Ayarlarda aktif bir yapay zekâ (Gemini, Groq veya Ollama) varsa iki metni birlikte okur ve 4 soruya net cevap arar:<br>'
                    '• Cihaz gerçekten incelenmiş mi?<br>'
                    '• Bildirilen kusur doğrulanmış mı?<br>'
                    '• Raporda ölçülen bir sıcaklık değeri (°F) var mı?<br>'
                    '• Tespit edilen somut hasarlar nelerdir?<br>'
                    'Bu bilgilere göre size sade bir Türkçe özet paragrafı yazar.</p>'
                    '</div>'
                    '<div class="kk-formula-box">'
                    '<div class="kk-formula-lbl">2. Yedek Yerleşik Kural Sistemi (Yapay Zekâ Kapalıysa)</div>'
                    '<p class="kk-formula-note">İnternet veya yapay zekâ bağlantısı yoksa ekran hata vermez. Sistemin kendi yerleşik kuralları devreye girer; müşterinin bildirdiği sorun konusu ile (ör. aşırı ısınma, rulman sesi, pens sıkışması) üretici raporunun sonucunu eşleştirip gerekçeli karar metnini anında üretir.</p>'
                    '</div>'
                    '<div class="kk-callout">'
                    '<strong>Nasıl Anlarım?</strong> Çıkan mavi sonuç kutusunun hemen üstünde <i>"Analiz Metodu"</i> satırı görünür; sonucun yapay zekâ ile mi yoksa yerleşik kuralla mı üretildiğini oradan görebilirsiniz.'
                    '</div>'
                    '</div>'
                    '</div>'
                    # ALT BÖLÜM: 3 GERÇEK VAKA ÖRNEĞİ
                    '<div class="kk-example-box">'
                    '<div class="kk-example-hdr">'
                    '<div class="kk-example-title">3 Somut Örnekle Doğruluk Analizi Nasıl Karar Verir?</div>'
                    '<span class="kk-pill orta">Gerçek Senaryolar</span>'
                    '</div>'
                    '<div class="kk-case-grid">'
                    # ÖRNEK 1
                    '<div class="kk-case-card ok">'
                    '<div class="kk-case-top"><span class="kk-case-lbl">Örnek 1 · Hasar Bulundu</span><span class="kk-pill yuksek">Şikâyet Doğru</span></div>'
                    '<div class="kk-case-quote"><strong>Müşteri Şikâyeti:</strong>"Cihaz çalışırken aşırı ses yapıyor ve titreşim var."</div>'
                    '<div class="kk-case-quote"><strong>Üretici Raporu:</strong>"Evaluation determined that distal bearings are detached and bearings are worn. Medtronic submits this report..."</div>'
                    '<p class="kk-case-why"><strong>Sistem Neden Bu Kararı Verdi?</strong> Önce sondaki yasal cümleyi temizledi. Raporda üreticinin kendi tespiti olarak <b>detached (yerinden çıkmış)</b> ve <b>worn (aşınmış)</b> kelimelerini bulduğu için şikâyeti <b>Doğru</b> kabul etti.</p>'
                    '</div>'
                    # ÖRNEK 2
                    '<div class="kk-case-card no">'
                    '<div class="kk-case-top"><span class="kk-case-lbl">Örnek 2 · Testler Temiz Çıktı</span><span class="kk-pill dusuk">Şikâyet Yanlış</span></div>'
                    '<div class="kk-case-quote"><strong>Müşteri Şikâyeti:</strong>"Ameliyat sırasında motor elceği çok ısındı."</div>'
                    '<div class="kk-case-quote"><strong>Üretici Raporu:</strong>"Customer reported overheating. Device was tested; no overheating observed, device operated within specification."</div>'
                    '<p class="kk-case-why"><strong>Sistem Neden Bu Kararı Verdi?</strong> <i>"Customer reported overheating"</i> cümlesini müşteri iddiası olduğu için, <i>"no overheating"</i> kısmını da olumsuz olduğu için ayıkladı. Geriye sadece <b>şartnameye uygun çalıştı</b> kaldığından yanılmadı ve <b>Şikâyet Yanlış</b> dedi.</p>'
                    '</div>'
                    # ÖRNEK 3
                    '<div class="kk-case-card wait">'
                    '<div class="kk-case-top"><span class="kk-case-lbl">Örnek 3 · Cihaz İade Edilmedi</span><span class="kk-pill orta">İnceleme Yapılıyor</span></div>'
                    '<div class="kk-case-quote"><strong>Müşteri Şikâyeti:</strong>"Kesici uç yuvaya takılmıyor, kilitlenmiyor."</div>'
                    '<div class="kk-case-quote"><strong>Üretici Raporu:</strong>"The device was not returned for evaluation. No conclusion can be drawn at this time."</div>'
                    '<p class="kk-case-why"><strong>Sistem Neden Bu Kararı Verdi?</strong> Raporda doğrulanmış bir hasar yok; cihazın henüz fabrikaya gelmediği (<b>not returned</b>) yazıyor. Bu yüzden ne doğru ne yanlış demeden <b>İnceleme Yapılıyor</b> olarak işaretledi.</p>'
                    '</div>'
                    '</div>'
                    '</div>'
                    '</div>',
                    unsafe_allow_html=True,
                )

    # =========================================================================
    # SEKME 4: ROLLER & SIK SORULANLAR
    # =========================================================================
    with tab_roles:
        st.markdown(
            '<div class="kk-card-full">'
            '<div class="kk-card-hdr">'
            f'<span class="kk-card-ic">{ic_shield}</span>'
            '<div><div class="kk-card-title">Kullanıcı Rolleri ve Yetki Tablosu</div>'
            '<div class="kk-card-sub">Sistemdeki 3 kullanıcı rolünün hangi işlemleri yapabildiği</div></div>'
            '</div>'
            '<table class="kk-table">'
            '<thead><tr><th>Rol</th><th>Görüntüleme &amp; Kayıt</th><th>İnceleme, DÖF &amp; Silme</th><th>Sistem &amp; Kullanıcı Yönetimi</th></tr></thead>'
            '<tbody>'
            '<tr><td><strong>Müşteri Hizmetleri</strong></td><td>Dashboard, Şikâyet Listesi, Yeni Kayıt, İletişim Takibi, İş Akışı ve AI Taslak</td><td>Kayıt silme ve teknik durum yönetimi kapalı</td><td>Kapalı</td></tr>'
            '<tr><td><strong>Kalite</strong></td><td>Tüm grafik, liste, detay, iş akışı ve veri aktarımı ekranları</td><td>Üretici raporu, kök neden, DÖF yönetimi, PDF Raporlama ve kayıt silme</td><td>Boş kayıt temizliği</td></tr>'
            '<tr><td><strong>Yönetici</strong></td><td>Tam erişim</td><td>Tam erişim</td><td>Şirket e-posta ayarları, çeviri sıfırlama ve kullanıcı/rol yönetimi</td></tr>'
            '</tbody></table>'
            '</div>',
            unsafe_allow_html=True,
        )

        st.markdown('<div class="kk-faq-title">Sıkça Sorulan Sorular (SSS)</div>', unsafe_allow_html=True)

        with st.expander("1. NLP Skoru (-1 ile +1) ile Öncelik Skoru (0–100) arasındaki fark nedir?"):
            st.markdown(
                "**NLP Skoru** şikâyet ve rapor yazısındaki risk düzeyini `-1` (yüksek riskli/negatif) ile `+1` (koruyucu/pozitif) arasında gösterir. "
                "**Öncelik Skoru** ise bu değerin `50 - (NLP × 64)` hesabıyla `8–99` arası sıralama puanına çevrilmiş halidir. "
                "Pozitif NLP skoru şikâyetin önemsiz olduğu anlamına gelmez; sadece metinde hasta zararı yerine koruyucu bir durum (ör. ameliyat öncesi fark edilme veya testin temiz çıkması) bulunduğunu gösterir."
            )

        with st.expander("2. Tarihçe ve Benzerlik ekranındaki Eşleşme Yüzdesi (%) aynı modelde neden farklı çıkıyor?"):
            st.markdown(
                "Eşleşme yüzdesi sadece ürün modeline bakmaz; 5 başlığın toplamıdır: **Ürün Modeli (30 puan) + Arıza Türü (30 puan) + Ek Bulgular ve Hasarlı Parça (10 puan) + Yazı ve Kavram Benzerliği (24 puan) + Öncelik ve Doğruluk Uyumu (6 puan)**. "
                "Aynı modeldeki iki kaydın yan bulguları veya anlatım metinleri farklıysa yüzdeleri de buna göre değişir."
            )

        with st.expander("3. Arıza Sınıflandırması kesin kök neden anlamına mı gelir?"):
            st.markdown(
                "Hayır. Arıza sınıflandırması (ör. *Rulman yerinden ayrılması*) raporda **ne olduğunu** standart bir başlık altında toplar. "
                "Bunun **neden olduğunu** (kesin kök nedeni) ise laboratuvar incelemesi ve DÖF süreci belirler; üreticinin yazdığı olası neden cümlesi bu yüzden **Rapordaki Neden Açıklaması** satırında ayrı gösterilir."
            )

        with st.expander("4. Doğruluk Analizi 'Şikâyet Yanlış / Hata Yok' derse ne anlama gelir?"):
            st.markdown(
                "Müşteri bir sorun bildirmiş olsa bile, üretici cihazı laboratuvarda test ettiğinde hiçbir kusur bulmadığını ve cihazın normal çalıştığını (`within specification` / `no defect found`) gösterir. "
                "Bu tür durumlarda cihazda değil, kullanılan aksesuarda veya kullanım şeklinde sorun olup olmadığı incelenebilir."
            )

        with st.expander("5. İngilizce FDA kayıtlarını nasıl Türkçeye çevirebilirim?"):
            st.markdown(
                "**Şikâyet Detayı → Genel Bilgiler** sekmesindeki **Orijinal Metinleri Türkçeye Çevir** butonuna basmanız yeterlidir. "
                "Çeviri veritabanına kalıcı olarak kaydedilir; aynı kaydı sonradan tekrar açtığınızda beklemeden doğrudan Türkçe görürsünüz."
            )

        with st.expander("6. İş Akışı ve Takip sekmesinde yaptığım değişiklikler nereye kaydedilir ve önceliği etkiler mi?"):
            st.markdown(
                "Açtığınız veya güncellediğiniz her iş akışı kaydın **Durum**, **Sorumlu**, **Öncelik** ve (yazdıysanız) **Çözüm** bilgilerini günceller; "
                "aynı zamanda tarih, saat ve işlemi yapan kişi adıyla **İşlem Geçmişi** sekmesine otomatik eklenir. "
                "İş akışı açılan bir kayıtta sizin seçtiğiniz öncelik korunur, sistem tarafından otomatik değiştirilmez."
            )

        with st.expander("7. Bir şikâyet kaydına üretici raporu eklediğimde veya güncellediğimde neler değişir?"):
            st.markdown(
                "Üretici raporu kaydedildiğinde sistem bu yeni metne bakarak kaydın **NLP öncelik puanını**, **arıza sınıflandırmasını** ve **doğruluk durumunu** anında yeniden hesaplar; "
                "yaptığınız işlemi de **İşlem Geçmişi**'ne kaydeder."
            )

        with st.expander("8. Dashboard'da 'Orta' veya 'Düşük' öncelik seçtiğimde 'Kritik & Yüksek Öncelik' kartı neden görünmüyor?"):
            st.markdown(
                "Sadece Orta veya Düşük öncelikli kayıtları filtrelediğinizde Kritik & Yüksek sayısı doğal olarak 0 olacağı için ekranda boş yere 0 görünmesin diye o kart otomatik gizlenir ve kalan 4 kart ekrana dengeli yayılır."
            )

        with st.expander("9. Raporlama sekmesindeki PDF formunun alanlarını indirmeden önce düzenleyebilir miyim?"):
            st.markdown(
                "Evet. Tüm alanlar sistemdeki kayıt bilgilerinden otomatik doldurulur; değiştirmek istediğiniz satırları düzenleyip **Rapor Bilgilerini Güncelle ve PDF Hazırla** butonuna bastıktan sonra güncel PDF dosyasını indirebilirsiniz."
            )

        with st.expander("10. E-posta aktarımında kişisel maillerim sisteme düşer mi?"):
            st.markdown(
                "Hayır. Sistem sadece konu başlığında belirlediğiniz etiket (varsayılan: `[SIKAYET]`) geçen e-postaları şikâyet kaydına çevirir; "
                "diğer kişisel e-postalarınıza hiç dokunmaz ve okundu bilgisini değiştirmez."
            )

        with st.expander("11. Excel veya FDA MAUDE aktarımı mevcut kayıtlarımı siler veya aynı kaydı iki kez ekler mi?"):
            st.markdown(
                "Hayır. Veri aktarımı eski kayıtlarınızı asla silmez. Hem Excel yüklemesinde hem de FDA güncellemesinde aynı Sipariş/MDR numarasına sahip kayıtlar otomatik fark edilip atlanır."
            )

        with st.expander("12. AI Asistanı yanıt vermezse veya bulut kotası dolarsa ne olur?"):
            st.markdown(
                "Google Gemini veya diğer bulut yapay zekâ servislerinde yoğunluk/kota sorunu olursa sistem otomatik olarak açık olan diğer modele geçer. "
                "Hiçbir bulut modeli yanıt vermezse **Kalite360’ın kendi yerleşik analiz motoru** devreye girer ve canlı veritabanı üzerinden sorunuzu yanıtlamaya devam eder."
            )

        with st.expander("13. Yanlışlıkla eklenen şikâyet kayıtlarını tekil veya toplu olarak nasıl silebilirim?"):
            st.markdown(
                "**Kalite** veya **Yönetici** hesabıyla giriş yaptıysanız; tek bir kaydı **Şikâyet Detayı** sağ üstündeki **Bu Kaydı Sil** butonundan, birden fazla kaydı ise **Şikâyet Listesi**'ndeki **Kayıt Silme Modu** veya sayfa altındaki hızlı arama kutusundan seçip onaylayarak kalıcı olarak silebilirsiniz."
            )
        # =========================================================================
    # SEKME 5: BİZ KİMİZ?
    # =========================================================================
    with tab_about:
        ic_team = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>'
        ic_uni = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/></svg>'

        st.markdown(
            '<div class="kk-hero">'
            '<div class="kk-hero-title">Biz Kimiz?</div>'
            '<p class="kk-hero-text">Kalite360; <b>Ondokuz Mayıs Üniversitesi Endüstri Mühendisliği Bölümü</b> öğrencileri tarafından, '
            '<b>Endüstri Mühendisliği Tasarımı</b> dersi kapsamında <b>Prof. Dr. Sermin Elevli</b> danışmanlığında tasarlanmış ve geliştirilmiştir. '
            'Projemiz; tıbbi cihaz üretimi alanında farklı kanallardan gelen müşteri şikâyetlerinin tek bir platformda toplanmasını, '
            'analitik yöntemlerle sınıflandırılıp önceliklendirilmesini ve kalite mühendisliği süreçlerinin veriye dayalı yönetilmesini amaçlamaktadır.</p>'
            '</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            '<div class="kk-card-full">'
            '<div class="kk-card-hdr">'
            f'<span class="kk-card-ic">{ic_team}</span>'
            '<div><div class="kk-card-title">Proje Ekibi</div>'
            '<div class="kk-card-sub">Ondokuz Mayıs Üniversitesi · Mühendislik Fakültesi · Endüstri Mühendisliği Bölümü</div></div>'
            '</div>'
            '<div class="kk-step-grid" style="margin-bottom:0;">'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">ME</div>'
            '<div class="kk-step-t">Melih Erçin</div>'
            '<p class="kk-step-d">Endüstri Mühendisliği Öğrencisi</p>'
            '</div>'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">CA</div>'
            '<div class="kk-step-t">Caner Aydın</div>'
            '<p class="kk-step-d">Endüstri Mühendisliği Öğrencisi</p>'
            '</div>'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">FB</div>'
            '<div class="kk-step-t">Fatmanur Ballı</div>'
            '<p class="kk-step-d">Endüstri Mühendisliği Öğrencisi</p>'
            '</div>'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">NY</div>'
            '<div class="kk-step-t">Nisanur Yıldırım</div>'
            '<p class="kk-step-d">Endüstri Mühendisliği Öğrencisi</p>'
            '</div>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            '<div class="kk-card-full">'
            '<div class="kk-card-hdr">'
            f'<span class="kk-card-ic">{ic_uni}</span>'
            '<div><div class="kk-card-title">Akademik Danışmanlık ve Ders Bilgileri</div>'
            '<div class="kk-card-sub">Tasarım sürecinin akademik çerçevesi</div></div>'
            '</div>'
            '<div class="kk-card-grid" style="margin-bottom:0;">'
            '<div class="kk-inner-box">'
            '<div class="kk-sub-title">Proje Danışmanı</div>'
            '<p class="kk-prose-p" style="margin-bottom:0;"><b>Prof. Dr. Sermin Elevli</b><br>'
            'Ondokuz Mayıs Üniversitesi · Endüstri Mühendisliği Bölümü</p>'
            '</div>'
            '<div class="kk-inner-box">'
            '<div class="kk-sub-title">Ders ve Kapsam</div>'
            '<p class="kk-prose-p" style="margin-bottom:0;"><b>Endüstri Mühendisliği Tasarımı</b><br>'
            'Tıbbi cihaz sektörüne yönelik bütünleşik şikâyet yönetimi, arıza analizi ve karar destek yazılımı geliştirme çalışması.</p>'
            '</div>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )