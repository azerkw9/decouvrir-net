"""Couche base de données SQLite et authentification par téléphone pour decouvrir.net."""


from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "jumia_promotions.db"

SESSION_TTL_DAYS = 14
OTP_TTL_MINUTES = 10


class LocalizedError(ValueError):
    """Erreur avec message bilingue FR / AR."""

    def __init__(self, fr: str, ar: str) -> None:
        super().__init__(fr)
        self.fr = fr
        self.ar = ar

    def for_lang(self, lang: str = "fr") -> str:
        return self.ar if lang == "ar" else self.fr


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utc_now().isoformat()


def get_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(db_path: Path | str = DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                phone TEXT NOT NULL UNIQUE,
                city TEXT NOT NULL DEFAULT 'Casablanca',
                password_hash TEXT NOT NULL,
                password_salt TEXT NOT NULL,
                password_plain TEXT NOT NULL DEFAULT '',
                is_verified INTEGER NOT NULL DEFAULT 0,
                is_admin INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                last_login_at TEXT
            );

            CREATE TABLE IF NOT EXISTS otp_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT NOT NULL,
                code TEXT NOT NULL,
                purpose TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_otp_phone_purpose
                ON otp_codes (phone, purpose, used);

            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_user
                ON sessions (user_id);

            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id TEXT UNIQUE,
                title TEXT NOT NULL,
                title_ar TEXT NOT NULL DEFAULT '',
                brand TEXT NOT NULL,
                category TEXT NOT NULL,
                promo_price REAL NOT NULL,
                original_price REAL NOT NULL,
                discount_percent INTEGER NOT NULL,
                rating REAL NOT NULL DEFAULT 4.5,
                reviews_count INTEGER NOT NULL DEFAULT 0,
                image_url TEXT NOT NULL,
                fallback_image TEXT NOT NULL,
                product_url TEXT NOT NULL,
                is_flash_sale INTEGER NOT NULL DEFAULT 0,
                is_express INTEGER NOT NULL DEFAULT 0,
                is_official_store INTEGER NOT NULL DEFAULT 0,
                stock_left INTEGER,
                stock_total INTEGER,
                description TEXT NOT NULL DEFAULT '',
                description_ar TEXT NOT NULL DEFAULT '',
                highlights_json TEXT NOT NULL DEFAULT '[]',
                highlights_ar_json TEXT NOT NULL DEFAULT '[]',
                source TEXT NOT NULL DEFAULT 'curated',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_products_category
                ON products (category);

            CREATE INDEX IF NOT EXISTS idx_products_discount
                ON products (discount_percent DESC);

            CREATE TABLE IF NOT EXISTS favorites (
                user_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (user_id, product_id),
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sync_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                status TEXT NOT NULL,
                items_synced INTEGER NOT NULL DEFAULT 0,
                message TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )

        # Migrations douces si une ancienne base existe déjà
        existing_user_cols = {
            r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()
        }
        if "is_admin" not in existing_user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0")
        if "password_plain" not in existing_user_cols:
            conn.execute(
                "ALTER TABLE users ADD COLUMN password_plain TEXT NOT NULL DEFAULT ''"
            )

        existing_cols = {
            r["name"] for r in conn.execute("PRAGMA table_info(products)").fetchall()
        }
        for col, ddl in [
            ("title_ar", "ALTER TABLE products ADD COLUMN title_ar TEXT NOT NULL DEFAULT ''"),
            ("description_ar", "ALTER TABLE products ADD COLUMN description_ar TEXT NOT NULL DEFAULT ''"),
            ("highlights_ar_json", "ALTER TABLE products ADD COLUMN highlights_ar_json TEXT NOT NULL DEFAULT '[]'"),
        ]:
            if col not in existing_cols:
                conn.execute(ddl)


def normalize_phone(raw_phone: str, country_code: str = "+212") -> str:
    """Normalise les numéros marocains et internationaux au format E.164."""
    cleaned = re.sub(r"[\s\-\(\)\.]", "", (raw_phone or "").strip())
    if not cleaned:
        raise LocalizedError(
            "Le numéro de téléphone est obligatoire.",
            "رقم الهاتف مطلوب.",
        )

    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]

    if cleaned.startswith("+"):
        if cleaned.startswith("+2120") and len(cleaned) == 14:
            cleaned = "+212" + cleaned[5:]
        digits = cleaned[1:]
        if not digits.isdigit() or not (8 <= len(digits) <= 15):
            raise LocalizedError(
                "Veuillez saisir un numéro de téléphone international valide.",
                "يرجى إدخال رقم هاتف دولي صالح.",
            )
        if cleaned.startswith("+212"):
            local = cleaned[4:]
            if len(local) != 9 or local[0] not in {"5", "6", "7"}:
                raise LocalizedError(
                    "Un numéro marocain doit contenir 9 chiffres après +212 (commençant par 5, 6 ou 7).",
                    "يجب أن يحتوي الرقم المغربي على 9 أرقام بعد +212 (تبدأ بـ 5 أو 6 أو 7).",
                )
        return cleaned

    prefix = re.sub(r"[^\d+]", "", (country_code or "+212").strip())
    if not prefix.startswith("+"):
        prefix = "+" + prefix

    if not cleaned.isdigit():
        raise LocalizedError(
            "Le numéro de téléphone ne peut contenir que des chiffres.",
            "يجب أن يحتوي رقم الهاتف على أرقام فقط.",
        )

    if prefix == "+212":
        if cleaned.startswith("212") and len(cleaned) == 12:
            local = cleaned[3:]
        elif cleaned.startswith("0") and len(cleaned) == 10:
            local = cleaned[1:]
        else:
            local = cleaned
        if len(local) != 9 or local[0] not in {"5", "6", "7"}:
            raise LocalizedError(
                "Saisissez un numéro marocain valide (ex : 06 12 34 56 78 ou +212 6 12 34 56 78).",
                "أدخل رقم هاتف مغربي صالح (مثال: 06 12 34 56 78 أو ‎+212 6 12 34 56 78).",
            )
        return f"+212{local}"

    local = cleaned.lstrip("0")
    full = f"{prefix}{local}"
    digits = full[1:]
    if not digits.isdigit() or not (8 <= len(digits) <= 15):
        raise LocalizedError(
            "Veuillez saisir un numéro de téléphone valide.",
            "يرجى إدخال رقم هاتف صالح.",
        )
    return full


def format_phone_display(phone: str) -> str:
    if phone.startswith("+212") and len(phone) == 13:
        local = phone[4:]
        return f"+212 {local[0]} {local[1:3]} {local[3:5]} {local[5:7]} {local[7:9]}"
    return phone


def hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    """Mots de passe stockés en clair (chiffrement désactivé — projet scolaire)."""
    return password, ""


def verify_password(password: str, expected_hash: str, salt_hex: str) -> bool:
    """Compare le mot de passe en clair (nouveaux comptes) ou l'ancien hash scrypt.

    Le chiffrement est désactivé pour ce projet scolaire, mais on garde la
    vérification scrypt pour les comptes créés avant ce changement.
    """
    if hmac.compare_digest(password, expected_hash):
        return True
    # Anciens comptes : hash scrypt + sel valide.
    if salt_hex and len(salt_hex) >= 32 and len(expected_hash) >= 64:
        try:
            derived = hashlib.scrypt(
                password.encode("utf-8"),
                salt=bytes.fromhex(salt_hex),
                n=2**14,
                r=8,
                p=1,
                dklen=32,
            )
        except (ValueError, TypeError):
            return False
        return hmac.compare_digest(derived.hex(), expected_hash)
    return False


def generate_otp(phone: str, purpose: str, db_path: Path | str = DB_PATH) -> str:
    code = f"{secrets.randbelow(900000) + 100000}"
    now = utc_now()
    expires = now + timedelta(minutes=OTP_TTL_MINUTES)
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE otp_codes SET used = 1 WHERE phone = ? AND purpose = ? AND used = 0",
            (phone, purpose),
        )
        conn.execute(
            """
            INSERT INTO otp_codes (phone, code, purpose, expires_at, used, created_at)
            VALUES (?, ?, ?, ?, 0, ?)
            """,
            (phone, code, purpose, expires.isoformat(), now.isoformat()),
        )
    return code


def verify_otp(phone: str, code: str, purpose: str, db_path: Path | str = DB_PATH) -> bool:
    clean_code = re.sub(r"\s+", "", (code or "").strip())
    if not clean_code:
        return False
    now_iso = iso_now()
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, code, expires_at FROM otp_codes
            WHERE phone = ? AND purpose = ? AND used = 0
            ORDER BY id DESC LIMIT 1
            """,
            (phone, purpose),
        ).fetchone()
        if not row:
            return False
        if row["expires_at"] < now_iso:
            return False
        if not hmac.compare_digest(row["code"], clean_code):
            return False
        conn.execute("UPDATE otp_codes SET used = 1 WHERE id = ?", (row["id"],))
        return True


def create_user(
    full_name: str,
    phone: str,
    password: str,
    city: str = "Casablanca",
    db_path: Path | str = DB_PATH,
) -> dict[str, Any]:
    pwd_hash, pwd_salt = hash_password(password)
    now = iso_now()
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id, is_verified FROM users WHERE phone = ?", (phone,)
        ).fetchone()
        if existing:
            if existing["is_verified"]:
                raise LocalizedError(
                    "Un compte existe déjà avec ce numéro de téléphone. Veuillez vous connecter.",
                    "يوجد حساب مسجل مسبقاً بهذا الرقم. يرجى تسجيل الدخول.",
                )
            conn.execute(
                """
                UPDATE users
                SET full_name = ?, city = ?, password_hash = ?, password_salt = ?,
                    password_plain = ?, created_at = ?
                WHERE id = ?
                """,
                (full_name, city, pwd_hash, pwd_salt, password, now, existing["id"]),
            )
            user_id = existing["id"]
        else:
            cur = conn.execute(
                """
                INSERT INTO users (
                    full_name, phone, city, password_hash, password_salt,
                    password_plain, is_verified, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (full_name, phone, city, pwd_hash, pwd_salt, password, now),
            )
            user_id = cur.lastrowid

        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return serialize_user(row)


def mark_user_verified(phone: str, db_path: Path | str = DB_PATH) -> dict[str, Any] | None:
    now = iso_now()
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE users SET is_verified = 1, last_login_at = ? WHERE phone = ?",
            (now, phone),
        )
        row = conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
    return serialize_user(row) if row else None


def get_user_by_phone(phone: str, db_path: Path | str = DB_PATH) -> sqlite3.Row | None:
    with get_connection(db_path) as conn:
        return conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()


def update_user_profile(
    user_id: int, full_name: str, city: str, db_path: Path | str = DB_PATH
) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE users SET full_name = ?, city = ? WHERE id = ?",
            (full_name, city, user_id),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return serialize_user(row) if row else None


def create_session(user_id: int, db_path: Path | str = DB_PATH) -> str:
    token = secrets.token_urlsafe(32)
    now = utc_now()
    expires = now + timedelta(days=SESSION_TTL_DAYS)
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE users SET last_login_at = ? WHERE id = ?",
            (now.isoformat(), user_id),
        )
        conn.execute(
            "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token, user_id, now.isoformat(), expires.isoformat()),
        )
    return token


def get_session_user(token: str | None, db_path: Path | str = DB_PATH) -> dict[str, Any] | None:
    if not token:
        return None
    now_iso = iso_now()
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT u.*, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (token,),
        ).fetchone()
        if not row:
            return None
        if row["expires_at"] < now_iso:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            return None
        fav_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM favorites WHERE user_id = ?", (row["id"],)
        ).fetchone()["cnt"]
    user = serialize_user(row)
    user["favorites_count"] = fav_count
    return user


def delete_session(token: str | None, db_path: Path | str = DB_PATH) -> None:
    if not token:
        return
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


def serialize_user(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "phone": row["phone"],
        "phone_display": format_phone_display(row["phone"]),
        "city": row["city"],
        "is_verified": bool(row["is_verified"]),
        "is_admin": bool(row["is_admin"]),
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
    }


def ensure_default_admin(db_path: Path | str = DB_PATH) -> dict[str, Any]:
    """Crée un compte administrateur par défaut s'il n'en existe aucun."""
    admin_phone = normalize_phone(os.environ.get("ADMIN_PHONE", "+212600000000"), "+212")
    admin_password = os.environ.get("ADMIN_PASSWORD", "admin1234")
    admin_name = os.environ.get("ADMIN_NAME", "Administrateur")
    now = iso_now()

    with get_connection(db_path) as conn:
        existing_admin = conn.execute(
            "SELECT * FROM users WHERE is_admin = 1 ORDER BY id ASC LIMIT 1"
        ).fetchone()
        if existing_admin:
            return serialize_user(existing_admin)

        existing_phone = conn.execute(
            "SELECT * FROM users WHERE phone = ?", (admin_phone,)
        ).fetchone()
        if existing_phone:
            conn.execute(
                "UPDATE users SET is_admin = 1, is_verified = 1 WHERE id = ?",
                (existing_phone["id"],),
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (existing_phone["id"],)).fetchone()
            return serialize_user(row)

        pwd_hash, pwd_salt = hash_password(admin_password)
        cur = conn.execute(
            """
            INSERT INTO users (
                full_name, phone, city, password_hash, password_salt,
                password_plain, is_verified, is_admin, created_at
            )
            VALUES (?, ?, 'Casablanca', ?, ?, ?, 1, 1, ?)
            """,
            (admin_name, admin_phone, pwd_hash, pwd_salt, admin_password, now),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
    return serialize_user(row)


def list_users_admin(
    search: str = "",
    status: str = "all",
    db_path: Path | str = DB_PATH,
) -> dict[str, Any]:
    now_iso = iso_now()
    with get_connection(db_path) as conn:
        clauses = ["1=1"]
        params: list[Any] = []

        if search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(u.full_name LIKE ? OR u.phone LIKE ? OR u.city LIKE ?)")
            params.extend([like, like, like])

        if status == "verified":
            clauses.append("u.is_verified = 1")
        elif status == "unverified":
            clauses.append("u.is_verified = 0")
        elif status == "admin":
            clauses.append("u.is_admin = 1")

        rows = conn.execute(
            f"""
            SELECT
                u.*,
                (SELECT COUNT(*) FROM favorites f WHERE f.user_id = u.id) AS favorites_count,
                (SELECT COUNT(*) FROM sessions s WHERE s.user_id = u.id AND s.expires_at >= ?) AS active_sessions
            FROM users u
            WHERE {' AND '.join(clauses)}
            ORDER BY u.created_at DESC, u.id DESC
            """,
            [now_iso, *params],
        ).fetchall()

        stats_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_users,
                COALESCE(SUM(CASE WHEN is_verified = 1 THEN 1 ELSE 0 END), 0) AS verified_users,
                COALESCE(SUM(CASE WHEN is_verified = 0 THEN 1 ELSE 0 END), 0) AS unverified_users,
                COALESCE(SUM(CASE WHEN is_admin = 1 THEN 1 ELSE 0 END), 0) AS admin_users
            FROM users
            """
        ).fetchone()
        sessions_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM sessions WHERE expires_at >= ?", (now_iso,)
        ).fetchone()

    users = []
    for r in rows:
        item = serialize_user(r)
        item["favorites_count"] = r["favorites_count"]
        item["active_sessions"] = r["active_sessions"]
        item["password_plain"] = r["password_plain"] or ""
        users.append(item)

    return {
        "users": users,
        "count": len(users),
        "stats": {
            "total_users": stats_row["total_users"],
            "verified_users": stats_row["verified_users"],
            "unverified_users": stats_row["unverified_users"],
            "admin_users": stats_row["admin_users"],
            "active_sessions": sessions_row["cnt"],
        },
    }


def admin_verify_user(user_id: int, db_path: Path | str = DB_PATH) -> dict[str, Any]:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise LocalizedError("Utilisateur introuvable.", "المستخدم غير موجود.")
        conn.execute("UPDATE users SET is_verified = 1 WHERE id = ?", (user_id,))
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return serialize_user(updated)


def admin_set_role(
    user_id: int, is_admin: bool, acting_user_id: int, db_path: Path | str = DB_PATH
) -> dict[str, Any]:
    if user_id == acting_user_id and not is_admin:
        raise LocalizedError(
            "Vous ne pouvez pas retirer vos propres droits administrateur.",
            "لا يمكنك إزالة صلاحيات المشرف من حسابك الخاص.",
        )
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise LocalizedError("Utilisateur introuvable.", "المستخدم غير موجود.")
        conn.execute(
            "UPDATE users SET is_admin = ? WHERE id = ?",
            (1 if is_admin else 0, user_id),
        )
        updated = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return serialize_user(updated)


def admin_delete_user(user_id: int, acting_user_id: int, db_path: Path | str = DB_PATH) -> None:
    if user_id == acting_user_id:
        raise LocalizedError(
            "Vous ne pouvez pas supprimer votre propre compte administrateur.",
            "لا يمكنك حذف حساب المشرف الخاص بك.",
        )
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            raise LocalizedError("Utilisateur introuvable.", "المستخدم غير موجود.")
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


def upsert_products(items: list[dict[str, Any]], db_path: Path | str = DB_PATH) -> int:
    now = iso_now()
    count = 0
    with get_connection(db_path) as conn:
        for item in items:
            promo_price = float(item["promo_price"])
            original_price = float(item["original_price"])
            if original_price <= promo_price:
                original_price = round(promo_price * 1.25, 2)
            discount = int(
                item.get("discount_percent")
                or round((1 - promo_price / original_price) * 100)
            )
            highlights = json.dumps(item.get("highlights") or [], ensure_ascii=False)
            highlights_ar = json.dumps(
                item.get("highlights_ar") or item.get("highlights") or [],
                ensure_ascii=False,
            )
            conn.execute(
                """
                INSERT INTO products (
                    external_id, title, title_ar, brand, category, promo_price, original_price,
                    discount_percent, rating, reviews_count, image_url, fallback_image,
                    product_url, is_flash_sale, is_express, is_official_store,
                    stock_left, stock_total, description, description_ar,
                    highlights_json, highlights_ar_json, source,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(external_id) DO UPDATE SET
                    title = excluded.title,
                    title_ar = excluded.title_ar,
                    brand = excluded.brand,
                    category = excluded.category,
                    promo_price = excluded.promo_price,
                    original_price = excluded.original_price,
                    discount_percent = excluded.discount_percent,
                    rating = excluded.rating,
                    reviews_count = excluded.reviews_count,
                    image_url = excluded.image_url,
                    fallback_image = excluded.fallback_image,
                    product_url = excluded.product_url,
                    is_flash_sale = excluded.is_flash_sale,
                    is_express = excluded.is_express,
                    is_official_store = excluded.is_official_store,
                    stock_left = excluded.stock_left,
                    stock_total = excluded.stock_total,
                    description = excluded.description,
                    description_ar = excluded.description_ar,
                    highlights_json = excluded.highlights_json,
                    highlights_ar_json = excluded.highlights_ar_json,
                    source = excluded.source,
                    updated_at = excluded.updated_at
                """,
                (
                    item["external_id"],
                    item["title"],
                    item.get("title_ar") or item["title"],
                    item["brand"],
                    item["category"],
                    promo_price,
                    original_price,
                    max(1, min(95, discount)),
                    float(item.get("rating", 4.5)),
                    int(item.get("reviews_count", 0)),
                    item["image_url"],
                    item["fallback_image"],
                    item["product_url"],
                    1 if item.get("is_flash_sale") else 0,
                    1 if item.get("is_express") else 0,
                    1 if item.get("is_official_store") else 0,
                    item.get("stock_left"),
                    item.get("stock_total"),
                    item.get("description", ""),
                    item.get("description_ar") or item.get("description", ""),
                    highlights,
                    highlights_ar,
                    item.get("source", "curated"),
                    now,
                    now,
                ),
            )
            count += 1
    return count


def serialize_product(row: sqlite3.Row, favorite_ids: set[int] | None = None) -> dict[str, Any]:
    promo = float(row["promo_price"])
    original = float(row["original_price"])
    savings = round(max(0.0, original - promo), 2)
    try:
        highlights = json.loads(row["highlights_json"] or "[]")
    except json.JSONDecodeError:
        highlights = []
    try:
        highlights_ar = json.loads(row["highlights_ar_json"] or "[]")
    except json.JSONDecodeError:
        highlights_ar = highlights
    return {
        "id": row["id"],
        "external_id": row["external_id"],
        "title": row["title"],
        "title_ar": row["title_ar"] or row["title"],
        "brand": row["brand"],
        "category": row["category"],
        "promo_price": promo,
        "original_price": original,
        "savings": savings,
        "discount_percent": row["discount_percent"],
        "rating": row["rating"],
        "reviews_count": row["reviews_count"],
        "image_url": row["image_url"],
        "fallback_image": row["fallback_image"],
        "product_url": row["product_url"],
        "is_flash_sale": bool(row["is_flash_sale"]),
        "is_express": bool(row["is_express"]),
        "is_official_store": bool(row["is_official_store"]),
        "stock_left": row["stock_left"],
        "stock_total": row["stock_total"],
        "description": row["description"],
        "description_ar": row["description_ar"] or row["description"],
        "highlights": highlights,
        "highlights_ar": highlights_ar or highlights,
        "source": row["source"],
        "updated_at": row["updated_at"],
        "is_favorite": row["id"] in favorite_ids if favorite_ids is not None else False,
    }


def query_products(
    user_id: int,
    *,
    search: str = "",
    category: str = "",
    min_discount: int = 0,
    min_price: float | None = None,
    max_price: float | None = None,
    flash_only: bool = False,
    express_only: bool = False,
    favorites_only: bool = False,
    sort_by: str = "discount_desc",
    db_path: Path | str = DB_PATH,
) -> dict[str, Any]:
    with get_connection(db_path) as conn:
        fav_rows = conn.execute(
            "SELECT product_id FROM favorites WHERE user_id = ?", (user_id,)
        ).fetchall()
        favorite_ids = {r["product_id"] for r in fav_rows}

        clauses = ["1=1"]
        params: list[Any] = []

        if search.strip():
            like = f"%{search.strip()}%"
            clauses.append(
                "(title LIKE ? OR title_ar LIKE ? OR brand LIKE ? OR category LIKE ? OR description LIKE ? OR description_ar LIKE ?)"
            )
            params.extend([like, like, like, like, like, like])

        if category and category.lower() != "all":
            clauses.append("category = ?")
            params.append(category)

        if min_discount > 0:
            clauses.append("discount_percent >= ?")
            params.append(min_discount)

        if min_price is not None:
            clauses.append("promo_price >= ?")
            params.append(min_price)

        if max_price is not None:
            clauses.append("promo_price <= ?")
            params.append(max_price)

        if flash_only:
            clauses.append("is_flash_sale = 1")

        if express_only:
            clauses.append("is_express = 1")

        if favorites_only:
            clauses.append("id IN (SELECT product_id FROM favorites WHERE user_id = ?)")
            params.append(user_id)

        order_map = {
            "discount_desc": "discount_percent DESC, is_flash_sale DESC, promo_price ASC",
            "price_asc": "promo_price ASC, discount_percent DESC",
            "price_desc": "promo_price DESC, discount_percent DESC",
            "rating_desc": "rating DESC, reviews_count DESC",
            "flash_first": "is_flash_sale DESC, discount_percent DESC",
            "newest": "updated_at DESC, id DESC",
        }
        order_sql = order_map.get(sort_by, order_map["discount_desc"])

        rows = conn.execute(
            f"SELECT * FROM products WHERE {' AND '.join(clauses)} ORDER BY {order_sql}",
            params,
        ).fetchall()

        cat_rows = conn.execute(
            "SELECT category, COUNT(*) AS cnt FROM products GROUP BY category ORDER BY cnt DESC"
        ).fetchall()
        stats_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_deals,
                COALESCE(ROUND(AVG(discount_percent)), 0) AS avg_discount,
                COALESCE(MAX(discount_percent), 0) AS max_discount,
                COALESCE(SUM(CASE WHEN is_flash_sale = 1 THEN 1 ELSE 0 END), 0) AS flash_count
            FROM products
            """
        ).fetchone()
        last_sync = conn.execute(
            "SELECT * FROM sync_logs ORDER BY id DESC LIMIT 1"
        ).fetchone()

    products = [serialize_product(r, favorite_ids) for r in rows]
    total_saved_favorites = 0.0
    if favorite_ids:
        with get_connection(db_path) as conn:
            fav_sum = conn.execute(
                """
                SELECT COALESCE(SUM(original_price - promo_price), 0) AS total_savings
                FROM products
                WHERE id IN (SELECT product_id FROM favorites WHERE user_id = ?)
                """,
                (user_id,),
            ).fetchone()
            total_saved_favorites = round(float(fav_sum["total_savings"]), 2)

    return {
        "products": products,
        "count": len(products),
        "categories": [{"name": r["category"], "count": r["cnt"]} for r in cat_rows],
        "stats": {
            "total_deals": stats_row["total_deals"],
            "avg_discount": int(stats_row["avg_discount"]),
            "max_discount": int(stats_row["max_discount"]),
            "flash_count": stats_row["flash_count"],
            "favorites_count": len(favorite_ids),
            "favorites_savings": total_saved_favorites,
        },
        "last_sync": dict(last_sync) if last_sync else None,
    }


def get_public_teaser_stats(db_path: Path | str = DB_PATH) -> dict[str, Any]:
    with get_connection(db_path) as conn:
        stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_deals,
                COALESCE(MAX(discount_percent), 0) AS max_discount,
                COALESCE(SUM(CASE WHEN is_flash_sale = 1 THEN 1 ELSE 0 END), 0) AS flash_count,
                COUNT(DISTINCT category) AS categories_count
            FROM products
            """
        ).fetchone()
        members = conn.execute("SELECT COUNT(*) AS cnt FROM users WHERE is_verified = 1").fetchone()
    return {
        "total_deals": stats["total_deals"],
        "max_discount": int(stats["max_discount"]),
        "flash_count": stats["flash_count"],
        "categories_count": stats["categories_count"],
        "members_count": members["cnt"],
    }


def toggle_favorite(user_id: int, product_id: int, db_path: Path | str = DB_PATH) -> bool:
    with get_connection(db_path) as conn:
        exists_prod = conn.execute("SELECT 1 FROM products WHERE id = ?", (product_id,)).fetchone()
        if not exists_prod:
            raise LocalizedError("Produit introuvable.", "المنتج غير موجود.")
        existing = conn.execute(
            "SELECT 1 FROM favorites WHERE user_id = ? AND product_id = ?",
            (user_id, product_id),
        ).fetchone()
        if existing:
            conn.execute(
                "DELETE FROM favorites WHERE user_id = ? AND product_id = ?",
                (user_id, product_id),
            )
            return False
        conn.execute(
            "INSERT INTO favorites (user_id, product_id, created_at) VALUES (?, ?, ?)",
            (user_id, product_id, iso_now()),
        )
        return True


def log_sync(
    source: str, status: str, items_synced: int, message: str, db_path: Path | str = DB_PATH
) -> dict[str, Any]:
    now = iso_now()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO sync_logs (source, status, items_synced, message, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (source, status, items_synced, message, now),
        )
        row = conn.execute("SELECT * FROM sync_logs WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)
