"""SMTP e-posta servisi. Ayarlar e-posta adresinden otomatik algılanır ve .env içinde diğer anahtarları bozmadan saklanır."""
import os
import smtplib
import ssl
from pathlib import Path
from email.message import EmailMessage

ROOT = Path(__file__).resolve().parent
ENV_PATH = ROOT / ".env"
PROVIDERS = {
    "Google / Gmail": {"host": "smtp.gmail.com", "port": "587"},
    "Microsoft 365 / Outlook": {"host": "smtp.office365.com", "port": "587"},
    "Özel SMTP sunucusu": {"host": "", "port": "587"},
}

KNOWN_SMTP_DOMAINS = {
    "gmail.com": ("Google / Gmail", "smtp.gmail.com", "587"),
    "googlemail.com": ("Google / Gmail", "smtp.gmail.com", "587"),
    "outlook.com": ("Microsoft 365 / Outlook", "smtp.office365.com", "587"),
    "outlook.com.tr": ("Microsoft 365 / Outlook", "smtp.office365.com", "587"),
    "hotmail.com": ("Microsoft 365 / Outlook", "smtp.office365.com", "587"),
    "hotmail.com.tr": ("Microsoft 365 / Outlook", "smtp.office365.com", "587"),
    "live.com": ("Microsoft 365 / Outlook", "smtp.office365.com", "587"),
    "msn.com": ("Microsoft 365 / Outlook", "smtp.office365.com", "587"),
    "office365.com": ("Microsoft 365 / Outlook", "smtp.office365.com", "587"),
    "yandex.com": ("Yandex Mail", "smtp.yandex.com", "465"),
    "yandex.com.tr": ("Yandex Mail", "smtp.yandex.com", "465"),
    "yahoo.com": ("Yahoo Mail", "smtp.mail.yahoo.com", "465"),
    "yahoo.com.tr": ("Yahoo Mail", "smtp.mail.yahoo.com", "465"),
    "icloud.com": ("Apple iCloud", "smtp.mail.me.com", "587"),
    "me.com": ("Apple iCloud", "smtp.mail.me.com", "587"),
    "zoho.com": ("Zoho Mail", "smtp.zoho.com", "587"),
}


def auto_detect_smtp_config(email_addr: str, fallback_host: str = "", fallback_port: str = "587") -> dict:
    addr = str(email_addr or "").strip().lower()
    if "@" not in addr:
        return {"provider": "Google / Gmail", "host": fallback_host or "smtp.gmail.com", "port": fallback_port or "587"}
    domain = addr.split("@", 1)[1].strip()
    if domain in KNOWN_SMTP_DOMAINS:
        prov, h, p = KNOWN_SMTP_DOMAINS[domain]
        return {"provider": prov, "host": h, "port": p}
    known_hosts = {v[1] for v in KNOWN_SMTP_DOMAINS.values()}
    fb = str(fallback_host or "").strip()
    resolved_host = fb if (fb and fb not in known_hosts) else f"smtp.{domain}"
    return {"provider": f"Kurumsal ({domain})", "host": resolved_host, "port": str(fallback_port or "587")}


def load_local_env():
    if not ENV_PATH.exists():
        return
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ[key.strip()] = value.strip().strip('"').strip("'")


def save_mail_settings(provider: str, host: str, port: str, username: str, password: str, sender: str, notify_to: str):
    clean_user = username.strip()
    auto_cfg = auto_detect_smtp_config(clean_user, host, port)
    values = {
        "MAIL_PROVIDER": provider or auto_cfg["provider"],
        "SMTP_HOST": (host.strip() if host and host.strip() else auto_cfg["host"]),
        "SMTP_PORT": str(port).strip() if port and str(port).strip() else auto_cfg["port"],
        "SMTP_USER": clean_user,
        "SMTP_PASSWORD": password,
        "MAIL_FROM": (sender.strip() if sender and sender.strip() else clean_user),
        "QUALITY_NOTIFICATION_EMAIL": notify_to.strip(),
    }

    existing = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                existing[k.strip()] = v.strip()

    def quote(v):
        return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "") + '"'

    for key, value in values.items():
        existing[key] = quote(value)
        os.environ[key] = value

    ENV_PATH.write_text(
        "# Kalite360 e-posta ayarları; bu dosyayı paylaşmayın veya Git'e yüklemeyin.\n"
        + "\n".join(f"{k}={v}" for k, v in existing.items()) + "\n",
        encoding="utf-8"
    )


def mail_settings():
    load_local_env()
    username = os.getenv("SMTP_USER", "").strip()
    raw_host = os.getenv("SMTP_HOST", "").strip()
    raw_port = os.getenv("SMTP_PORT", "").strip()
    auto_cfg = auto_detect_smtp_config(username, raw_host, raw_port or "587")
    return {
        "provider": os.getenv("MAIL_PROVIDER", auto_cfg["provider"]) or auto_cfg["provider"],
        "host": raw_host or auto_cfg["host"],
        "port": raw_port or auto_cfg["port"],
        "username": username,
        "password": os.getenv("SMTP_PASSWORD", ""),
        "sender": os.getenv("MAIL_FROM", "").strip() or username,
        "notify_to": os.getenv("QUALITY_NOTIFICATION_EMAIL", "").strip(),
    }


def mail_status():
    s = mail_settings()
    if not s.get("username") or not s.get("password"):
        return False, "Giden bildirim e-postası henüz bağlanmamış. Yönetim > Şirket E-posta Bağlantısı bölümünden tanımlayabilirsiniz."
    return True, f"E-posta aktif: {s['username']} ({s['provider']})"


def send_complaint_email(to_addr: str, subject: str, body: str) -> dict:
    ok, status = mail_status()
    if not ok:
        return {"ok": False, "error": status}
    s = mail_settings()
    msg = EmailMessage()
    msg["From"] = s["sender"] or s["username"]
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        context = ssl.create_default_context()
        port = int(s["port"])
        pw_raw = s["password"]
        pw_compact = pw_raw.replace(" ", "")
        pw_list = [pw_raw] if pw_raw == pw_compact else [pw_compact, pw_raw]
        last_err = None
        for pw in pw_list:
            try:
                if port == 465:
                    with smtplib.SMTP_SSL(s["host"], port, context=context, timeout=25) as server:
                        server.login(s["username"], pw)
                        server.send_message(msg)
                else:
                    with smtplib.SMTP(s["host"], port, timeout=25) as server:
                        server.ehlo()
                        server.starttls(context=context)
                        server.ehlo()
                        server.login(s["username"], pw)
                        server.send_message(msg)
                return {"ok": True, "error": ""}
            except Exception as inner_exc:
                last_err = inner_exc
        return {"ok": False, "error": f"E-posta gönderim hatası: {type(last_err).__name__}: {last_err}"}
    except Exception as exc:
        return {"ok": False, "error": f"E-posta gönderim hatası: {type(exc).__name__}: {exc}"}


load_local_env()
