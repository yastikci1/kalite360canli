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

        /* Üst Başlık (Diğer Sayfalarla Birebir Uyumlu) */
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

        /* Sekme (Tab) Barı — Kurumsal Stil */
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

        /* Rehber Kartları (2 Sütunlu & Tam Genişlik) */
        .kk-card-grid {
            display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 16px; margin-bottom: 16px;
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

        /* NLP Detaylı Formül ve Örnek Kutuları */
        .kk-nlp-split {
            display: grid; grid-template-columns: minmax(0, 1.12fr) minmax(0, 0.95fr);
            gap: 18px; margin-top: 14px;
        }
        .kk-sub-title {
            font-size: 0.86rem; font-weight: 800; color: #0b2447;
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
            font-size: 0.86rem; font-weight: 700; color: #0b2447;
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
            font-size: 0.76rem; color: #5b7290; line-height: 1.42; margin: 0;
        }

        /* Öncelik & Rol Rozetleri */
        .kk-pill-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
        .kk-pill {
            display: inline-flex; align-items: center; gap: 6px;
            padding: 4px 11px; border-radius: 999px; font-size: 0.77rem; font-weight: 750;
        }
        .kk-pill.kritik { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }
        .kk-pill.yuksek { background: #fef3c7; color: #92400e; border: 1px solid #fde68a; }
        .kk-pill.orta { background: #e0f2fe; color: #0369a1; border: 1px solid #bae6fd; }
        .kk-pill.dusuk { background: #dcfce7; color: #166534; border: 1px solid #86efac; }

        /* Tablo Stili */
        .kk-table {
            width: 100%; border-collapse: separate; border-spacing: 0;
            border: 1px solid #dfeaf8; border-radius: 12px; overflow: hidden;
            font-size: 0.82rem; margin-top: 6px;
        }
        .kk-table th {
            background: #e8f1fd; color: #0d264a; font-weight: 750;
            padding: 8px 12px; text-align: left; border-bottom: 1px solid #d4e3f6;
        }
        .kk-table td {
            background: #ffffff; color: #243b59; padding: 8px 12px;
            border-bottom: 1px solid #edf2f9; line-height: 1.45;
        }
        .kk-table tr:last-child td { border-bottom: none; }
        .kk-wt-neg { font-weight: 800; color: #dc2626; white-space: nowrap; }
        .kk-wt-pos { font-weight: 800; color: #16a34a; white-space: nowrap; }

        /* Expander Kurumsal Görünüm */
        [data-testid="stAppViewContainer"]:has(.kk-page-root) [data-testid="stExpander"] {
            background: #ffffff !important; border: 1px solid #dbe7f7 !important;
            border-radius: 14px !important; box-shadow: 0 4px 14px rgba(15, 52, 108, 0.04) !important;
            margin-bottom: 10px !important;
        }
        [data-testid="stAppViewContainer"]:has(.kk-page-root) [data-testid="stExpander"] summary {
            color: #0b2447 !important; font-weight: 700 !important; font-size: 0.92rem !important;
        }

        @media (max-width: 1050px) {
            .kk-step-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
            .kk-card-grid, .kk-nlp-split, .kk-example-steps { grid-template-columns: 1fr; }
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
        '<p class="kk-header-sub">Kalite360 modüllerini, iş akışlarını, NLP önceliklendirme mantığını ve yapay zekâ asistanını hızlıca öğrenin</p></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    tab_start, tab_pages, tab_ai, tab_roles = st.tabs([
        ":material/rocket_launch: Hızlı Başlangıç",
        ":material/menu_book: Sayfa Rehberleri",
        ":material/psychology: AI Asistan & NLP Mantığı",
        ":material/verified_user: Roller & Sık Sorulanlar",
    ])

    # İkonlar
    ic_dash = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="3.5" width="17" height="17" rx="3"/><path d="M8 16v-4"/><path d="M12 16V9"/><path d="M16 16v-6"/></svg>'
    ic_list = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="3.5" width="14" height="17.5" rx="2.5"/><path d="m8.5 10.5 1.4 1.4 2.6-2.6"/><path d="M14.5 10.5h2"/><path d="m8.5 15.2 1.4 1.4 2.6-2.6"/><path d="M14.5 15.2h2"/></svg>'
    ic_detail = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="13" y2="17"/></svg>'
    ic_upload = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>'
    ic_ai = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 15h3M1 9h3M1 15h3"/></svg>'
    ic_shield = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.5 19.5 5.8v5.6c0 5-3.4 8.8-7.5 10.6-4.1-1.8-7.5-5.6-7.5-10.6V5.8L12 2.5Z"/><path d="m8.8 12 2.2 2.2 4.4-4.4"/></svg>'

    # =========================================================================
    # SEKME 1: HIZLI BAŞLANGIÇ
    # =========================================================================
    with tab_start:
        st.markdown(
            '<div class="kk-hero">'
            '<div class="kk-hero-title">Kalite360’a Hoş Geldiniz</div>'
            '<p class="kk-hero-text">Kalite360; müşteri şikâyetlerini ve FDA MAUDE gibi uluslararası saha bildirimlerini tek merkezde toplayan, '
            'ISO 14971 uyumlu NLP motoruyla önceliklendiren, teknik arıza taksonomisine ayıran ve DÖF / FR-66 raporlama süreçlerini hızlandıran kurumsal karar destek platformudur.</p>'
            '</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            '<div class="kk-step-grid">'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">1</div>'
            '<div class="kk-step-t">Veri Aktarın</div>'
            '<p class="kk-step-d"><b>Veri Aktarımı</b> sayfasından manuel form, serbest metin analizi, Excel/CSV, E-posta (IMAP) veya FDA MAUDE senkronizasyonu ile şikâyet ekleyin.</p>'
            '</div>'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">2</div>'
            '<div class="kk-step-t">Dashboard’dan İzleyin</div>'
            '<p class="kk-step-d"><b>Müşteri Şikâyetleri</b> ve <b>Teknik Arıza Analizi</b> sekmelerinde trendleri, öncelik dağılımını, kelime bulutunu ve 80/20 Pareto odağını inceleyin.</p>'
            '</div>'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">3</div>'
            '<div class="kk-step-t">Detay &amp; İş Akışı Yönetin</div>'
            '<p class="kk-step-d"><b>Şikâyet Listesi</b>’nde bir satıra tıklayıp detaya girin; üretici raporu ekleyin, <b>İş Akışı ve Takip</b> başlatın, benzer vakaları kıyaslayın.</p>'
            '</div>'
            '<div class="kk-step-card">'
            '<div class="kk-step-num">4</div>'
            '<div class="kk-step-t">Raporlayın &amp; AI Kullanın</div>'
            '<p class="kk-step-d">Tek tıkla <b>FR-66 PDF</b> çıktısı alın; sağ alttaki <b>AI Asistanı</b> ile 6M kök neden analizi, DÖF/8D taslağı ve müşteri geri dönüş metni oluşturun.</p>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            '<div class="kk-card-full">'
            '<div class="kk-card-hdr">'
            f'<span class="kk-card-ic">{ic_shield}</span>'
            '<div><div class="kk-card-title">Temel Kavramlar: Şikâyet vs. Teknik Arıza</div>'
            '<div class="kk-card-sub">Analizleri doğru okumak için sistemdeki iki temel ayrım</div></div>'
            '</div>'
            '<ul class="kk-list">'
            '<li><strong>Müşteri Şikâyeti:</strong> Hastane, klinik veya müşteri tarafından iletilen her türlü geri bildirimdir. Her şikâyet mutlaka ürün kaynaklı teknik bir arıza anlamına gelmez.</li>'
            '<li><strong>Doğrulanan Teknik Arıza:</strong> Üretici veya teknik servis incelemesinde fiziksel ya da fonksiyonel kusurun teyit edildiği vakalardır.</li>'
            '<li><strong>Yersiz / Hata Bulunamadı:</strong> Cihazın laboratuvar testlerinde tüm şartnamelere uygun çalıştığının tespit edildiği bildirimlerdir.</li>'
            '<li><strong>Arıza Sınıflandırması vs. Kök Neden:</strong> Sistemin atadığı alt arıza türü (ör. <i>Rulman yerinden ayrılması</i>) metindeki somut bulguyu sınıflandırır; kesin kök neden kanıtı teknik doğrulama ve DÖF sürecinde belirlenir.</li>'
            '</ul>'
            '</div>',
            unsafe_allow_html=True,
        )

    # =========================================================================
    # SEKME 2: SAYFA REHBERLERİ
    # =========================================================================
    with tab_pages:
        st.markdown(
            '<div class="kk-card-grid">'
            '<div class="kk-card">'
            f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_dash}</span>'
            '<div><div class="kk-card-title">Dashboard</div><div class="kk-card-sub">Üst düzey KPI, trend ve 80/20 Pareto ekranı</div></div></div>'
            '<ul class="kk-list">'
            '<li><strong>Müşteri Şikâyetleri Sekmesi:</strong> Ürün, tarih, öncelik ve doğrulama filtreleriyle şikâyet trendi, kategori treemap ve öncelik dağılımını izleyin.</li>'
            '<li><strong>Ürün Bazlı Öncelik Skoru:</strong> Normal görünümde en çok şikâyet alan ilk 5 ürün gösterilir; <b>Tam Ekran</b> butonuyla tüm ürünleri büyük pencerede görebilirsiniz.</li>'
            '<li><strong>Teknik Arıza Analizi Sekmesi:</strong> 9 ana mühendislik grubu, 41 alt arıza türü, üretici raporu kelime bulutu ve <b>80/20 Pareto</b> grafiğini sunar.</li>'
            '<li><strong>Dinamik Çapraz Filtre:</strong> Arıza dağılım grafiğindeki herhangi bir çubuğa tıklayarak sayfadaki diğer grafikleri o arızaya odaklayabilirsiniz.</li>'
            '</ul>'
            '</div>'
            '<div class="kk-card">'
            f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_list}</span>'
            '<div><div class="kk-card-title">Şikâyet Listesi</div><div class="kk-card-sub">Arama, çoklu filtreleme, Excel çıktısı ve kayıt silme</div></div></div>'
            '<ul class="kk-list">'
            '<li><strong>Detay Açma:</strong> Herhangi bir şikâyetin detayına girmek için tablodaki ilgili satıra tek tıklamanız yeterlidir.</li>'
            '<li><strong>Gelişmiş Filtreler:</strong> Serbest metin arama, ürün modeli, şikâyet doğruluğu, ana arıza grubu ve alt arıza türü filtrelerini birlikte kullanabilirsiniz.</li>'
            '<li><strong>Excel Olarak İndir:</strong> Aktif filtrelere göre listelenen tüm kayıtları sınıflandırma kanıtlarıyla birlikte <code>.xlsx</code> olarak indirir.</li>'
            '<li><strong>Kayıt Silme Modu:</strong> Kalite ve Yönetici rolleri, tablodan kutucuklarla toplu silme veya sayfa altından şikâyet no ile hızlı silme yapabilir.</li>'
            '</ul>'
            '</div>'
            '<div class="kk-card">'
            f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_detail}</span>'
            '<div><div class="kk-card-title">Şikâyet Detayı (7 Sekme)</div><div class="kk-card-sub">Uçtan uca teknik inceleme, takip ve raporlama</div></div></div>'
            '<ul class="kk-list">'
            '<li><strong>Genel Bilgiler:</strong> Ürün/MDR bilgileri, 0–100 NLP öncelik skoru, arıza sınıflandırması, tek tıkla <b>Türkçe çeviri</b> ve üretici raporu ekleme/güncelleme.</li>'
            '<li><strong>Doğruluk Analizi:</strong> Müşteri beyanı ile üretici teknik servis raporunu karşılaştırarak şikâyetin doğrulanma durumunu özetler.</li>'
            '<li><strong>İletişim Takibi &amp; İş Akışı ve Takip:</strong> Müşteri görüşmelerini kaydedin; yeni <b>İş Akışı</b> açarak departman, sorumlu personel, hedef tarih ve çözüm notu atayın.</li>'
            '<li><strong>İşlem Geçmişi (Audit Log):</strong> Kayıt oluşturma, rapor güncelleme, iş akışı ve DÖF işlemlerinin tamamı tarih ve kullanıcı bilgisiyle otomatik kaydedilir.</li>'
            '<li><strong>Tarihçe ve Benzerlik:</strong> TF-IDF + teknik taksonomi ile en benzer geçmiş vakaları listeler; satıra tıklayınca yan yana <b>Diff Karşılaştırma</b> açılır.</li>'
            '<li><strong>Raporlama (FR-66):</strong> Alanları otomatik doldurulmuş kurumsal <b>FR-66R(06)-TR</b> formunu düzenleyip PDF olarak indirin.</li>'
            '</ul>'
            '</div>'
            '<div class="kk-card">'
            f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_upload}</span>'
            '<div><div class="kk-card-title">Veri Aktarımı ve Yönetim</div><div class="kk-card-sub">4 farklı veri giriş kanalı ve sistem ayarları</div></div></div>'
            '<ul class="kk-list">'
            '<li><strong>Manuel &amp; Metin Analizi:</strong> Formu elle doldurun veya e-posta/servis metnini yapıştırarak alanları otomatik çıkarttırın.</li>'
            '<li><strong>Excel / CSV Aktarımı:</strong> Örnek şablonu indirip toplu yükleme yapın; mükerrer Sipariş/MDR numaraları otomatik atlanır.</li>'
            '<li><strong>E-posta (IMAP):</strong> E-posta adresi ve 16 haneli uygulama parolasıyla yalnızca <code>[SIKAYET]</code> etiketli mailleri içeri alın.</li>'
            '<li><strong>FDA MAUDE Senkronizasyonu:</strong> Takip edilen modelleri tek tıkla güncelleyin veya özel marka/model sorgusuyla yeni vaka çekin.</li>'
            '<li><strong>Yönetim Sayfası:</strong> Çeviri önbelleği, boş kayıt temizliği, şirket SMTP bildirimi ve kullanıcı/rol yönetimi buradan yapılır.</li>'
            '</ul>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    # =========================================================================
    # SEKME 3: AI ASİSTAN & NLP MANTIĞI (DETAYLI FORMÜL VE ÖRNEK DAHİL)
    # =========================================================================
    with tab_ai:
        st.markdown(
            '<div class="kk-card-full">'
            f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_ai}</span>'
            '<div><div class="kk-card-title">Sağ Alt Kalite360 AI Asistanı</div>'
            '<div class="kk-card-sub">Canlı veritabanı bağlantılı 3 uzman sekme</div></div></div>'
            '<ul class="kk-list">'
            '<li><strong>Sohbet &amp; Analiz:</strong> Günlük dille ürün, müşteri, trend, Pareto ve DÖF soruları sorun. Sol alttaki <b>+</b> butonuyla hazır hızlı komutları açabilirsiniz.</li>'
            '<li><strong>Müşteri Geri Dönüşü Oluştur:</strong> Seçili şikâyetin durumuna göre (E-posta / SMS, Kurumsal / Empatik / Teknik üslup) uydurma veri içermeyen taslaklar üretir ve kaydeder.</li>'
            '<li><strong>6M &amp; DÖF / 8D:</strong> Veritabanındaki benzer vakaları tarayarak <b>6M (Ishikawa)</b> raporu (HTML) ve kullanıcı onaylı <b>DÖF / 8D</b> planı (PDF / Excel) oluşturur.</li>'
            '<li><strong>Model Ayarları:</strong> Google Gemini, Groq/OpenAI veya yerel Ollama motorunu ayarlar panelinden seçip test edebilirsiniz.</li>'
            '</ul>'
            '</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            '<div class="kk-card-full">'
            f'<div class="kk-card-hdr"><span class="kk-card-ic">{ic_shield}</span>'
            '<div><div class="kk-card-title">NLP Öncelik Skorlama Mantığı (ISO 14971)</div>'
            '<div class="kk-card-sub">Negasyon korumalı, çift kaynaklı (Müşteri Beyanı + Üretici Raporu) 0–100 risk puanlama motoru</div></div></div>'
            '<ul class="kk-list">'
            '<li><strong>Ön Temizlik &amp; Negasyon Koruması:</strong> FDA raporlarının sonundaki standart yasal şablonlar temizlenir. Yakalanan her risk teriminin solundaki 110 ve sağındaki 75 karakter taranır; <i>"No patient injury"</i>, <i>"not confirmed"</i>, <i>"hasta zararı yok"</i> gibi olumsuzluklar veya <i>"if / potential for / olası"</i> gibi şart kipleri varsa eşleşme <b>yok sayılır</b>.</li>'
            '<li><strong>Çift Kaynak &amp; Üretici Doğrulama Çarpanı:</strong> Hem müşteri bildirimi hem üretici laboratuvar raporu taranır. Üretici raporunda da doğrulanan teknik arıza bulgularının ağırlığı <b>%15 artırılır (× 1,15)</b>; 3 veya daha fazla ayrı teknik arıza doğrulanırsa ek <b>-0,07</b> ceza uygulanır.</li>'
            '<li><strong>Azalan Marjinal Etki:</strong> Aynı vakada birden fazla bulgu varsa cezalar en ağırdan hafife sıralanır; en ağır bulgu tam (<b>%100</b>), ikincil bulgular <b>%62</b> ağırlıkla toplanarak skorun yapay olarak şişmesi engellenir.</li>'
            '<li><strong>Koruyucu (Risk Düşürücü) Faktörler:</strong> Vakada gerçek bir hasta zararı yoksa; testlerde kusur çıkmaması, kullanım/bakım öncesi tespit veya hasta zararı olmaması skoru pozitif yönde yumuşatır.</li>'
            '</ul>'
            '<div class="kk-nlp-split">'
            # SOL SÜTUN: AĞIRLIK TABLOSU
            '<div>'
            '<div class="kk-sub-title">Risk Cezaları ve Koruyucu Faktör Ağırlıkları</div>'
            '<table class="kk-table">'
            '<thead><tr><th>Kategori</th><th>Tespit Edilen Bulgu / Bağlam</th><th>Ağırlık</th></tr></thead>'
            '<tbody>'
            '<tr><td><b>Klinik Şiddet</b></td><td>Ölüm / hayati tehlike (<i>Death</i>)</td><td class="kk-wt-neg">-0.66</td></tr>'
            '<tr><td><b>Klinik Şiddet</b></td><td>Dural yırtık / sinir hasarı / CSF kaçağı</td><td class="kk-wt-neg">-0.52</td></tr>'
            '<tr><td><b>Klinik Şiddet</b></td><td>Ciddi yaralanma, yanık, kanama, müdahale</td><td class="kk-wt-neg">-0.42</td></tr>'
            '<tr><td><b>Klinik Şiddet</b></td><td>Ameliyat esnasında vaka (<i>intraoperative</i>)</td><td class="kk-wt-neg">-0.16</td></tr>'
            '<tr><td><b>Teknik Arıza</b></td><td>Elektrik kaçağı / kısa devre / duman / hipot</td><td class="kk-wt-neg">-0.30</td></tr>'
            '<tr><td><b>Teknik Arıza</b></td><td>Aşırı ısınma / termal hasar</td><td class="kk-wt-neg">-0.25</td></tr>'
            '<tr><td><b>Teknik Arıza</b></td><td>Kesici uç / parça kırılması veya kontrol kaybı</td><td class="kk-wt-neg">-0.24</td></tr>'
            '<tr><td><b>Teknik Arıza</b></td><td>Rulman dağılması / yerinden çıkması</td><td class="kk-wt-neg">-0.15</td></tr>'
            '<tr><td><b>Teknik Arıza</b></td><td>Mekanik sıkışma / pens kilidi / tüp eğilmesi</td><td class="kk-wt-neg">-0.12</td></tr>'
            '<tr><td><b>Teknik Arıza</b></td><td>Aşınma, korozyon, titreşim, ses, güç kaybı</td><td class="kk-wt-neg">-0.08</td></tr>'
            '<tr><td><b>Operasyonel</b></td><td>Vaka iptali / 30+ dk gecikme</td><td class="kk-wt-neg">-0.22</td></tr>'
            '<tr><td><b>Operasyonel</b></td><td>Acil ton / acil dönüş / gecikme / tekrar</td><td class="kk-wt-neg">-0.06 .. -0.18</td></tr>'
            '<tr><td><b>Koruyucu (+)</b></td><td>Testlerde kusur doğrulanmadı (şartname içi)</td><td class="kk-wt-pos">+0.26</td></tr>'
            '<tr><td><b>Koruyucu (+)</b></td><td>Bakım / sterilizasyon / kullanım öncesi tespit</td><td class="kk-wt-pos">+0.15</td></tr>'
            '<tr><td><b>Koruyucu (+)</b></td><td>Hasta zararı yok bildirimi</td><td class="kk-wt-pos">+0.13</td></tr>'
            '<tr><td><b>Koruyucu (+)</b></td><td>Cihaz iade edilmedi (ek ağır bulgu yoksa)</td><td class="kk-wt-pos">+0.08</td></tr>'
            '</tbody></table>'
            '</div>'
            # SAĞ SÜTUN: FORMÜLLER VE EŞİK DEĞERLERİ
            '<div>'
            '<div class="kk-sub-title">Matematiksel Hesaplama Formülleri</div>'
            '<div class="kk-formula-box">'
            '<div class="kk-formula-lbl">1. Ham Risk (Azalan Marjinal Etki)</div>'
            '<div class="kk-formula-eq">Ham_Risk = p₀ + 0.62 × (p₁ + p₂ + ... + pₙ)</div>'
            '<p class="kk-formula-note"><b>p₀</b> en ağır (en negatif) risk bulgusu, <b>p₁..pₙ</b> ikincil bulgulardır. Üretici raporunda doğrulanan teknik bulgular bu adımdan önce <b>× 1.15</b> ile çarpılır.</p>'
            '</div>'
            '<div class="kk-formula-box">'
            '<div class="kk-formula-lbl">2. Nihai NLP Bileşik Skoru</div>'
            '<div class="kk-formula-eq">NLP_Skoru = clip(Ham_Risk + Koruyucu_Toplam, -0.98, +0.75)</div>'
            '<p class="kk-formula-note">Skor <b>-0.98</b> (en yüksek risk) ile <b>+0.75</b> (en düşük risk) aralığına sınırlandırılır. Nötr bir kayıt <b>0.00</b> değerindedir.</p>'
            '</div>'
            '<div class="kk-formula-box">'
            '<div class="kk-formula-lbl">3. 0–100 Öncelik Puanı Dönüşümü</div>'
            '<div class="kk-formula-eq">Öncelik_Puanı = clip(50 − (NLP_Skoru × 64), 8.0, 99.0)</div>'
            '<p class="kk-formula-note">NLP skoru azaldıkça öncelik puanı <b>50</b> referans noktasından yukarı çıkar, büyüdükçe aşağı iner.</p>'
            '</div>'
            '<div class="kk-sub-title" style="margin-top:12px;">Öncelik Sınıfı Eşik Değerleri</div>'
            '<div class="kk-pill-row" style="margin-top:6px;">'
            '<span class="kk-pill kritik">Kritik: 78 – 99 (Klinik zarar varsa ≥ 72)</span>'
            '<span class="kk-pill yuksek">Yüksek: 62 – 77.9</span>'
            '<span class="kk-pill orta">Orta: 46 – 61.9</span>'
            '<span class="kk-pill dusuk">Düşük: 8 – 45.9</span>'
            '</div>'
            '</div>'
            '</div>'
            # ALT BÖLÜM: ADIM ADIM ÖRNEK HESAPLAMA
            '<div class="kk-example-box">'
            '<div class="kk-example-hdr">'
            '<div class="kk-example-title">Adım Adım Hesaplama Örneği</div>'
            '<span class="kk-pill orta">Sonuç: 56.4 / 100 · Orta Öncelik</span>'
            '</div>'
            '<div class="kk-example-scenario">'
            '<strong>Örnek Vaka:</strong> Üretici teknik servis raporunda <b>rulman dağılması</b> (-0.15) ve ikincil olarak <b>mekanik aşınma</b> (-0.08) doğrulanmış; '
            'ancak vaka metninde açıkça <b>"hasta zararı yok"</b> (+0.13) bildirilmiştir.'
            '</div>'
            '<div class="kk-example-steps">'
            '<div class="kk-ex-step">'
            '<div class="kk-ex-step-num">Adım 1 · Üretici Çarpanı &amp; Ham Risk</div>'
            '<div class="kk-ex-step-calc">p₀ = -0.15 × 1.15 = -0.1725<br>p₁ = -0.08 × 1.15 = -0.0920<br>Ham = -0.1725 + (0.62 × -0.0920) = -0.2295</div>'
            '<p class="kk-ex-step-desc">Her iki bulgu üretici raporunda doğrulandığı için %15 ek ağırlık alır; ikincil bulgu %62 oranında eklenir.</p>'
            '</div>'
            '<div class="kk-ex-step">'
            '<div class="kk-ex-step-num">Adım 2 · Koruyucu Faktör &amp; NLP Skoru</div>'
            '<div class="kk-ex-step-calc">NLP = -0.2295 + 0.13 = -0.0995<br>Yuvarlanmış NLP Skoru = -0.10</div>'
            '<p class="kk-ex-step-desc">Hasta zararı olmadığı için +0.13 koruyucu faktörü riski azaltır ve bileşik skor -0.10 olur.</p>'
            '</div>'
            '<div class="kk-ex-step">'
            '<div class="kk-ex-step-num">Adım 3 · 0–100 Puan &amp; Sınıf</div>'
            '<div class="kk-ex-step-calc">Puan = 50 − (-0.10 × 64)<br>Puan = 50 + 6.4 = 56.4 / 100</div>'
            '<p class="kk-ex-step-desc">56.4 puanı <b>46 – 61.9</b> aralığına düştüğü için kayıt otomatik olarak <b>Orta Öncelik</b> etiketi alır.</p>'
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
            '<div><div class="kk-card-title">Kullanıcı Rolleri ve Yetki Matrisi</div>'
            '<div class="kk-card-sub">Sistemdeki 3 temel yetki düzeyinin erişim kapsamı</div></div>'
            '</div>'
            '<table class="kk-table">'
            '<thead><tr><th>Rol</th><th>Görüntüleme &amp; Kayıt</th><th>İnceleme, DÖF &amp; Silme</th><th>Sistem &amp; Kullanıcı Yönetimi</th></tr></thead>'
            '<tbody>'
            '<tr><td><strong>Müşteri Hizmetleri</strong></td><td>Dashboard, Şikâyet Listesi, Yeni Kayıt, İletişim Takibi ve AI Taslak</td><td>Kayıt silme ve teknik yaşam döngüsü yönetimi kapalı</td><td>Kapalı</td></tr>'
            '<tr><td><strong>Kalite</strong></td><td>Tüm analiz, liste, detay, iş akışı ve veri aktarımı ekranları</td><td>Üretici raporu, kök neden, DÖF yönetimi, FR-66 PDF ve kayıt silme</td><td>Veritabanı boş kayıt temizliği</td></tr>'
            '<tr><td><strong>Yönetici</strong></td><td>Tam erişim</td><td>Tam erişim</td><td>E-posta SMTP ayarları, çeviri sıfırlama ve kullanıcı/rol yönetimi</td></tr>'
            '</tbody></table>'
            '</div>',
            unsafe_allow_html=True,
        )

        with st.expander("İngilizce FDA kayıtlarını nasıl Türkçeye çevirebilirim?"):
            st.markdown(
                "**Şikâyet Detayı → Genel Bilgiler** sekmesinde yer alan **Orijinal Metinleri Türkçeye Çevir** butonuna basmanız yeterlidir. "
                "Çevrilen metin veritabanına kalıcı olarak kaydedilir; aynı kaydı tekrar açtığınızda beklemeden Türkçe görüntülenir."
            )

        with st.expander("İş Akışı ve Takip sekmesinde yaptığım değişiklikler nereye kaydedilir?"):
            st.markdown(
                "Açtığınız veya güncellediğiniz her iş akışı hem kaydın mevcut durumunu, önceliğini ve sorumlusunu günceller "
                "hem de **İşlem Geçmişi (Audit Log)** sekmesine tarih, saat ve işlemi yapan personel bilgisiyle otomatik olarak işlenir."
            )

        with st.expander("E-posta aktarımında kişisel maillerim sisteme düşer mi?"):
            st.markdown(
                "Hayır. IMAP alımı yalnızca konu başlığında belirlediğiniz etiket (varsayılan: `[SIKAYET]`) geçen e-postaları şikâyet kaydına dönüştürür; "
                "diğer e-postalarınız okunmadan atlanır ve değiştirilmez."
            )

        with st.expander("AI Asistanı yanıt vermezse veya kota dolarsa ne olur?"):
            st.markdown(
                "Bulut AI (Gemini / Groq) yoğunluk veya anahtar hatası verirse sistem otomatik olarak sıradaki açık modele geçer; "
                "hiçbir bulut modeli erişilemezse **Yerleşik Kalite360 Analitik & NLP Motoru** devreye girerek canlı veritabanı üzerinden yanıt üretmeye devam eder."
            )