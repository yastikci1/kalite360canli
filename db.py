import sqlite3, hashlib, os
from pathlib import Path
from datetime import datetime
import pandas as pd
import streamlit as st

DB = Path(__file__).parent / "data" / "kalite360.db"
DB.parent.mkdir(exist_ok=True)
_DB_INITIALIZED = False
_WF_TABLE_READY = False
_LOCAL_DB_REV = 0

CATEGORIES = ["Ürün Kalitesi", "Ölçü / Tolerans", "Yüzey Hatası", "Teslimat", "Paketleme", "Hizmet", "Diğer"]
STATUSES = ["Yeni", "İncelemede", "Aksiyon Bekliyor", "Doğrulama", "Kapalı"]
VALIDITIES = ["Değerlendirilmedi", "Geçerli şikâyet", "Yersiz / yanlış şikâyet"]
ACTION_TYPES = ["İnceleme gerekli", "Servise gönder", "Fabrikaya geri çağır", "Yerinde servis", "Parça değişimi", "Onarım", "Kullanım talimatı / bilgilendirme", "Yersiz / yanlış şikâyet", "Diğer"]
WORKFLOW_DEPARTMENTS = [
    "Atanmadı",
    "Kalite Güvence",
    "Müşteri Hizmetleri",
    "Teknik Servis",
    "Üretim / Montaj",
    "Ar-Ge / Mühendislik",
    "Regülasyon & KYS",
    "Tedarik Zinciri / Lojistik",
]


def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


def pw_hash(p, s):
    return hashlib.pbkdf2_hmac("sha256", p.encode(), s.encode(), 180000).hex()


def bump_db_cache():
    global _LOCAL_DB_REV
    _LOCAL_DB_REV += 1


from nlp_engine import calculate_nlp_priority


def init_db():
    global _DB_INITIALIZED, _WF_TABLE_READY
    if _DB_INITIALIZED and DB.exists():
        return
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,full_name TEXT,role TEXT,salt TEXT,hash TEXT,active INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS complaints(id INTEGER PRIMARY KEY AUTOINCREMENT,complaint_no TEXT UNIQUE,customer TEXT,contact,phone TEXT,email TEXT,product TEXT,order_no TEXT,category TEXT,priority TEXT,description TEXT,requested TEXT,owner TEXT,status TEXT,findings TEXT,root_cause TEXT,action_type TEXT,action_plan TEXT,validity TEXT,urgent_return INTEGER,sentiment_score REAL,priority_rank REAL,priority_reason TEXT,created_by TEXT,created_at TEXT,updated_at TEXT,closed_at TEXT);
        CREATE TABLE IF NOT EXISTS actions(id INTEGER PRIMARY KEY,complaint_id INTEGER,title TEXT,assignee TEXT,due_date TEXT,status TEXT DEFAULT 'Planlandı',created_by TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS contacts(id INTEGER PRIMARY KEY,complaint_id INTEGER,channel TEXT,outcome TEXT,notes TEXT,created_by TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,complaint_id INTEGER,username TEXT,event TEXT,details TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS system_meta(key TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE IF NOT EXISTS complaint_workflows(complaint_id INTEGER PRIMARY KEY,is_open INTEGER DEFAULT 1,recorded_by TEXT DEFAULT '',status TEXT DEFAULT 'Yeni',department TEXT DEFAULT 'Atanmadı',assignee TEXT DEFAULT '',priority TEXT DEFAULT 'Orta',due_date TEXT DEFAULT '',resolution TEXT DEFAULT '',last_note TEXT DEFAULT '',opened_at TEXT,updated_at TEXT);
        CREATE INDEX IF NOT EXISTS idx_actions_cid ON actions(complaint_id);
        CREATE INDEX IF NOT EXISTS idx_contacts_cid ON contacts(complaint_id);
        CREATE INDEX IF NOT EXISTS idx_audit_cid ON audit(complaint_id);
        CREATE INDEX IF NOT EXISTS idx_complaints_order ON complaints(order_no);
        """)
        cols = [r[1] for r in c.execute("PRAGMA table_info(complaints)").fetchall()]
        if "sentiment_score" not in cols:
            c.execute("ALTER TABLE complaints ADD COLUMN sentiment_score REAL")
        if "priority_rank" not in cols:
            c.execute("ALTER TABLE complaints ADD COLUMN priority_rank REAL")
        if "priority_reason" not in cols:
            c.execute("ALTER TABLE complaints ADD COLUMN priority_reason TEXT")
        for u, n, r, p in [
            ("musterihizmetleri", "Müşteri Hizmetleri", "Müşteri Hizmetleri", "MH2026!"),
            ("kalite", "Kalite Personeli", "Kalite", "Kalite2026!"),
            ("admin", "Sistem Yöneticisi", "Yönetici", "Admin2026!"),
        ]:
            if not c.execute("SELECT id FROM users WHERE username=?", (u,)).fetchone():
                s = os.urandom(16).hex()
                c.execute("INSERT INTO users(username,full_name,role,salt,hash) VALUES(?,?,?,?,?)", (u, n, r, s, pw_hash(p, s)))
    _DB_INITIALIZED = True
    _WF_TABLE_READY = True


def authenticate(u, p):
    with db() as c:
        r = c.execute("SELECT * FROM users WHERE username=? AND active=1", (u.strip(),)).fetchone()
    return {"username": r["username"], "full_name": r["full_name"], "role": r["role"]} if r and pw_hash(p, r["salt"]) == r["hash"] else None


def log(c, cid, u, e, d=""):
    c.execute("INSERT INTO audit(complaint_id,username,event,details,created_at) VALUES(?,?,?,?,?)", (cid, u, e, d, datetime.now().isoformat(timespec="seconds")))


def record_last_update(source="Veritabanı Güncellemesi", channel_key=None):
    now = datetime.now().isoformat(timespec="seconds")
    try:
        with db() as c:
            c.execute("CREATE TABLE IF NOT EXISTS system_meta(key TEXT PRIMARY KEY,value TEXT)")
            c.execute("INSERT OR REPLACE INTO system_meta(key,value) VALUES('last_update_at',?)", (now,))
            c.execute("INSERT OR REPLACE INTO system_meta(key,value) VALUES('last_update_source',?)", (str(source or "Veritabanı Güncellemesi"),))
            if channel_key:
                c.execute("INSERT OR REPLACE INTO system_meta(key,value) VALUES(?,?)", (str(channel_key), now))
    except Exception:
        pass
    bump_db_cache()
    return now


def format_tr_datetime(iso_str):
    if not iso_str:
        return "Henüz kayıt yok"
    s = str(iso_str).strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.strftime("%d.%m.%Y · %H:%M")
    except Exception:
        try:
            dt = pd.to_datetime(s, format="mixed", errors="coerce")
            if pd.notna(dt):
                return dt.strftime("%d.%m.%Y · %H:%M")
        except Exception:
            pass
    return s[:16].replace("T", " ")


@st.cache_data(ttl=120, show_spinner=False)
def _get_last_update_info_cached(cache_token):
    candidates = []
    channel_times = {"fda": None, "email": None}
    try:
        with db() as c:
            c.execute("CREATE TABLE IF NOT EXISTS system_meta(key TEXT PRIMARY KEY,value TEXT)")
            meta = {r["key"]: r["value"] for r in c.execute("SELECT key, value FROM system_meta").fetchall()}
            if meta.get("last_update_at"):
                candidates.append((str(meta["last_update_at"]), str(meta.get("last_update_source") or "Sistem Güncellemesi")))
            channel_times["fda"] = meta.get("last_fda_sync_at")
            channel_times["email"] = meta.get("last_email_sync_at")

            row_audit = c.execute("SELECT event, created_at FROM audit WHERE created_at IS NOT NULL AND created_at != '' ORDER BY created_at DESC, id DESC LIMIT 1").fetchone()
            if row_audit and row_audit["created_at"]:
                candidates.append((str(row_audit["created_at"]), str(row_audit["event"] or "Kayıt İşlemi")))

            row_comp = c.execute("SELECT MAX(COALESCE(updated_at, created_at)) AS ts FROM complaints").fetchone()
            if row_comp and row_comp["ts"]:
                candidates.append((str(row_comp["ts"]), "Şikâyet Veritabanı Kaydı"))

            has_email_tbl = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='email_ingest'").fetchone()
            if has_email_tbl:
                row_em = c.execute("SELECT MAX(imported_at) AS ts FROM email_ingest").fetchone()
                if row_em and row_em["ts"]:
                    candidates.append((str(row_em["ts"]), "E-posta Aktarımı"))
                    if not channel_times["email"]:
                        channel_times["email"] = str(row_em["ts"])
    except Exception:
        pass

    best_iso, best_source = "", "Henüz güncelleme yapılmadı"
    best_dt = None
    for raw_ts, src in candidates:
        try:
            parsed = pd.to_datetime(raw_ts, format="mixed", errors="coerce")
            if pd.notna(parsed):
                naive = parsed.tz_localize(None) if getattr(parsed, "tzinfo", None) else parsed
                if best_dt is None or naive > best_dt:
                    best_dt = naive
                    best_iso = raw_ts
                    best_source = src
        except Exception:
            if not best_iso:
                best_iso, best_source = raw_ts, src

    return {
        "iso": best_iso,
        "formatted": format_tr_datetime(best_iso) if best_iso else "Henüz güncelleme yok",
        "source": best_source,
        "fda_formatted": format_tr_datetime(channel_times["fda"]) if channel_times["fda"] else None,
        "email_formatted": format_tr_datetime(channel_times["email"]) if channel_times["email"] else None,
    }


def get_last_update_info():
    """Sistemdeki en güncel veri/senkronizasyon zamanını ve kaynağını önbellekli döndürür."""
    return _get_last_update_info_cached(get_complaints_cache_token())


def create_complaint(customer, contact, phone, email, product, order, category, priority, description, requested, owner, user, urgent):
    now = datetime.now().isoformat(timespec="seconds")
    s_score, p_rank, auto_prio, p_reason = calculate_nlp_priority(description, "", requested, urgent)
    final_prio = auto_prio if auto_prio in ["Kritik", "Yüksek", "Orta", "Düşük"] else (priority or "Orta")
    with db() as c:
        cur = c.execute(
            "INSERT INTO complaints(customer,contact,phone,email,product,order_no,category,priority,description,requested,owner,status,findings,root_cause,action_type,action_plan,validity,urgent_return,sentiment_score,priority_rank,priority_reason,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (customer, contact, phone, email, product, order, category, final_prio, description, requested, owner, "Yeni", "", "", "İnceleme gerekli", "", "Değerlendirilmedi", int(urgent), s_score, p_rank, p_reason, user, now, now),
        )
        cid = cur.lastrowid
        c.execute("UPDATE complaints SET complaint_no=? WHERE id=?", (f"SK-{datetime.now():%Y}-{cid:06d}", cid))
        log(c, cid, user, "Şikâyet oluşturuldu", f"NLP={s_score:+.2f}; Skor={p_rank}; Öncelik={final_prio}")
        if urgent:
            c.execute("INSERT INTO contacts(complaint_id,channel,outcome,notes,created_by,created_at) VALUES(?,?,?,?,?,?)", (cid, "Sistem", "Bekliyor", "Acil geri dönüş görevi açıldı.", user, now))
    record_last_update("Yeni şikâyet kaydı")
    return cid


def get_complaints_cache_token():
    """Tam tablo taraması yapmadan veritabanı değişikliklerini <0.1ms sürede yakalar."""
    try:
        st_db = DB.stat()
        wal_path = DB.with_name(DB.name + "-wal")
        wal_sig = (wal_path.stat().st_mtime_ns, wal_path.stat().st_size) if wal_path.exists() else (0, 0)
        return (_LOCAL_DB_REV, st_db.st_mtime_ns, st_db.st_size, wal_sig)
    except Exception:
        return (_LOCAL_DB_REV, 0, 0, (0, 0))


@st.cache_data(ttl=300, show_spinner=False)
def _load_complaints_cached(token):
    with sqlite3.connect(DB, timeout=10) as c:
        return pd.read_sql_query("SELECT * FROM complaints ORDER BY id DESC", c)


def complaints():
    return _load_complaints_cached(get_complaints_cache_token()).copy()


@st.cache_data(ttl=300, show_spinner=False)
def _load_selector_options_cached(token):
    with sqlite3.connect(DB, timeout=10) as c:
        rows = c.execute("SELECT id, complaint_no, product, priority, status FROM complaints ORDER BY id DESC").fetchall()
    id_list = [int(r[0]) for r in rows]
    draft_labels = {int(r[0]): f"{r[1]} · {str(r[2] or '')[:22]} ({r[4]})" for r in rows}
    qe_labels = {int(r[0]): f"{r[1]} · {str(r[2] or '')[:22]} ({r[3]} - {r[4]})" for r in rows}
    return id_list, draft_labels, qe_labels


def get_complaint_selector_options():
    return _load_selector_options_cached(get_complaints_cache_token())


def get_complaint(cid):
    with db() as c:
        r = c.execute("SELECT * FROM complaints WHERE id=?", (cid,)).fetchone()
    return dict(r) if r else None


def save_investigation(cid, findings, root, atype, plan, validity, urgent, status, user, owner=None):
    now = datetime.now().isoformat(timespec="seconds")
    with db() as c:
        cur_row = c.execute("SELECT description, tr_description, requested FROM complaints WHERE id=?", (int(cid),)).fetchone()
        desc_blob = f"{(cur_row['description'] if cur_row else '') or ''} {(cur_row['tr_description'] if cur_row and 'tr_description' in cur_row.keys() else '') or ''}".strip()
        req_txt = (cur_row["requested"] if cur_row else "") or ""
        s_sc, p_rk, auto_pr, p_rs = calculate_nlp_priority(desc_blob, findings or "", req_txt, bool(urgent), action_plan=plan or "", validity=validity or "")
        if owner is not None and str(owner).strip():
            c.execute("UPDATE complaints SET findings=?,root_cause=?,action_type=?,action_plan=?,validity=?,urgent_return=?,status=?,owner=?,sentiment_score=?,priority_rank=?,priority_reason=?,priority=?,updated_at=?,closed_at=? WHERE id=?", (findings, root, atype, plan, validity, int(urgent), status, str(owner).strip(), s_sc, p_rk, p_rs, auto_pr, now, now if status == "Kapalı" else None, cid))
        else:
            c.execute("UPDATE complaints SET findings=?,root_cause=?,action_type=?,action_plan=?,validity=?,urgent_return=?,status=?,sentiment_score=?,priority_rank=?,priority_reason=?,priority=?,updated_at=?,closed_at=? WHERE id=?", (findings, root, atype, plan, validity, int(urgent), status, s_sc, p_rk, p_rs, auto_pr, now, now if status == "Kapalı" else None, cid))
        log(c, cid, user, "İnceleme güncellendi", f"Durum={status}; Doğruluk={validity}; Sorumlu={owner or '-'}; KökNeden={(root or '-')[:60]}")
    record_last_update("Teknik inceleme ve durum güncellendi")


def update_manufacturer_report(cid, report_text, user):
    """Üretilen çözüm / Üretici inceleme raporunu ekler veya günceller ve işlem geçmişine (audit) kaydeder."""
    now = datetime.now().isoformat(timespec="seconds")
    clean_text = (report_text or "").strip()
    with db() as c:
        row = c.execute("SELECT description, findings, requested, validity, urgent_return, action_plan FROM complaints WHERE id=?", (int(cid),)).fetchone()
        old_plan = str(row["action_plan"] or "").strip() if row else ""
        is_new = (not old_plan) or (old_plan == "Üretici inceleme/servis raporu henüz girilmemiş.")
        s_sc, p_rk, auto_pr, p_rs = calculate_nlp_priority(
            (row["description"] if row else "") or "",
            (row["findings"] if row else "") or "",
            (row["requested"] if row else "") or "",
            bool(row["urgent_return"]) if row else False,
            action_plan=clean_text,
            validity=(row["validity"] if row else "") or "",
        )
        cols = [r[1] for r in c.execute("PRAGMA table_info(complaints)").fetchall()]
        if "tr_action_plan" in cols:
            c.execute("UPDATE complaints SET action_plan=?, tr_action_plan=?, sentiment_score=?, priority_rank=?, priority_reason=?, priority=?, updated_at=? WHERE id=?", (clean_text, "", s_sc, p_rk, p_rs, auto_pr, now, int(cid)))
        else:
            c.execute("UPDATE complaints SET action_plan=?, sentiment_score=?, priority_rank=?, priority_reason=?, priority=?, updated_at=? WHERE id=?", (clean_text, s_sc, p_rk, p_rs, auto_pr, now, int(cid)))
        event_name = "Üretici raporu eklendi" if is_new else "Üretici raporu güncellendi"
        summary_detail = clean_text[:160] + ("..." if len(clean_text) > 160 else "")
        log(c, int(cid), user, event_name, summary_detail)
    record_last_update(event_name)


def delete_complaints(cids, user="sistem"):
    """Seçilen şikâyet(ler)i siler; silme işlemini denetim izinde (audit) kalıcı olarak kayıt altına alır."""
    if isinstance(cids, (int, str)):
        id_list = [int(cids)]
    else:
        id_list = [int(x) for x in cids if x is not None]
    if not id_list:
        return 0
    placeholders = ",".join(["?"] * len(id_list))
    now = datetime.now().isoformat(timespec="seconds")
    with db() as c:
        rows_info = c.execute(f"SELECT id, complaint_no, product FROM complaints WHERE id IN ({placeholders})", id_list).fetchall()
        c.execute(f"DELETE FROM actions WHERE complaint_id IN ({placeholders})", id_list)
        c.execute(f"DELETE FROM contacts WHERE complaint_id IN ({placeholders})", id_list)
        c.execute(f"DELETE FROM audit WHERE complaint_id IN ({placeholders})", id_list)
        has_wf_tbl = c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='complaint_workflows'").fetchone()
        if has_wf_tbl:
            c.execute(f"DELETE FROM complaint_workflows WHERE complaint_id IN ({placeholders})", id_list)
        cur = c.execute(f"DELETE FROM complaints WHERE id IN ({placeholders})", id_list)
        deleted = cur.rowcount
        if rows_info:
            summary = ", ".join(f"{r['complaint_no'] or r['id']} ({str(r['product'] or '-')[:25]})" for r in rows_info[:10])
            if len(rows_info) > 10:
                summary += f" ... (+{len(rows_info)-10} kayıt)"
            c.execute("INSERT INTO audit(complaint_id,username,event,details,created_at) VALUES(?,?,?,?,?)", (0, user or "sistem", "Şikâyet kaydı silindi", summary, now))
    if deleted:
        record_last_update(f"Kayıt silme ({deleted} kayıt)")
    return deleted


def add_action(cid, title, assignee, due, user):
    with db() as c:
        c.execute("INSERT INTO actions(complaint_id,title,assignee,due_date,created_by,created_at) VALUES(?,?,?,?,?,?)", (cid, title, assignee, due, user, datetime.now().isoformat(timespec="seconds")))
        log(c, cid, user, "Aksiyon oluşturuldu", title)
    record_last_update("Yeni DÖF / aksiyon açıldı")


def actions(cid):
    with db() as c:
        rows = c.execute("SELECT id,title,assignee,due_date,status,created_at FROM actions WHERE complaint_id=? ORDER BY id DESC", (cid,)).fetchall()
    return pd.DataFrame([dict(r) for r in rows])


def update_action_status(action_id, new_status, cid, user="sistem"):
    with db() as c:
        row = c.execute("SELECT title FROM actions WHERE id=?", (int(action_id),)).fetchone()
        c.execute("UPDATE actions SET status=? WHERE id=?", (str(new_status), int(action_id)))
        if cid:
            log(c, int(cid), user, "DÖF / Aksiyon durumu güncellendi", f"{(row['title'] if row else f'#{action_id}')[:60]} -> {new_status}")
    record_last_update(f"DÖF durumu güncellendi ({new_status})")


def list_users():
    with db() as c:
        rows = c.execute("SELECT id, username, full_name, role, active FROM users ORDER BY id ASC").fetchall()
    return [dict(r) for r in rows]


def upsert_user(username, full_name, role, password="", active=1):
    u_clean = str(username or "").strip()
    if not u_clean:
        raise ValueError("Kullanıcı adı boş olamaz.")
    with db() as c:
        existing = c.execute("SELECT id FROM users WHERE username=?", (u_clean,)).fetchone()
        if existing:
            if password and password.strip():
                s = os.urandom(16).hex()
                c.execute("UPDATE users SET full_name=?, role=?, salt=?, hash=?, active=? WHERE username=?", (full_name.strip(), role, s, pw_hash(password.strip(), s), int(active), u_clean))
            else:
                c.execute("UPDATE users SET full_name=?, role=?, active=? WHERE username=?", (full_name.strip(), role, int(active), u_clean))
        else:
            if not password or len(password.strip()) < 6:
                raise ValueError("Yeni kullanıcı için en az 6 karakterli bir şifre belirleyin.")
            s = os.urandom(16).hex()
            c.execute("INSERT INTO users(username,full_name,role,salt,hash,active) VALUES(?,?,?,?,?,?)", (u_clean, full_name.strip() or u_clean, role, s, pw_hash(password.strip(), s), int(active)))
    record_last_update(f"Kullanıcı ayarları güncellendi ({u_clean})")


def add_contact(cid, ch, outcome, notes, user):
    with db() as c:
        c.execute("INSERT INTO contacts(complaint_id,channel,outcome,notes,created_by,created_at) VALUES(?,?,?,?,?,?)", (cid, ch, outcome, notes, user, datetime.now().isoformat(timespec="seconds")))
        log(c, cid, user, "Müşteri iletişimi", f"{ch}; {outcome}; {notes}")
    bump_db_cache()


def communications(cid):
    with db() as c:
        rows = c.execute("SELECT channel,outcome,notes,created_by,created_at FROM contacts WHERE complaint_id=? ORDER BY id DESC", (cid,)).fetchall()
    return pd.DataFrame([dict(r) for r in rows])


def audit_history(cid):
    with db() as c:
        rows = c.execute("SELECT username,event,details,created_at FROM audit WHERE complaint_id=? ORDER BY id DESC", (cid,)).fetchall()
    return pd.DataFrame([dict(r) for r in rows])


def metrics():
    with db() as c:
        return {
            "total": c.execute("SELECT COUNT(*) FROM complaints").fetchone()[0],
            "open": c.execute("SELECT COUNT(*) FROM complaints WHERE status!='Kapalı'").fetchone()[0],
            "investigating": c.execute("SELECT COUNT(*) FROM complaints WHERE status='İncelemede'").fetchone()[0],
            "urgent": c.execute("SELECT COUNT(*) FROM complaints WHERE urgent_return=1 AND status!='Kapalı'").fetchone()[0],
            "invalid": c.execute("SELECT COUNT(*) FROM complaints WHERE validity='Yersiz / yanlış şikâyet'").fetchone()[0],
        }


def ensure_workflow_table():
    global _WF_TABLE_READY
    if _WF_TABLE_READY:
        return
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS complaint_workflows(
            complaint_id INTEGER PRIMARY KEY,
            is_open INTEGER DEFAULT 1,
            recorded_by TEXT DEFAULT '',
            status TEXT DEFAULT 'Yeni',
            department TEXT DEFAULT 'Atanmadı',
            assignee TEXT DEFAULT '',
            priority TEXT DEFAULT 'Orta',
            due_date TEXT DEFAULT '',
            resolution TEXT DEFAULT '',
            last_note TEXT DEFAULT '',
            opened_at TEXT,
            updated_at TEXT
        )""")
    _WF_TABLE_READY = True


def get_workflow(cid):
    ensure_workflow_table()
    with db() as c:
        r = c.execute("SELECT * FROM complaint_workflows WHERE complaint_id=?", (int(cid),)).fetchone()
    return dict(r) if r else None


def save_workflow(cid, recorded_by, status, department, assignee, priority, due_date, resolution, note, fallback_user="sistem"):
    ensure_workflow_table()
    now = datetime.now().isoformat(timespec="seconds")
    cid_int = int(cid)
    rec_by = (recorded_by or "").strip() or (fallback_user or "sistem")
    dept_clean = (department or "Atanmadı").strip() or "Atanmadı"
    assignee_clean = (assignee or "").strip()
    due_clean = (due_date or "").strip()
    res_clean = (resolution or "").strip()
    note_clean = (note or "").strip()
    status_clean = (status or "Yeni").strip()
    prio_clean = (priority or "Orta").strip()

    with db() as c:
        existing = c.execute("SELECT opened_at FROM complaint_workflows WHERE complaint_id=?", (cid_int,)).fetchone()
        is_first_open = existing is None
        opened_at = existing["opened_at"] if (existing and existing["opened_at"]) else now

        c.execute("""
            INSERT INTO complaint_workflows
            (complaint_id, is_open, recorded_by, status, department, assignee, priority, due_date, resolution, last_note, opened_at, updated_at)
            VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(complaint_id) DO UPDATE SET
                is_open=1,
                recorded_by=excluded.recorded_by,
                status=excluded.status,
                department=excluded.department,
                assignee=excluded.assignee,
                priority=excluded.priority,
                due_date=excluded.due_date,
                resolution=excluded.resolution,
                last_note=excluded.last_note,
                updated_at=excluded.updated_at
        """, (cid_int, rec_by, status_clean, dept_clean, assignee_clean, prio_clean, due_clean, res_clean, note_clean, opened_at, now))

        owner_display = assignee_clean or (dept_clean if dept_clean != "Atanmadı" else None)
        closed_ts = now if status_clean == "Kapalı" else None
        if owner_display and res_clean:
            c.execute(
                "UPDATE complaints SET status=?, owner=?, priority=?, action_plan=?, updated_at=?, closed_at=? WHERE id=?",
                (status_clean, owner_display, prio_clean, res_clean, now, closed_ts, cid_int),
            )
        elif owner_display:
            c.execute(
                "UPDATE complaints SET status=?, owner=?, priority=?, updated_at=?, closed_at=? WHERE id=?",
                (status_clean, owner_display, prio_clean, now, closed_ts, cid_int),
            )
        elif res_clean:
            c.execute(
                "UPDATE complaints SET status=?, priority=?, action_plan=?, updated_at=?, closed_at=? WHERE id=?",
                (status_clean, prio_clean, res_clean, now, closed_ts, cid_int),
            )
        else:
            c.execute(
                "UPDATE complaints SET status=?, priority=?, updated_at=?, closed_at=? WHERE id=?",
                (status_clean, prio_clean, now, closed_ts, cid_int),
            )

        event_title = "İş akışı açıldı" if is_first_open else "İş akışı güncellendi"
        detail_parts = [
            f"Durum: {status_clean}",
            f"Departman: {dept_clean}",
            f"Atanan: {assignee_clean or '-'}",
            f"Öncelik: {prio_clean}",
            f"Hedef Tarih: {due_clean or 'Belirlenmedi'}",
        ]
        if res_clean:
            detail_parts.append(f"Çözüm: {res_clean[:140]}{'...' if len(res_clean) > 140 else ''}")
        if note_clean:
            detail_parts.append(f"Not: {note_clean[:160]}{'...' if len(note_clean) > 160 else ''}")
        log(c, cid_int, rec_by, event_title, " | ".join(detail_parts))

    record_last_update(event_title)
    return is_first_open