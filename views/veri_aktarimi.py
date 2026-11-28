import base64
import io
from datetime import date, datetime
from html import escape
import streamlit as st
import pandas as pd
from db import db, CATEGORIES, create_complaint, record_last_update
from services.fetch_fda import fetch_dynamic_fda
from services.email_ingest import (
    settings as imap_settings,
    save_settings as save_imap_settings,
    poll_inbox,
    auto_detect_imap_host,
    describe_mail_provider,
)
from services.ai_service import analyze_complaint_text
from utils import notify_new_complaint
from model_registry import get_model_numbers, add_model, set_model_numbers, remove_model


def get_saved_model_numbers():
    return get_model_numbers()


def add_model_to_saved_list(new_model: str):
    return add_model(new_model)


def _svg_uri(svg_xml: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg_xml.encode("utf-8")).decode("ascii")


def render(user):
    excel_svg = _svg_uri(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none'>"
        "<rect x='3' y='3' width='18' height='18' rx='3.5' fill='#16a34a'/>"
        "<path d='M8.5 8.2 15.5 15.8M15.5 8.2 8.5 15.8' stroke='#ffffff' stroke-width='2.3' stroke-linecap='round'/></svg>"
    )

    st.markdown(f"""<style>
        [data-testid="stAppViewContainer"]:has(.va-page-root) {{
            background:
                radial-gradient(ellipse 68% 48% at 88% 4%, rgba(203, 224, 252, 0.52) 0%, rgba(230, 241, 254, 0.22) 52%, transparent 78%),
                radial-gradient(ellipse 55% 45% at 96% 92%, rgba(214, 231, 253, 0.40) 0%, transparent 70%),
                linear-gradient(180deg, #f4f8fe 0%, #eff5fd 100%) !important;
        }}
        [data-testid="stAppViewContainer"]:has(.va-page-root) [data-testid="stHeaderActionElements"] {{
            display: none !important;
        }}

        /* Şikâyet Listesi İle Birebir Uyumlu Üst Başlık */
        .va-page-header {{
            display: flex; align-items: center; gap: 15px;
            margin: 0 0 16px 0; padding: 2px 0 4px 0;
        }}
        .va-header-badge {{
            width: 52px; height: 52px; flex: 0 0 52px;
            border-radius: 14px;
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
            box-shadow: 0 8px 20px rgba(37, 99, 235, 0.24), inset 0 1px 1px rgba(255, 255, 255, 0.28);
            display: flex; align-items: center; justify-content: center; color: #ffffff;
        }}
        .va-header-badge svg {{ width: 27px; height: 27px; }}
        .va-header-title {{
            font-size: 1.9rem !important; font-weight: 800 !important;
            color: #0b2447 !important; letter-spacing: -0.55px !important;
            line-height: 1.12 !important; margin: 0 !important; padding: 0 !important;
        }}
        .va-header-sub {{
            font-size: 0.92rem !important; font-weight: 500 !important;
            color: #5a7194 !important; margin: 3px 0 0 0 !important;
        }}

        /* Üst 4'lü Kanal Seçim Kartı */
        .st-key-va_nav_card {{
            background: #ffffff !important;
            border: 1px solid #dbe7f7 !important;
            border-radius: 18px !important;
            padding: 16px 20px 14px 20px !important;
            box-shadow: 0 10px 28px rgba(15, 52, 108, 0.05) !important;
            margin-bottom: 16px !important;
        }}
        .va-nav-lbl {{
            font-size: 0.78rem; font-weight: 700; color: #5a7194;
            text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 10px;
        }}
        .st-key-va_nav_card button {{
            border-radius: 13px !important;
            min-height: 64px !important;
            padding: 10px 14px !important;
            text-align: left !important;
            justify-content: flex-start !important;
            transition: all 0.16s ease !important;
        }}
        .st-key-va_nav_card button[kind="secondary"] {{
            background: #f8fbff !important;
            border: 1px solid #dde7f5 !important;
            color: #2c4566 !important;
            box-shadow: none !important;
        }}
        .st-key-va_nav_card button[kind="secondary"]:hover {{
            background: #eef5fe !important;
            border-color: #9ec5f8 !important;
        }}
        .st-key-va_nav_card button[kind="primary"] {{
            background: linear-gradient(135deg, #e8f2fe 0%, #f2f7ff 100%) !important;
            border: 1.5px solid #3b82f6 !important;
            color: #0f3263 !important;
            box-shadow: 0 5px 15px rgba(37, 99, 235, 0.11) !important;
        }}
        .st-key-va_nav_card button p {{
            font-size: 0.83rem !important;
            line-height: 1.35 !important;
            margin: 0 !important;
            color: inherit !important;
        }}

        /* Ana İçerik Beyaz Kartları */
        .st-key-va_main_card, .st-key-va_sub_card {{
            background: #ffffff !important;
            border: 1px solid #dbe7f7 !important;
            border-radius: 18px !important;
            padding: 22px 24px 20px 24px !important;
            box-shadow: 0 10px 28px rgba(15, 52, 108, 0.055) !important;
            margin-bottom: 16px !important;
            overflow: visible !important;
        }}
        .va-sec-hdr {{
            display: flex; align-items: flex-start; gap: 13px; margin-bottom: 14px;
        }}
        .va-sec-ic {{
            width: 40px; height: 40px; flex: 0 0 40px; border-radius: 11px;
            background: #e8f2fe; color: #2563eb; border: 1px solid #cfe1f8;
            display: inline-flex; align-items: center; justify-content: center;
        }}
        .va-sec-ic svg {{ width: 20px; height: 20px; }}
        .va-sec-title {{ font-size: 1.08rem; font-weight: 800; color: #0b2447; margin: 0; line-height: 1.25; }}
        .va-sec-sub {{ font-size: 0.84rem; color: #5a7194; margin: 3px 0 0 0; line-height: 1.45; }}

        .va-form-group-lbl {{
            font-size: 0.78rem; font-weight: 800; color: #2563eb;
            text-transform: uppercase; letter-spacing: 0.04em;
            margin: 8px 0 8px 0; padding-bottom: 4px; border-bottom: 1px solid #ebf1fa;
        }}

        /* Girdi ve Tablo Stilleri */
        [data-testid="stAppViewContainer"]:has(.va-page-root) [data-testid="stTextInput"] [data-baseweb="input"],
        [data-testid="stAppViewContainer"]:has(.va-page-root) [data-testid="stSelectbox"] [data-baseweb="select"] > div,
        [data-testid="stAppViewContainer"]:has(.va-page-root) [data-testid="stDateInput"] [data-baseweb="input"],
        [data-testid="stAppViewContainer"]:has(.va-page-root) [data-testid="stTextArea"] textarea {{
            background-color: #f3f7fd !important;
            border: 1px solid #dce6f5 !important;
            border-radius: 10px !important;
            box-shadow: none !important;
        }}
        [data-testid="stAppViewContainer"]:has(.va-page-root) [data-testid="stForm"] {{
            border: 0 !important; padding: 0 !important; background: transparent !important; box-shadow: none !important;
        }}
        [data-testid="stAppViewContainer"]:has(.va-page-root) [data-testid="stDataFrame"] {{
            --gdg-bg-header: #e8f1fd !important;
            --gdg-text-header: #0d264a !important;
            --gdg-bg-cell: #ffffff !important;
            --gdg-border-color: #e7eff9 !important;
            border: 1px solid #dfeaf8 !important;
            border-radius: 12px !important;
            overflow: hidden !important;
        }}

        /* Yeşil Çerçeveli Excel Şablon İndirme Butonu */
        .st-key-va_excel_tpl_wrap [data-testid="stDownloadButton"] button {{
            border: 1.5px solid #22a05b !important;
            background: #f6fef9 !important;
            color: #137940 !important;
            border-radius: 10px !important;
            min-height: 42px !important;
            font-weight: 700 !important;
        }}
        .st-key-va_excel_tpl_wrap [data-testid="stDownloadButton"] button p {{
            color: #137940 !important;
            font-weight: 700 !important;
            display: inline-flex !important; align-items: center !important; gap: 8px !important;
        }}
        .st-key-va_excel_tpl_wrap [data-testid="stDownloadButton"] button p::before {{
            content: ""; display: inline-block; width: 18px; height: 18px;
            background-image: url("{excel_svg}"); background-size: contain; background-repeat: no-repeat;
        }}

        /* E-posta (i) İpucu Kutusu */
        .mail-info-wrap {{ position: relative; display: inline-flex; align-items: center; z-index: 999; margin-left: 7px; vertical-align: middle; }}
        .mail-info-badge {{
            width: 22px; height: 22px; border-radius: 50%;
            background: rgba(37, 99, 235, 0.14); border: 1.5px solid rgba(37, 99, 235, 0.45);
            color: #1d4ed8; font-size: 13px; font-weight: 800; font-family: Georgia, serif;
            display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
        }}
        .mail-info-wrap:hover .mail-info-badge {{ background: #2563eb; color: #ffffff; border-color: #1d4ed8; }}
        .mail-info-tooltip {{
            visibility: hidden; opacity: 0; width: min(440px, 84vw);
            background: #0f172a; color: #f8fafc; text-align: left;
            border-radius: 12px; padding: 14px 16px;
            position: absolute; top: 30px; left: 0; z-index: 99999;
            font-size: 12.5px; line-height: 1.55;
            box-shadow: 0 16px 36px rgba(15, 23, 42, 0.35);
            border: 1px solid rgba(148, 163, 184, 0.3); pointer-events: none;
        }}
        .mail-info-tooltip strong.tip-heading {{ color: #38bdf8; display: block; font-size: 13.5px; margin-bottom: 6px; }}
        .mail-info-tooltip ol {{ margin: 6px 0 4px 18px; padding: 0; }}
        .mail-info-tooltip li {{ margin-bottom: 5px; }}
        .mail-info-wrap:hover .mail-info-tooltip {{ visibility: visible; opacity: 1; }}
    </style>""", unsafe_allow_html=True)

    # Üst Sayfa Başlığı
    st.markdown(
        '<div class="va-page-root va-page-header">'
        '<div class="va-header-badge">'
        '<svg width="27" height="27" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
        '<polyline points="17 8 12 3 7 8"/>'
        '<line x1="12" y1="3" x2="12" y2="15"/>'
        '</svg></div>'
        '<div><h1 class="va-header-title">Veri Aktarımı</h1>'
        '<p class="va-header-sub">Yeni şikâyet kaydı oluşturun veya Excel, E-posta ve FDA MAUDE kanallarından tek tıkla veri aktarın</p></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    # 4 Kanallı Görsel Seçim Barı (İlk Kez Kullananlar Tüm Kanalları Tek Bakışta Görür)
    if "veri_aktarim_turu_select" not in st.session_state:
        st.session_state["veri_aktarim_turu_select"] = "Manuel ve Şikayet Metni Analizi"
    aktarim_turu = st.session_state["veri_aktarim_turu_select"]

    channels = [
        ("Manuel ve Şikayet Metni Analizi", "**Manuel Şikâyet Kaydı**  \nForm doldurun veya metin yapıştırın"),
        ("Excel İle Veri Aktarımı", "**Excel / CSV Aktarımı**  \nTablo dosyasıyla toplu yükleyin"),
        ("E posta Aktarımı", "**E-posta Senkronizasyonu**  \nGelen kutusundan şikâyet çekin"),
        ("Veritabanı Aktarımı ve Güncelleme", "**FDA MAUDE Veritabanı**  \nUluslararası vaka verisi çekin"),
    ]
    with st.container(key="va_nav_card"):
        st.markdown('<div class="va-nav-lbl">1. Aktarım Yöntemini Seçin</div>', unsafe_allow_html=True)
        ch_cols = st.columns(4)
        for col_ui, (ch_val, ch_lbl) in zip(ch_cols, channels):
            if col_ui.button(
                ch_lbl,
                key=f"btn_va_ch_{ch_val[:8]}",
                type="primary" if aktarim_turu == ch_val else "secondary",
                use_container_width=True,
            ):
                st.session_state["veri_aktarim_turu_select"] = ch_val
                st.rerun()

    # =========================================================================
    # 1. EXCEL İLE VERİ AKTARIMI
    # =========================================================================
    if aktarim_turu == "Excel İle Veri Aktarımı":
        with st.container(key="va_main_card"):
            ic_xls = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><path d="m9 13 6 5M15 13l-6 5"/></svg>'
            st.markdown(
                f'<div class="va-sec-hdr"><span class="va-sec-ic">{ic_xls}</span>'
                '<div><div class="va-sec-title">Excel veya CSV Dosyasından Toplu Şikâyet Aktarımı'
                '<span class="mail-info-wrap"><span class="mail-info-badge">i</span>'
                '<span class="mail-info-tooltip"><strong class="tip-heading">Adım Adım Excel Aktarım Rehberi</strong>'
                '<ol><li><b>Adım 1:</b> Sağdaki yeşil butondan örnek Excel şablonunu indirin.</li>'
                '<li><b>Adım 2:</b> Dosyanızı yükleme alanına sürükleyip bırakın (en az <b>Müşteri/Firma</b> ve <b>Açıklama</b> sütunları yeterlidir).</li>'
                '<li><b>Adım 3:</b> Önizlemeyi kontrol edip <b>Veritabanına Aktar</b> butonuna basın; NLP öncelik skorları otomatik hesaplanır.</li></ol>'
                '</span></span></div>'
                '<p class="va-sec-sub">Elinizdeki şikâyet listesini tek seferde veritabanına aktarabilirsiniz; NLP öncelik skorları otomatik hesaplanır.</p></div></div>',
                unsafe_allow_html=True,
            )

            template = pd.DataFrame([{
                "Müşteri/Firma": "Örnek Hastane / Klinik", "İlgili Kişi": "Ayşe Yılmaz", "Telefon": "05551234567",
                "E-posta": "ayse@ornek.com", "Ürün": "MR8-AF02", "Sipariş No": "SO-2026-1234",
                "Kategori": "Ürün Kalitesi", "Öncelik": "Orta", "Açıklama": "Operasyon öncesi kontrolde rulman ses yapıyor.",
                "Talep": "Teknik servis incelemesi", "Sorumlu": "kalite", "Acil Geri Dönüş": "Hayır", "Kayıt Tarihi": "2026-09-15"
            }])

            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine="openpyxl") as writer:
                template.to_excel(writer, index=False, sheet_name="Sikayetler")

            top_dl1, top_dl2 = st.columns([2.6, 1.2])
            with top_dl1:
                st.caption("Dosyanızda en az **Müşteri/Firma** ve **Açıklama** sütunlarının bulunması yeterlidir; diğer sütunlar isteğe bağlıdır.")
            with top_dl2:
                with st.container(key="va_excel_tpl_wrap"):
                    st.download_button(
                        "Örnek Excel Şablonunu İndir",
                        buf.getvalue(),
                        file_name="kalite360_sikayet_sablonu.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                    )

            upload = st.file_uploader("Excel (.xlsx, .xls) veya CSV dosyanızı buraya bırakın", type=["xlsx", "xls", "csv"], key="complaint_upload")
            if upload:
                try:
                    imported_df = pd.read_csv(upload) if upload.name.lower().endswith(".csv") else pd.read_excel(upload)
                    st.markdown(f'<div class="va-form-group-lbl">Dosya Önizlemesi ({len(imported_df)} Satır Algılandı · İlk 10 Satır)</div>', unsafe_allow_html=True)
                    st.dataframe(imported_df.head(10), use_container_width=True, hide_index=True)

                    norm_cols = {str(c).strip().lower(): c for c in imported_df.columns}

                    def _pick_col(*aliases):
                        for a in aliases:
                            if a.lower() in norm_cols:
                                return norm_cols[a.lower()]
                        return None

                    col_cust = _pick_col("müşteri/firma", "müşteri", "musteri/firma", "musteri", "firma", "customer")
                    col_desc = _pick_col("açıklama", "aciklama", "müşteri şikâyeti", "müşteri şikayeti", "şikâyet", "sikayet", "description")
                    col_prod = _pick_col("ürün", "urun", "product", "model", "ürün modeli")
                    col_cont = _pick_col("ilgili kişi", "ilgili kisi", "iletişim kişisi", "contact")
                    col_phone = _pick_col("telefon", "phone", "tel")
                    col_mail = _pick_col("e-posta", "eposta", "email", "mail")
                    col_ord = _pick_col("sipariş no", "siparis no", "mdr no", "sipariş/mdr no", "order_no", "order")
                    col_cat = _pick_col("kategori", "sınıf", "sinif", "category")
                    col_prio = _pick_col("öncelik", "oncelik", "priority")
                    col_req = _pick_col("talep", "requested")
                    col_own = _pick_col("sorumlu", "owner")
                    col_urg = _pick_col("acil geri dönüş", "acil geri donus", "acil", "urgent")
                    col_dt = _pick_col("kayıt tarihi", "kayit tarihi", "tarih", "created_at")
                    col_sol = _pick_col("üretilen çözüm", "uretilen cozum", "çözüm", "action_plan")

                    if not col_cust or not col_desc:
                        st.error("Yüklenen dosyada en az 'Müşteri/Firma' ve 'Açıklama' sütunları bulunmalıdır. Lütfen sağ üstteki örnek şablonu kontrol edin.")
                    else:
                        skip_dup = st.checkbox("Sistemde aynı Sipariş / MDR numarasına sahip mükerrer kayıtları otomatik atla", value=True, key="chk_excel_skip_dup")
                        if st.button(f"Veritabanına Aktar ({len(imported_df)} Satır)", type="primary", key="btn_commit_excel_import"):
                            added_cnt, skipped_cnt = 0, 0
                            with db() as conn:
                                existing_orders = {
                                    str(r[0]).strip()
                                    for r in conn.execute("SELECT order_no FROM complaints WHERE order_no IS NOT NULL AND TRIM(order_no) != '' AND order_no != '-'").fetchall()
                                }

                            for _, row in imported_df.iterrows():
                                cust_v = str(row.get(col_cust) or "").strip() if pd.notna(row.get(col_cust)) else ""
                                desc_v = str(row.get(col_desc) or "").strip() if pd.notna(row.get(col_desc)) else ""
                                if not cust_v or not desc_v or cust_v.lower() == "nan" or desc_v.lower() == "nan":
                                    skipped_cnt += 1
                                    continue

                                def _val(col_ref, default_v=""):
                                    if not col_ref or pd.isna(row.get(col_ref)):
                                        return default_v
                                    s = str(row.get(col_ref)).strip()
                                    return default_v if s.lower() == "nan" else s

                                ord_v = _val(col_ord, "")
                                if skip_dup and ord_v and ord_v != "-" and ord_v in existing_orders:
                                    skipped_cnt += 1
                                    continue

                                prod_v = _val(col_prod, "Belirtilmemiş")
                                cat_v = _val(col_cat, "Ürün Kalitesi")
                                if cat_v not in CATEGORIES:
                                    cat_v = "Diğer" if cat_v else "Ürün Kalitesi"
                                prio_v = _val(col_prio, "Orta")
                                if prio_v not in ("Düşük", "Orta", "Yüksek", "Kritik"):
                                    prio_v = "Orta"
                                urg_raw = _val(col_urg, "Hayır").lower()
                                urg_bool = urg_raw in ("evet", "1", "true", "yes", "acil")

                                cid = create_complaint(
                                    customer=cust_v,
                                    contact=_val(col_cont, ""),
                                    phone=_val(col_phone, ""),
                                    email=_val(col_mail, ""),
                                    product=prod_v,
                                    order=ord_v,
                                    category=cat_v,
                                    priority=prio_v,
                                    description=desc_v,
                                    requested=_val(col_req, ""),
                                    owner=_val(col_own, "kalite") or "kalite",
                                    user=user["username"],
                                    urgent=urg_bool,
                                )

                                dt_raw = _val(col_dt, "")
                                sol_raw = _val(col_sol, "")
                                if dt_raw or sol_raw:
                                    parsed_dt = pd.to_datetime(dt_raw, errors="coerce") if dt_raw else pd.NaT
                                    dt_iso = parsed_dt.isoformat(timespec="seconds") if pd.notna(parsed_dt) else datetime.now().isoformat(timespec="seconds")
                                    with db() as conn:
                                        if sol_raw:
                                            conn.execute("UPDATE complaints SET created_at=?, updated_at=?, action_plan=? WHERE id=?", (dt_iso, dt_iso, sol_raw, cid))
                                        elif pd.notna(parsed_dt):
                                            conn.execute("UPDATE complaints SET created_at=?, updated_at=? WHERE id=?", (dt_iso, dt_iso, cid))

                                if ord_v and ord_v != "-":
                                    existing_orders.add(ord_v)
                                added_cnt += 1

                            if added_cnt > 0:
                                record_last_update(f"Excel veri aktarımı (+{added_cnt} yeni kayıt)")
                                st.success(f"Aktarım tamamlandı! Toplam **{added_cnt}** yeni şikâyet veritabanına eklendi" + (f" ({skipped_cnt} mükerrer/eksik satır atlandı)." if skipped_cnt else "."))
                            else:
                                st.info(f"Yeni eklenecek kayıt bulunamadı ({skipped_cnt} satır mükerrer veya eksik alan nedeniyle atlandı).")
                except Exception as exc:
                    st.error(f"Dosya okunamadı: {exc}")

    # =========================================================================
    # 2. MANUEL VE ŞİKÂYET METNİ ANALİZİ
    # =========================================================================
    elif aktarim_turu == "Manuel ve Şikayet Metni Analizi":
        with st.container(key="va_main_card"):
            ic_pen = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>'
            st.markdown(
                f'<div class="va-sec-hdr"><span class="va-sec-ic">{ic_pen}</span>'
                '<div><div class="va-sec-title">Yeni Şikâyet Kaydı Oluşturma'
                '<span class="mail-info-wrap"><span class="mail-info-badge">i</span>'
                '<span class="mail-info-tooltip"><strong class="tip-heading">Manuel Kayıt ve Metin Analizi Rehberi</strong>'
                '• Yanında <b>*</b> işareti bulunan <b>Müşteri</b>, <b>Ürün</b> ve <b>Açıklama</b> alanlarının doldurulması yeterlidir.<br>'
                '• Dilerseniz gelen e-posta veya servis notunu yapıştırarak alanları otomatik çıkartabilirsiniz.<br>'
                '• Kayıt kaydedildiğinde öncelik derecesi NLP motoru tarafından otomatik kalibre edilir.'
                '</span></span></div>'
                '<p class="va-sec-sub">Form alanlarını doğrudan doldurabilir veya elinizdeki şikâyet e-postasını/metnini yapıştırarak alanları otomatik çıkartabilirsiniz.</p></div></div>',
                unsafe_allow_html=True,
            )

            mode = st.radio(
                "Giriş Yöntemi",
                ["Formu kendim dolduracağım", "E-posta / şikâyet metnini yapıştır"],
                horizontal=True,
                label_visibility="collapsed",
                key="new_complaint_mode_radio",
            )

            if mode == "E-posta / şikâyet metnini yapıştır":
                raw = st.text_area(
                    "Şikâyet Metnini Yapıştırın",
                    height=150,
                    placeholder="Müşteriden gelen e-postayı, servis notunu veya telefon görüşmesi özetini buraya yapıştırın...",
                    key="new_complaint_raw_text",
                )
                if st.button("Metni Analiz Et ve Formu Doldur", type="primary", key="btn_parse_text"):
                    if raw.strip():
                        try:
                            st.session_state.ai_draft = analyze_complaint_text(raw)
                            st.session_state.ai_raw = raw
                            st.success("Metin analiz edildi; aşağıdaki taslak alanları kontrol edip kaydedebilirsiniz.")
                        except Exception as e:
                            st.error(f"Hata: {e}")

                draft = st.session_state.get("ai_draft")
                if draft:
                    with st.form("ai_draft_form"):
                        st.markdown('<div class="va-form-group-lbl">1. Müşteri ve İletişim Bilgileri</div>', unsafe_allow_html=True)
                        a, b = st.columns(2)
                        customer = a.text_input("Müşteri / Kurum *", draft.get("customer", ""))
                        contact = b.text_input("İletişim Kişisi", draft.get("contact", ""))
                        c, d_col = st.columns(2)
                        phone = c.text_input("Telefon", draft.get("phone", ""))
                        email = d_col.text_input("E-posta", draft.get("email", ""))

                        st.markdown('<div class="va-form-group-lbl">2. Ürün ve Şikâyet Detayı</div>', unsafe_allow_html=True)
                        e, f_col = st.columns(2)
                        product = e.text_input("Ürün / Model *", draft.get("product", ""))
                        order = f_col.text_input("Sipariş / MDR No", draft.get("order", ""))
                        g, h, own_c = st.columns(3)
                        category = g.selectbox(
                            "Kategori",
                            CATEGORIES,
                            index=CATEGORIES.index(draft.get("category", "Diğer")) if draft.get("category") in CATEGORIES else 0,
                        )
                        priority = h.selectbox("Başlangıç Önceliği (NLP ile Kalibre Edilir)", ["Düşük", "Orta", "Yüksek", "Kritik"], index=1)
                        owner = own_c.text_input("Sorumlu Birim", value="kalite")
                        description = st.text_area("Şikâyet Açıklaması *", draft.get("description", ""), height=110)
                        requested = st.text_area("Müşteri Talebi / Beklenti", draft.get("requested", ""), height=75)
                        urgent = st.checkbox("Acil müşteri geri dönüşü gerekli", draft.get("urgent", False))
                        save = st.form_submit_button("Şikâyeti Kaydet ve Detayını Aç", type="primary")
                    if save:
                        if not customer.strip() or not product.strip() or not description.strip():
                            st.error("Lütfen Müşteri, Ürün ve Açıklama alanlarını doldurun.")
                        else:
                            cid = create_complaint(
                                customer, contact, phone, email, product, order,
                                category, priority, description, requested, owner,
                                user["username"], urgent,
                            )
                            notify_new_complaint(cid)
                            st.session_state.detail_id = cid
                            st.session_state.pending_page = "Şikâyet Detayı"
                            st.rerun()
            else:
                with st.form("new", clear_on_submit=True):
                    st.markdown('<div class="va-form-group-lbl">1. Müşteri ve İletişim Bilgileri</div>', unsafe_allow_html=True)
                    a, b = st.columns(2)
                    customer = a.text_input("Müşteri / Kurum *", placeholder="Örn: Ankara Şehir Hastanesi")
                    contact = b.text_input("İletişim Kişisi", placeholder="Örn: Dr. Mehmet Kaya")
                    c, d_col = st.columns(2)
                    phone = c.text_input("Telefon", placeholder="05XX XXX XX XX")
                    email = d_col.text_input("E-posta", placeholder="iletisim@kurum.com")

                    st.markdown('<div class="va-form-group-lbl">2. Ürün ve Şikâyet Detayı</div>', unsafe_allow_html=True)
                    e, f_col = st.columns(2)
                    product = e.text_input("Ürün / Model *", placeholder="Örn: Midas Rex MR8-AF02")
                    order = f_col.text_input("Sipariş / MDR / Lot No", placeholder="İsteğe bağlı")
                    g, h, own_c = st.columns(3)
                    category = g.selectbox("Kategori", CATEGORIES)
                    priority = h.selectbox("Öncelik", ["Düşük", "Orta", "Yüksek", "Kritik"], index=1)
                    owner = own_c.text_input("Sorumlu Birim", value="kalite")
                    description = st.text_area("Şikâyet Açıklaması *", height=115, placeholder="Yaşanan arızayı, klinik durumu veya müşteri geri bildirimini detaylıca yazın...")
                    requested = st.text_area("Talep / İlk Not", height=70, placeholder="Örn: Teknik servis incelemesi ve değişim talebi")
                    urgent = st.checkbox("Acil müşteri geri dönüşü gerekli")
                    if st.form_submit_button("Şikâyeti Kaydet ve Detayını Aç", type="primary"):
                        if not customer.strip() or not product.strip() or not description.strip():
                            st.error("Lütfen zorunlu (*) alanları doldurun.")
                        else:
                            cid = create_complaint(
                                customer, contact, phone, email, product, order,
                                category, priority, description, requested, owner,
                                user["username"], urgent,
                            )
                            notify_new_complaint(cid)
                            st.session_state.detail_id = cid
                            st.session_state.pending_page = "Şikâyet Detayı"
                            st.rerun()

    # =========================================================================
    # 3. E-POSTA AKTARIMI
    # =========================================================================
    elif aktarim_turu == "E posta Aktarımı":
        im = imap_settings()
        current_email = im.get("username", "")
        provider_badge = describe_mail_provider(current_email) if current_email else "E-posta girildiğinde sunucu otomatik algılanır"
        with st.container(key="va_main_card"):
            ic_mail = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>'
            hdr_left, hdr_right = st.columns([3.5, 1.3])
            with hdr_left:
                st.markdown(
                    f'<div class="va-sec-hdr"><span class="va-sec-ic">{ic_mail}</span>'
                    '<div><div class="va-sec-title">Gelen Şikâyet E-postalarını Bağlama'
                    '<span class="mail-info-wrap"><span class="mail-info-badge">i</span>'
                    f'<span class="mail-info-tooltip"><strong class="tip-heading">E-posta Hesabı Nasıl Bağlanır?</strong>'
                    f'Sunucu, port ve klasör ayarları adresinizden <b>otomatik algılanır</b> ({escape(provider_badge)}).<ol>'
                    '<li><b>Gmail:</b> Google Hesabı → Güvenlik → 2 Adımlı Doğrulama → <b>Uygulama Şifreleri</b> bölümünden oluşturduğunuz 16 haneli şifreyi girin.</li>'
                    '<li><b>Outlook / Kurumsal:</b> Hesap Güvenliği bölümünden 16 haneli Uygulama Parolasını girin.</li>'
                    '<li><b>Konu Etiketi:</b> Kişisel e-postalarınız korunur; yalnızca konusunda belirlediğiniz etiket (varsayılan: <code>[SIKAYET]</code>) geçen mailler aktarılır.</li>'
                    '</ol></span></span></div>'
                    '<p class="va-sec-sub">Sunucu ve port ayarları adresinizden otomatik tanımlanır; yalnızca e-posta adresinizi ve uygulama parolanızı girmeniz yeterlidir.</p></div></div>',
                    unsafe_allow_html=True,
                )
            with hdr_right:
                with st.popover("Mail Bağlama Adımları", use_container_width=True):
                    st.markdown("#### Adım Adım E-posta Bağlama Rehberi")
                    st.markdown(
                        "1. **E-posta Adresinizi Yazın:** Gmail, Outlook, Yandex veya kurumsal adresinizi girin; sunucu otomatik algılanır.\n"
                        "2. **16 Haneli Uygulama Parolası Alın:** Normal e-posta şifreniz yerine güvenlik gereği **Uygulama Şifresi** kullanılır.\n"
                        "3. **Konu Etiketi (`[SIKAYET]`):** Yalnızca konusunda `[SIKAYET]` geçen mailler şikâyet kaydına dönüştürülür.\n"
                        "4. **Kaydet ve Kontrol Et:** Ayarları kaydettikten sonra **Şimdi Gelen Şikâyetleri Kontrol Et** butonuna basın."
                    )

            with st.form("imap_settings_form"):
                c_mail1, c_mail2, c_mail3 = st.columns([1.3, 1.2, 0.9])
                with c_mail1:
                    im_user = st.text_input(
                        "Bağlanacak E-posta Adresi *",
                        value=current_email,
                        placeholder="ornek@gmail.com",
                    )
                with c_mail2:
                    im_pass = st.text_input(
                        "Uygulama Parolası (16 Haneli) *",
                        value=im.get("password", ""),
                        type="password",
                        placeholder="Uygulama şifreniz",
                    )
                with c_mail3:
                    im_tag = st.text_input(
                        "Konu Etiketi Filtresi",
                        value=im.get("subject_tag", "[SIKAYET]") or "[SIKAYET]",
                        placeholder="[SIKAYET]",
                    )

                im_save = st.form_submit_button("E-posta Bağlantısını Kaydet", type="secondary")

            if im_save:
                clean_email = im_user.strip()
                if not clean_email or "@" not in clean_email:
                    st.error("Lütfen geçerli bir e-posta adresi girin.")
                else:
                    resolved_host = auto_detect_imap_host(clean_email, im.get("host", ""))
                    save_imap_settings({
                        "IMAP_HOST": resolved_host,
                        "IMAP_PORT": "993",
                        "IMAP_USER": clean_email,
                        "IMAP_PASSWORD": im_pass,
                        "IMAP_FOLDER": "INBOX",
                        "IMAP_SUBJECT_TAG": im_tag.strip() or "[SIKAYET]",
                        "IMAP_SENDER_ALLOWLIST": "",
                    })
                    st.success(f"E-posta bağlantısı kaydedildi ({describe_mail_provider(clean_email)} otomatik yapılandırıldı).")
                    st.rerun()

            if st.button("Şimdi Gelen Şikâyetleri Kontrol Et", type="primary", key="btn_check_imap"):
                with st.spinner("Gelen kutusu kontrol ediliyor..."):
                    result = poll_inbox(user["username"])
                clean_msg = str(result.get("message", "İşlem tamamlanamadı."))
                (st.success if result.get("ok") else st.error)(clean_msg)
                if result.get("imported", 0):
                    st.rerun()

    # =========================================================================
    # 4. VERİTABANI AKTARIMI VE GÜNCELLEME (FDA MAUDE)
    # =========================================================================
    elif aktarim_turu == "Veritabanı Aktarımı ve Güncelleme":
        if st.session_state.get("fda_sync_msg"):
            msg_type, msg_text = st.session_state.pop("fda_sync_msg")
            (st.success if msg_type == "success" else st.info)(msg_text)

        saved_models = get_saved_model_numbers()

        with st.container(key="va_main_card"):
            ic_db = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/><path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3"/></svg>'
            models_txt = ", ".join(saved_models) if saved_models else "Henüz tanımlı model yok"
            st.markdown(
                f'<div class="va-sec-hdr"><span class="va-sec-ic">{ic_db}</span>'
                '<div><div class="va-sec-title">Kayıtlı Modelleri Tek Tıkla FDA MAUDE Üzerinden Güncelle'
                '<span class="mail-info-wrap"><span class="mail-info-badge">i</span>'
                f'<span class="mail-info-tooltip"><strong class="tip-heading">FDA MAUDE Otomatik Senkronizasyon</strong>'
                f'<b>Takip Edilen Modeller:</b> {escape(models_txt)}<br><br>'
                '• Mevcut MDR numarasına sahip kayıtlar otomatik korunur, yalnızca yeni uluslararası vaka bildirimleri eklenir.<br>'
                '• Aşağıdaki açılır panelden takip edilen model listesini dilediğiniz zaman düzenleyebilirsiniz.'
                '</span></span></div>'
                '<p class="va-sec-sub">Takip ettiğiniz ürün modellerine ait yeni uluslararası vaka bildirimlerini mükerrer kayıt oluşturmadan indirir.</p></div></div>',
                unsafe_allow_html=True,
            )

            q_col1, q_col2 = st.columns([2.1, 1.0])
            with q_col1:
                batch_limit = st.select_slider(
                    "Model başına taranacak maksimum kayıt sayısı",
                    options=[50, 100, 250, 500, 1000, 2500, 5000],
                    value=500,
                    key="batch_fda_limit",
                )
            with q_col2:
                st.write("")
                btn_batch_sync = st.button("Kayıtlı Tüm Modelleri Güncelle", type="primary", use_container_width=True)

            with st.expander("Takip Edilen Model Numaralarını Ekle / Düzenle / Kaldır"):
                st.markdown("**1. Model Numarası Listesini Düzenle (Virgülle ayırın):**")
                new_models_str = st.text_input("Model Numaraları", value=", ".join(saved_models), key="input_saved_models")
                if st.button("Model Listesini Kaydet", key="btn_save_models"):
                    try:
                        updated = set_model_numbers(new_models_str.split(","))
                        st.success(f"Model listesi güncellendi: {', '.join(updated)}")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

                st.divider()
                st.markdown("**2. Bir Modeli Takip Listesinden Kaldır:**")
                if saved_models:
                    selected_to_remove = st.selectbox("Kaldırılacak Model", saved_models, key="select_model_remove")
                    remove_existing_data = st.checkbox(
                        "Bu modele ait geçmiş şikâyet kayıtlarını da kalıcı olarak sil (geri alınamaz)",
                        value=False,
                    )
                    if st.button("Seçilen Modeli Listeden Kaldır", type="secondary"):
                        deleted_count = remove_model(selected_to_remove, delete_complaints=remove_existing_data)
                        st.session_state["fda_sync_msg"] = (
                            "success",
                            f"'{selected_to_remove}' takip listesinden kaldırıldı. "
                            + (f"Ayrıca {deleted_count} ilgili şikâyet kaydı silindi." if remove_existing_data else "Mevcut şikâyet kayıtları korundu."),
                        )
                        st.rerun()
                else:
                    st.info("Listede kaldırılacak model numarası bulunmuyor.")

            if btn_batch_sync:
                if not saved_models:
                    st.warning("Lütfen önce en az bir Model Numarası ekleyin.")
                else:
                    total_added, total_skipped, details = 0, 0, []
                    progress_bar = st.progress(0, text="FDA MAUDE toplu model senkronizasyonu başlatılıyor...")
                    for idx, model_no in enumerate(saved_models):
                        progress_bar.progress(idx / len(saved_models), text=f"[{idx+1}/{len(saved_models)}] '{model_no}' taranıyor...")
                        added, skipped = fetch_dynamic_fda(
                            brand_name="",
                            model_number=model_no,
                            product_code="",
                            manufacturer="",
                            event_type="Tümü",
                            date_from=date(2020, 1, 1),
                            date_to=date.today(),
                            limit=batch_limit,
                        )
                        total_added += added
                        total_skipped += skipped
                        details.append(f"**{model_no}**: +{added} yeni ({skipped} mevcut)")
                    progress_bar.progress(1.0, text="Tüm model numaraları tarandı.")
                    summary_text = " · ".join(details)
                    if total_added > 0:
                        st.success(f"Toplu güncelleme tamamlandı! **{total_added} adet yeni şikâyet** eklendi ({summary_text}).")
                    elif total_skipped > 0:
                        st.info(f"Tüm modeller kontrol edildi; taranan **{total_skipped} kaydın tamamı zaten sistemde mevcut** ({summary_text}).")
                    else:
                        st.warning(f"Kayıtlı modeller ({', '.join(saved_models)}) için yeni kayıt bulunamadı.")

        with st.container(key="va_sub_card"):
            ic_search = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.8-3.8"/></svg>'
            st.markdown(
                f'<div class="va-sec-hdr"><span class="va-sec-ic">{ic_search}</span>'
                '<div><div class="va-sec-title">Özel Filtrelerle FDA MAUDE Arama'
                '<span class="mail-info-wrap"><span class="mail-info-badge">i</span>'
                '<span class="mail-info-tooltip"><strong class="tip-heading">Özel FDA MAUDE Sorgusu</strong>'
                'Model Numarası, Marka Adı, Ürün Kodu veya Üretici Firma alanlarından en az birini doldurarak openFDA veritabanından yeni vaka kayıtları çekebilirsiniz.'
                '</span></span></div>'
                '<p class="va-sec-sub">Farklı bir model, marka veya üretici adını manuel aratarak yeni vaka kayıtlarını indirebilirsiniz.</p></div></div>',
                unsafe_allow_html=True,
            )
            with st.form("fda_dynamic_search"):
                col1, col2 = st.columns(2)
                with col1:
                    model_number = st.text_input("Model Numarası (Model Number)", placeholder="Örn: EM800, MR8-AF02")
                    brand_name = st.text_input("Marka Adı (Brand Name)", placeholder="Örn: Midas Rex")
                    manufacturer = st.text_input("Üretici Firma (Manufacturer)", placeholder="Örn: Medtronic")
                with col2:
                    product_code = st.text_input("Ürün Kodu (Product Code)", placeholder="Örn: ERL, HAB")
                    event_type = st.selectbox("Olay Türü (Event Type)", ["Tümü", "Ölüm (Death)", "Yaralanma (Injury)", "Arıza (Malfunction)"])
                    date_col1, date_col2 = st.columns(2)
                    with date_col1:
                        date_from = st.date_input("Başlangıç Tarihi", value=date(2020, 1, 1))
                    with date_col2:
                        date_to = st.date_input("Bitiş Tarihi", value=date.today())

                limit = st.slider("Taranacak Maksimum Kayıt Sayısı", 10, 5000, 500, step=50)
                submitted = st.form_submit_button("FDA MAUDE'de Ara ve Yeni Kayıtları Aktar", type="primary")

            if submitted:
                if not model_number.strip() and not brand_name.strip() and not product_code.strip() and not manufacturer.strip():
                    st.warning("Lütfen Model Numarası, Marka Adı, Ürün Kodu veya Üretici alanlarından en az birini doldurun.")
                else:
                    with st.spinner(f"openFDA sunucularına bağlanılıyor ({limit} kayıt taranıyor)..."):
                        added, skipped = fetch_dynamic_fda(
                            brand_name=brand_name.strip(),
                            model_number=model_number.strip(),
                            product_code=product_code.strip(),
                            manufacturer=manufacturer.strip(),
                            event_type=event_type,
                            date_from=date_from,
                            date_to=date.today() if not date_to else date_to,
                            limit=limit,
                        )
                    auto_added_info = ""
                    if (added > 0 or skipped > 0) and model_number.strip():
                        if add_model_to_saved_list(model_number.strip()):
                            auto_added_info = f" '{model_number.strip().upper()}' takip edilen modeller listesine de eklendi."
                    if added > 0:
                        st.session_state["fda_sync_msg"] = (
                            "success",
                            f"İşlem tamamlandı! **{added} adet yeni şikâyet** veritabanına aktarıldı ({skipped} mevcut kayıt atlandı).{auto_added_info}",
                        )
                        st.rerun()
                    elif skipped > 0:
                        st.session_state["fda_sync_msg"] = (
                            "info",
                            f"Taranan **{skipped} kaydın tamamı zaten sistemde mevcut**; yeni kayıt bulunamadı.{auto_added_info}",
                        )
                        st.rerun()
                    else:
                        st.warning("Bu filtrelere uygun FDA MAUDE kaydı bulunamadı.")
