"""IMAP alım servisi: e-posta adresinden otomatik sunucu algılama ve konu etiketi filtresi."""
import os, imaplib, email, re, sqlite3
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime
from pathlib import Path
from datetime import datetime
from db import DB, create_complaint, record_last_update
from app_helpers import extract_complaint_text
from services.mail_service import load_local_env

ROOT = Path(__file__).resolve().parent
ENV_PATH = ROOT / '.env'

KNOWN_IMAP_HOSTS = {
    "gmail.com": ("imap.gmail.com", "Google / Gmail"),
    "googlemail.com": ("imap.gmail.com", "Google / Gmail"),
    "outlook.com": ("outlook.office365.com", "Microsoft Outlook / 365"),
    "outlook.com.tr": ("outlook.office365.com", "Microsoft Outlook / 365"),
    "hotmail.com": ("outlook.office365.com", "Microsoft Hotmail / 365"),
    "hotmail.com.tr": ("outlook.office365.com", "Microsoft Hotmail / 365"),
    "live.com": ("outlook.office365.com", "Microsoft Live / 365"),
    "msn.com": ("outlook.office365.com", "Microsoft / 365"),
    "office365.com": ("outlook.office365.com", "Microsoft 365"),
    "yahoo.com": ("imap.mail.yahoo.com", "Yahoo Mail"),
    "yahoo.com.tr": ("imap.mail.yahoo.com", "Yahoo Mail"),
    "ymail.com": ("imap.mail.yahoo.com", "Yahoo Mail"),
    "icloud.com": ("imap.mail.me.com", "Apple iCloud Mail"),
    "me.com": ("imap.mail.me.com", "Apple iCloud Mail"),
    "mac.com": ("imap.mail.me.com", "Apple iCloud Mail"),
    "yandex.com": ("imap.yandex.com", "Yandex Mail"),
    "yandex.com.tr": ("imap.yandex.com", "Yandex Mail"),
    "ya.ru": ("imap.yandex.com", "Yandex Mail"),
    "zoho.com": ("imap.zoho.com", "Zoho Mail"),
    "zohomail.com": ("imap.zoho.com", "Zoho Mail"),
}


def auto_detect_imap_host(email_addr: str, fallback_host: str = "") -> str:
    """Kullanıcının e-posta adresinden IMAP sunucusunu otomatik çözümler."""
    addr = str(email_addr or "").strip().lower()
    if "@" not in addr:
        return str(fallback_host or "").strip()
    domain = addr.split("@", 1)[1].strip()
    if domain in KNOWN_IMAP_HOSTS:
        return KNOWN_IMAP_HOSTS[domain][0]
    fb = str(fallback_host or "").strip()
    known_consumer_hosts = {v[0] for v in KNOWN_IMAP_HOSTS.values()}
    if fb and fb not in known_consumer_hosts:
        return fb
    return f"imap.{domain}" if domain else fb


def describe_mail_provider(email_addr: str) -> str:
    """Arayüzde kullanıcıya teknik detay göstermeden sağlayıcı bilgisini özetler."""
    addr = str(email_addr or "").strip().lower()
    if "@" not in addr:
        return "Otomatik Algılama Hazır"
    domain = addr.split("@", 1)[1].strip()
    if domain in KNOWN_IMAP_HOSTS:
        return KNOWN_IMAP_HOSTS[domain][1]
    return f"Kurumsal E-posta ({domain})" if domain else "Otomatik Algılama"


def settings():
    load_local_env()
    username = os.getenv("IMAP_USER", "").strip()
    raw_host = os.getenv("IMAP_HOST", "").strip()
    resolved_host = auto_detect_imap_host(username, raw_host)
    return {
        "host": resolved_host,
        "port": os.getenv("IMAP_PORT", "993").strip() or "993",
        "username": username,
        "password": os.getenv("IMAP_PASSWORD", ""),
        "folder": os.getenv("IMAP_FOLDER", "INBOX").strip() or "INBOX",
        "subject_tag": os.getenv("IMAP_SUBJECT_TAG", "[SIKAYET]").strip() or "[SIKAYET]",
        "sender_allowlist": os.getenv("IMAP_SENDER_ALLOWLIST", "").strip(),
    }


def save_settings(values):
    existing = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding='utf-8').splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.split('=', 1)
                existing[k.strip()] = v.strip()
    for k, v in values.items():
        s = str(v).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '')
        existing[k] = '"' + s + '"'
    ENV_PATH.write_text(
        '# Kalite360 gizli ayarları; paylaşmayın.\n' + '\n'.join(f'{k}={v}' for k, v in existing.items()) + '\n',
        encoding='utf-8'
    )
    for k, v in values.items():
        os.environ[k] = str(v)


def _decoded(value):
    if not value:
        return ''
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return str(value)


def _body(msg):
    parts = []
    if msg.is_multipart():
        for p in msg.walk():
            if p.get_content_type() == 'text/plain' and not p.get_filename():
                try:
                    parts.append(p.get_content())
                except Exception:
                    try:
                        parts.append(p.get_payload(decode=True).decode(p.get_content_charset() or 'utf-8', 'replace'))
                    except Exception:
                        pass
    elif msg.get_content_type() == 'text/plain':
        try:
            parts.append(msg.get_content())
        except Exception:
            pass
    return '\n'.join(parts).strip()[:20000]


def _clean_text(text: str) -> str:
    """Türkçe karakterleri ve parantezleri temizleyerek esnek eşleştirme sağlar."""
    if not text:
        return ""
    t = text.lower()
    tr_map = {
        'ş': 's', 'ı': 'i', 'i̇': 'i', 'ğ': 'g', 'ü': 'u', 'ö': 'o', 'ç': 'c',
        '[': '', ']': '', '(': '', ')': '', '-': '', '_': '', ' ': ''
    }
    for k, v in tr_map.items():
        t = t.replace(k, v)
    return t


def _connect_and_login_imap(s: dict):
    """Otomatik sunucu adayları ve uygulama şifresi boşluk toleransıyla güvenli IMAP bağlantısı kurar."""
    user = s['username'].strip()
    raw_pw = s['password']
    compact_pw = raw_pw.replace(" ", "")
    pw_candidates = [raw_pw] if raw_pw == compact_pw else [compact_pw, raw_pw]

    domain = user.split("@", 1)[1].lower().strip() if "@" in user else ""
    primary_host = s['host'] or auto_detect_imap_host(user)
    host_candidates = [primary_host]
    if domain and domain not in KNOWN_IMAP_HOSTS:
        for alt in [f"mail.{domain}", "imap.gmail.com", "outlook.office365.com"]:
            if alt not in host_candidates:
                host_candidates.append(alt)

    port = int(s.get('port') or 993)
    last_exc = None
    for host in host_candidates:
        if not host:
            continue
        for pw in pw_candidates:
            try:
                conn = imaplib.IMAP4_SSL(host, port, timeout=20)
                conn.login(user, pw)
                return conn
            except imaplib.IMAP4.error as auth_exc:
                last_exc = auth_exc
                continue
            except Exception as conn_exc:
                last_exc = conn_exc
                break
    raise last_exc or RuntimeError("E-posta sunucusuna bağlanılamadı.")


def poll_inbox(username='admin'):
    s = settings()
    if not all([s['username'], s['password']]):
        return {
            "ok": False,
            "message": "Lütfen bağlanacak e-posta adresini ve uygulama parolasını girip kaydedin.",
            "imported": 0,
            "ignored": 0,
        }

    subject_tag = s['subject_tag'] or "[SIKAYET]"
    imported = 0
    already_imported = 0
    ignored = 0
    inspected_subjects = []

    try:
        with _connect_and_login_imap(s) as imap:
            typ, _ = imap.select(s['folder'] or 'INBOX', readonly=False)
            if typ != 'OK':
                typ, _ = imap.select('INBOX', readonly=False)
                if typ != 'OK':
                    return {"ok": False, "message": "Gelen kutusu (INBOX) açılamadı.", "imported": 0, "ignored": 0}

            typ, data = imap.uid('search', None, 'ALL')
            if typ != 'OK' or not data or not data[0]:
                record_last_update("E-posta kutusu kontrol edildi (boş)", channel_key="last_email_sync_at")
                return {"ok": True, "message": "Gelen kutusunda hiç e-posta bulunamadı.", "imported": 0, "ignored": 0}

            uids = data[0].split()
            recent_uids = uids[-30:]
            allow = [x.strip().lower() for x in s['sender_allowlist'].split(',') if x.strip()]
            tag_clean = _clean_text(subject_tag)

            for uid in reversed(recent_uids):
                typ, h_parts = imap.uid('fetch', uid, '(RFC822.HEADER)')
                if typ != 'OK' or not h_parts or not h_parts[0]:
                    continue

                h_msg = email.message_from_bytes(h_parts[0][1])
                subject = _decoded(h_msg.get('Subject', ''))
                sender = email.utils.parseaddr(h_msg.get('From', ''))[1].lower()

                if len(inspected_subjects) < 4 and subject:
                    inspected_subjects.append(f"\"{subject}\"")

                sub_clean = _clean_text(subject)
                matches_tag = (tag_clean in sub_clean) or (subject_tag.lower() in subject.lower())
                matches_sender = (not allow) or any(a in sender for a in allow)

                if not matches_tag or not matches_sender:
                    ignored += 1
                    continue

                folder_used = s['folder'] or 'INBOX'
                with sqlite3.connect(DB) as c:
                    c.execute("""CREATE TABLE IF NOT EXISTS email_ingest(
                        mailbox TEXT, folder TEXT, uid TEXT, complaint_id INTEGER,
                        imported_at TEXT, viewed_at TEXT,
                        PRIMARY KEY(mailbox,folder,uid))""")
                    if c.execute(
                        'SELECT 1 FROM email_ingest WHERE mailbox=? AND folder=? AND uid=?',
                        (s['username'], folder_used, uid.decode())
                    ).fetchone():
                        already_imported += 1
                        continue

                typ, parts = imap.uid('fetch', uid, '(RFC822)')
                if typ != 'OK' or not parts or not parts[0]:
                    continue

                msg = email.message_from_bytes(parts[0][1])
                body = _body(msg) or '(E-posta gövdesi boş veya metin biçiminde değil.)'
                full = f"Konu: {subject}\nGönderen: {sender}\n\n{body}"
                parsed = extract_complaint_text(full)

                cid = create_complaint(
                    parsed['customer'] or sender or 'E-posta ile gelen müşteri',
                    parsed['contact'],
                    parsed['phone'],
                    sender,
                    parsed['product'],
                    parsed['order'],
                    parsed['category'],
                    parsed['priority'],
                    full,
                    parsed['requested'],
                    'Müşteri Hizmetleri',
                    username,
                    parsed['urgent']
                )

                try:
                    received = parsedate_to_datetime(msg.get('Date'))
                    if received and received.tzinfo:
                        received = received.astimezone().replace(tzinfo=None)
                    if received:
                        with sqlite3.connect(DB) as c:
                            c.execute(
                                'UPDATE complaints SET created_at=?,updated_at=? WHERE id=?',
                                (received.isoformat(timespec='seconds'), received.isoformat(timespec='seconds'), cid)
                            )
                except Exception:
                    pass

                with sqlite3.connect(DB) as c:
                    c.execute(
                        'INSERT OR IGNORE INTO email_ingest(mailbox, folder, uid, complaint_id, imported_at) VALUES(?,?,?,?,?)',
                        (s['username'], folder_used, uid.decode(), cid, datetime.now().isoformat(timespec="seconds"))
                    )

                imap.uid('store', uid, '+FLAGS', '(\\Seen)')
                imported += 1

            imap.logout()

        if imported > 0:
            record_last_update(f"E-posta aktarımı (+{imported} yeni şikâyet)", channel_key="last_email_sync_at")
            return {"ok": True, "message": f"🎉 Başarılı! {imported} adet yeni şikâyet e-postası sisteme aktarıldı.", "imported": imported, "ignored": ignored}
        elif already_imported > 0:
            record_last_update("E-posta kutusu kontrol edildi (güncel)", channel_key="last_email_sync_at")
            return {"ok": True, "message": f"ℹ️ Filtreye uyan {already_imported} adet e-posta bulundu, ancak daha önce zaten sisteme kaydedilmiş.", "imported": 0, "ignored": ignored}
        else:
            record_last_update("E-posta kutusu kontrol edildi (yeni kayıt yok)", channel_key="last_email_sync_at")
            sub_info = " | ".join(inspected_subjects) if inspected_subjects else "Başlık okunamadı"
            return {"ok": False, "message": f"⚠️ Son maillerde '{subject_tag}' etiketi bulunamadı. Gelen son başlıklar: {sub_info}", "imported": 0, "ignored": ignored}

    except Exception as exc:
        return {"ok": False, "message": f"E-posta bağlantı hatası ({type(exc).__name__}): {exc}. Lütfen (i) bilgi simgesindeki adımlarla 16 haneli Uygulama Parolası kullandığınızdan emin olun.", "imported": imported, "ignored": ignored}
