import importlib
from html import escape
import streamlit as st
import pandas as pd
import db as _db_mod
if not hasattr(_db_mod, "list_users"):
    importlib.reload(_db_mod)
from db import db, record_last_update, list_users, upsert_user
from services.ai_service import (
    ai_status,
    ensure_translation_columns,
)
from services.mail_service import (
    mail_status,
    mail_settings,
    save_mail_settings,
    auto_detect_smtp_config,
)


def render():
    ensure_translation_columns()
    current_user = st.session_state.get("user") or {}
    user_role = current_user.get("role", "")
    is_admin = (user_role == "Yönetici")
    can_maintain_db = user_role in ("Yönetici", "Kalite")

    st.markdown("""<style>
        [data-testid="stAppViewContainer"]:has(.yn-page-root) {
            background:
                radial-gradient(ellipse 68% 48% at 88% 4%, rgba(203, 224, 252, 0.52) 0%, rgba(230, 241, 254, 0.22) 52%, transparent 78%),
                radial-gradient(ellipse 55% 45% at 96% 92%, rgba(214, 231, 253, 0.40) 0%, transparent 70%),
                linear-gradient(180deg, #f4f8fe 0%, #eff5fd 100%) !important;
        }
        [data-testid="stAppViewContainer"]:has(.yn-page-root) [data-testid="stHeaderActionElements"] {
            display: none !important;
        }

        /* Şikâyet Listesi ile Birebir Uyumlu Üst Başlık */
        .yn-page-header {
            display: flex; align-items: center; gap: 15px;
            margin: 0 0 16px 0; padding: 2px 0 4px 0;
        }
        .yn-header-badge {
            width: 52px; height: 52px; flex: 0 0 52px;
            border-radius: 14px;
            background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
            box-shadow: 0 8px 20px rgba(37, 99, 235, 0.24), inset 0 1px 1px rgba(255, 255, 255, 0.28);
            display: flex; align-items: center; justify-content: center; color: #ffffff;
        }
        .yn-header-badge svg { width: 27px; height: 27px; }
        .yn-header-title {
            font-size: 1.9rem !important; font-weight: 800 !important;
            color: #0b2447 !important; letter-spacing: -0.55px !important;
            line-height: 1.12 !important; margin: 0 !important; padding: 0 !important;
        }
        .yn-header-sub {
            font-size: 0.92rem !important; font-weight: 500 !important;
            color: #5a7194 !important; margin: 3px 0 0 0 !important;
        }

        /* Servis Durum Kartları */
        .yn-status-grid {
            display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px; margin-bottom: 18px;
        }
        .yn-status-card {
            background: #ffffff; border: 1px solid #dbe7f7;
            border-radius: 16px; padding: 16px 18px;
            box-shadow: 0 8px 24px rgba(15, 52, 108, 0.05);
            display: flex; align-items: flex-start; gap: 13px;
        }
        .yn-st-ic {
            width: 42px; height: 42px; flex: 0 0 42px; border-radius: 12px;
            display: inline-flex; align-items: center; justify-content: center;
        }
        .yn-st-ic svg { width: 21px; height: 21px; }
        .yn-st-ic.ok { background: #e8f7ef; color: #167c4c; }
        .yn-st-ic.opt { background: #e8f2fe; color: #2563eb; }
        .yn-st-ic.warn { background: #fef5e6; color: #b77418; }
        .yn-st-lbl { font-size: 0.74rem; font-weight: 700; color: #647b99; text-transform: uppercase; letter-spacing: 0.03em; }
        .yn-st-val {
            display: inline-flex; align-items: center; gap: 6px;
            font-size: 1.04rem; font-weight: 800; color: #0f294d; margin-top: 3px;
        }
        .yn-st-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
        .yn-st-dot.ok { background: #16a34a; }
        .yn-st-dot.opt { background: #3b82f6; }
        .yn-st-dot.warn { background: #f59e0b; }
        .yn-st-sub { font-size: 0.78rem; color: #5b7290; margin-top: 4px; line-height: 1.42; }

        /* Beyaz Yuvarlatılmış Bölüm Kartları */
        .st-key-yn_card_tr, .st-key-yn_card_clean, .st-key-yn_card_mail, .st-key-yn_card_users {
            background: #ffffff !important;
            border: 1px solid #dbe7f7 !important;
            border-radius: 18px !important;
            padding: 20px 22px 18px 22px !important;
            box-shadow: 0 10px 28px rgba(15, 52, 108, 0.052) !important;
            margin-bottom: 16px !important;
            overflow: visible !important;
        }
        .yn-sec-hdr {
            display: flex; align-items: flex-start; gap: 12px; margin-bottom: 14px;
        }
        .yn-sec-ic {
            width: 38px; height: 38px; flex: 0 0 38px; border-radius: 11px;
            background: #e8f2fe; color: #2563eb; border: 1px solid #cfe1f8;
            display: inline-flex; align-items: center; justify-content: center;
        }
        .yn-sec-ic svg { width: 19px; height: 19px; }
        .yn-sec-title { font-size: 1.04rem; font-weight: 800; color: #0b2447; margin: 0; line-height: 1.25; }
        .yn-sec-sub { font-size: 0.83rem; color: #5a7194; margin: 3px 0 0 0; line-height: 1.45; }

        [data-testid="stAppViewContainer"]:has(.yn-page-root) [data-testid="stTextInput"] [data-baseweb="input"],
        [data-testid="stAppViewContainer"]:has(.yn-page-root) [data-testid="stSelectbox"] [data-baseweb="select"] > div {
            background-color: #f3f7fd !important;
            border: 1px solid #dce6f5 !important;
            border-radius: 10px !important;
            min-height: 42px !important;
            box-shadow: none !important;
        }
        [data-testid="stAppViewContainer"]:has(.yn-page-root) [data-testid="stForm"] {
            border: 0 !important; padding: 0 !important; background: transparent !important; box-shadow: none !important;
        }
        .st-key-yn_card_users [data-testid="stDataFrame"] {
            --gdg-bg-header: #e8f1fd !important;
            --gdg-text-header: #0d264a !important;
            --gdg-bg-cell: #ffffff !important;
            --gdg-border-color: #e7eff9 !important;
            border: 1px solid #dfeaf8 !important;
            border-radius: 12px !important;
            overflow: hidden !important;
            margin-bottom: 14px !important;
        }

        /* Hover (i) Kurulum Rehberi */
        .mgmt-info-wrap { position:relative; display:inline-flex; align-items:center; z-index:999; margin-left:6px; vertical-align:middle; }
        .mgmt-info-icon {
            width:21px; height:21px; border-radius:50%;
            background:rgba(37,99,235,0.14); border:1.5px solid rgba(37,99,235,0.45);
            color:#1d4ed8; font-size:12.5px; font-weight:800; font-family:Georgia, serif;
            display:inline-flex; align-items:center; justify-content:center; cursor:pointer;
        }
        .mgmt-info-wrap:hover .mgmt-info-icon { background:#2563eb; color:#fff; border-color:#1d4ed8; }
        .mgmt-info-tip {
            visibility:hidden; opacity:0; width:min(420px, 84vw);
            background:#0f172a; color:#f8fafc; border-radius:12px; padding:13px 15px;
            position:absolute; top:28px; left:0; z-index:99999;
            font-size:12.5px; line-height:1.52;
            box-shadow:0 16px 36px rgba(15,23,42,0.35);
            border:1px solid rgba(148,163,184,0.3); pointer-events:none;
        }
        .mgmt-info-tip.align-right { left: auto; right: 0; }
        .mgmt-info-tip strong.h { color:#38bdf8; display:block; margin-bottom:5px; font-size:13px; }
        .mgmt-info-wrap:hover .mgmt-info-tip { visibility:visible; opacity:1; }

        @media (max-width: 980px) {
            .yn-status-grid { grid-template-columns: 1fr; }
        }
    </style>""", unsafe_allow_html=True)

    # Üst Sayfa Başlığı
    st.markdown(
        '<div class="yn-page-root yn-page-header">'
        '<div class="yn-header-badge">'
        '<svg width="27" height="27" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="3.2"/>'
        '<path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.08a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.08a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>'
        '</svg></div>'
        '<div><h1 class="yn-header-title">Yönetim</h1>'
        '<p class="yn-header-sub">Servis bağlantılarını, bildirim ayarlarını, kullanıcı yetkilerini ve veri bakımını yönetin</p></div>'
        '</div>',
        unsafe_allow_html=True,
    )

    # 1. Üst Servis Durum Kartları
    local_ai_ok, local_ai_message = ai_status()
    smtp_ok, smtp_msg = mail_status()

    ic_cpu = '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 15h3M1 9h3M1 15h3"/></svg>'
    ic_mail = '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/></svg>'
    ic_lang = '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14.5 14.5 0 0 0 0 18 14.5 14.5 0 0 0 0-18"/></svg>'

    ai_cls = "ok" if local_ai_ok else "opt"
    mail_cls = "ok" if smtp_ok else "opt"
    status_html = (
        '<div class="yn-status-grid">'
        f'<div class="yn-status-card"><span class="yn-st-ic {ai_cls}">{ic_cpu}</span><div><div class="yn-st-lbl">Yerel Yapay Zekâ</div><div class="yn-st-val"><span class="yn-st-dot {ai_cls}"></span>{"Hazır" if local_ai_ok else "Bulut AI / İsteğe Bağlı"}</div><div class="yn-st-sub">{escape(str(local_ai_message))}</div></div></div>'
        f'<div class="yn-status-card"><span class="yn-st-ic {mail_cls}">{ic_mail}</span><div><div class="yn-st-lbl">E-posta Bildirim Servisi</div><div class="yn-st-val"><span class="yn-st-dot {mail_cls}"></span>{"Yapılandırılmış" if smtp_ok else "İsteğe Bağlı"}</div><div class="yn-st-sub">{escape(str(smtp_msg))}</div></div></div>'
        f'<div class="yn-status-card"><span class="yn-st-ic ok">{ic_lang}</span><div><div class="yn-st-lbl">Türkçe Çeviri Modülü</div><div class="yn-st-val"><span class="yn-st-dot ok"></span>Aktif (Detay Sayfasında)</div><div class="yn-st-sub">İngilizce FDA kayıtlarını tek tıkla Türkçeye çevirip önbelleğe kaydeder.</div></div></div>'
        '</div>'
    )
    st.markdown(status_html, unsafe_allow_html=True)

    if not can_maintain_db:
        st.warning("Veritabanı bakımı, kurumsal e-posta ve kullanıcı yönetimi ayarları yalnızca Kalite ve Yönetici rollerine açıktır.")
        return

    # 2. Çeviri Veritabanı & Veri Bakımı (Yan Yana 2 Temiz Kart)
    maint_c1, maint_c2 = st.columns(2)
    with maint_c1:
        with st.container(key="yn_card_tr"):
            with db() as conn:
                total_cnt = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
                translated_cnt = conn.execute(
                    "SELECT COUNT(*) FROM complaints WHERE tr_description IS NOT NULL AND tr_description != ''"
                ).fetchone()[0]

            st.markdown(
                f'<div class="yn-sec-hdr"><span class="yn-sec-ic">{ic_lang}</span>'
                '<div><div class="yn-sec-title">Çeviri Veritabanı Durumu'
                '<span class="mgmt-info-wrap"><span class="mgmt-info-icon">i</span>'
                '<span class="mgmt-info-tip"><strong class="h">Çeviri Önbelleği Hakkında</strong>'
                'Şikâyet Detayı ekranında çevirdiğiniz İngilizce FDA metinleri veritabanına kalıcı olarak kaydedilir; böylece aynı kaydı tekrar açtığınızda beklemeden Türkçe görüntülenir.'
                '</span></span></div>'
                f'<p class="yn-sec-sub">Toplam <b>{total_cnt:,}</b> kayıttan <b>{translated_cnt:,}</b> tanesi Türkçe çeviri önbelleğine sahip.</p></div></div>'.replace(",", "."),
                unsafe_allow_html=True,
            )
            if is_admin and st.button("Kayıtlı Çevirileri Sıfırla", type="secondary", use_container_width=True):
                with db() as conn:
                    conn.execute("UPDATE complaints SET tr_description='', tr_action_plan=''")
                    conn.commit()
                st.warning("Tüm kayıtlı çeviriler sıfırlandı. Detay sayfasından tekrar çevirebilirsiniz.")
                st.rerun()

    with maint_c2:
        with st.container(key="yn_card_clean"):
            ic_clean = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg>'
            st.markdown(
                f'<div class="yn-sec-hdr"><span class="yn-sec-ic">{ic_clean}</span>'
                '<div><div class="yn-sec-title">Veritabanı Bakımı ve Boş Kayıt Temizliği'
                '<span class="mgmt-info-wrap"><span class="mgmt-info-icon">i</span>'
                '<span class="mgmt-info-tip align-right"><strong class="h">Güvenli Boş Kayıt Temizliği</strong>'
                'Mevcut dolu şikâyet kayıtlarınıza kesinlikle dokunulmaz; yalnızca hem olay açıklaması hem de üretici raporu boş olan içeriksiz kayıtlar temizlenir.'
                '</span></span></div>'
                '<p class="yn-sec-sub">Hem olay açıklaması hem de üretici raporu boş olan analiz dışı kayıtları temizler.</p></div></div>',
                unsafe_allow_html=True,
            )
            if st.button("İçeriksiz / Boş Kayıtları Temizle", type="primary", use_container_width=True):
                with db() as conn:
                    cur = conn.cursor()
                    cur.execute("DELETE FROM complaints WHERE description = 'FDA MAUDE kaydında olay metni belirtilmemiş.' AND (action_plan = '' OR action_plan IS NULL)")
                    deleted_count = cur.rowcount
                    conn.commit()
                if deleted_count > 0:
                    record_last_update(f"Boş FDA kayıt temizliği ({deleted_count} kayıt)")
                    st.success(f"Temizlik tamamlandı! {deleted_count} adet içeriksiz kayıt kaldırıldı.")
                    st.rerun()
                else:
                    st.info("Veritabanında silinecek içeriksiz/boş kayıt bulunmuyor.")

    if not is_admin:
        return

    # 3. Şirket Bildirim E-postası Bağlantısı Kartı
    with st.container(key="yn_card_mail"):
        st.markdown(
            f'<div class="yn-sec-hdr"><span class="yn-sec-ic">{ic_mail}</span>'
            '<div><div class="yn-sec-title">Şirket Bildirim E-postası Bağlantısı (İsteğe Bağlı)'
            '<span class="mgmt-info-wrap"><span class="mgmt-info-icon">i</span>'
            '<span class="mgmt-info-tip"><strong class="h">Şirket Bildirim E-postası Nasıl Bağlanır?</strong>'
            'Sunucu ve port bilgileri girdiğiniz e-posta adresinden <b>otomatik algılanır</b>.<br><br>'
            '• <b>Gmail:</b> Google Hesabı → Güvenlik → 2 Adımlı Doğrulama → <b>Uygulama Şifreleri</b> bölümünden oluşturduğunuz 16 haneli şifreyi girin.<br>'
            '• <b>Outlook / Kurumsal:</b> Hesap güvenliğinden oluşturduğunuz Uygulama Parolasını girin.<br>'
            '• <b>İç Bildirim Alıcısı:</b> Yeni şikâyet açıldığında otomatik bilgilendirilmesini istediğiniz kalite sorumlusunun e-posta adresini yazabilirsiniz.'
            '</span></span></div>'
            '<p class="yn-sec-sub">Yeni şikâyet kaydedildiğinde ilgili ekibe otomatik bildirim e-postası gönderir; sunucu ayarları adresinizden otomatik algılanır.</p></div></div>',
            unsafe_allow_html=True,
        )

        current = mail_settings()
        with st.form("mail_settings_form"):
            m_c1, m_c2, m_c3 = st.columns([1.2, 1.1, 1.2])
            with m_c1:
                smtp_user = st.text_input(
                    "Gönderici E-posta Adresi",
                    value=current.get("username", ""),
                    placeholder="kalite@sirketiniz.com",
                )
            with m_c2:
                smtp_password = st.text_input(
                    "Uygulama Parolası (16 Haneli)",
                    value=current.get("password", ""),
                    type="password",
                    placeholder="Uygulama şifreniz",
                )
            with m_c3:
                notify_to = st.text_input(
                    "İç Bildirim Alıcısı (İsteğe Bağlı)",
                    value=current.get("notify_to", ""),
                    placeholder="kalite.ekibi@sirketiniz.com",
                )
            save_mail = st.form_submit_button("E-posta Ayarlarını Kaydet", type="primary")

        if save_mail:
            clean_u = smtp_user.strip()
            auto_cfg = auto_detect_smtp_config(clean_u, current.get("host", ""), current.get("port", "587"))
            save_mail_settings(
                auto_cfg["provider"],
                auto_cfg["host"],
                auto_cfg["port"],
                clean_u,
                smtp_password,
                clean_u,
                notify_to,
            )
            st.success(f"E-posta ayarları kaydedildi ({auto_cfg['provider']} otomatik yapılandırıldı).")
            st.rerun()

    # 4. Kullanıcı ve Rol Yönetimi Kartı
    with st.container(key="yn_card_users"):
        ic_users = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>'
        st.markdown(
            f'<div class="yn-sec-hdr"><span class="yn-sec-ic">{ic_users}</span>'
            '<div><div class="yn-sec-title">Kullanıcı ve Rol Yönetimi'
            '<span class="mgmt-info-wrap"><span class="mgmt-info-icon">i</span>'
            '<span class="mgmt-info-tip"><strong class="h">Kullanıcı Yetki Rolleri</strong>'
            '• <b>Müşteri Hizmetleri:</b> Şikâyet kaydı oluşturma ve görüntüleme.<br>'
            '• <b>Kalite:</b> İnceleme, DÖF aksiyon yönetimi, FR-66 raporlama ve kayıt silme.<br>'
            '• <b>Yönetici:</b> Tüm sistem, e-posta bildirimleri, veri bakımı ve kullanıcı yönetimi.'
            '</span></span></div>'
            '<p class="yn-sec-sub">Yeni personel hesabı açabilir veya mevcut kullanıcıların yetki rolünü ve şifresini güncelleyebilirsiniz.</p></div></div>',
            unsafe_allow_html=True,
        )

        users_list = list_users()
        if users_list:
            u_df = pd.DataFrame(users_list)
            u_df["Durum"] = u_df["active"].map(lambda x: "Aktif" if int(x) == 1 else "Pasif")
            u_show = u_df[["username", "full_name", "role", "Durum"]].rename(columns={
                "username": "Kullanıcı Adı",
                "full_name": "Ad Soyad",
                "role": "Yetki Rolü",
            })
            st.dataframe(u_show, use_container_width=True, hide_index=True)

        with st.form("user_mgmt_form", clear_on_submit=False):
            uc1, uc2, uc3 = st.columns(3)
            u_name = uc1.text_input("Kullanıcı Adı *", placeholder="ornek.kullanici")
            u_full = uc2.text_input("Ad Soyad *", placeholder="Ad Soyad")
            u_role = uc3.selectbox("Yetki Rolü", ["Müşteri Hizmetleri", "Kalite", "Yönetici"])
            uc4, uc5 = st.columns([2.2, 0.8])
            u_pass = uc4.text_input("Şifre (Yeni kullanıcıda en az 6 karakter; mevcut kullanıcıda boş bırakılırsa değişmez)", type="password")
            with uc5:
                st.write("")
                u_act = st.checkbox("Hesap Aktif", value=True)
            if st.form_submit_button("Kullanıcıyı Kaydet / Güncelle", type="primary"):
                try:
                    upsert_user(u_name, u_full or u_name, u_role, password=u_pass, active=1 if u_act else 0)
                    st.success(f"'{u_name.strip()}' kullanıcısı başarıyla kaydedildi.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
