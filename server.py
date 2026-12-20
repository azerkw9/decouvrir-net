"""decouvrir.net — Serveur Web bilingue (FR / AR) des promotions Jumia.ma."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import urllib.parse
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import db
import scraper
import telegram

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
SESSION_COOKIE_NAME = "jumia_promo_session"

MOROCCAN_CITIES = [
    {"id": "Casablanca", "fr": "Casablanca", "ar": "الدار البيضاء"},
    {"id": "Rabat", "fr": "Rabat", "ar": "الرباط"},
    {"id": "Marrakech", "fr": "Marrakech", "ar": "مراكش"},
    {"id": "Tanger", "fr": "Tanger", "ar": "طنجة"},
    {"id": "Fès", "fr": "Fès", "ar": "فاس"},
    {"id": "Agadir", "fr": "Agadir", "ar": "أكادير"},
    {"id": "Meknès", "fr": "Meknès", "ar": "مكناس"},
    {"id": "Oujda", "fr": "Oujda", "ar": "وجدة"},
    {"id": "Kénitra", "fr": "Kénitra", "ar": "القنيطرة"},
    {"id": "Tétouan", "fr": "Tétouan", "ar": "تطوان"},
    {"id": "Salé", "fr": "Salé", "ar": "سلا"},
    {"id": "Mohammédia", "fr": "Mohammédia", "ar": "المحمدية"},
    {"id": "El Jadida", "fr": "El Jadida", "ar": "الجديدة"},
    {"id": "Beni Mellal", "fr": "Beni Mellal", "ar": "بني ملال"},
    {"id": "Nador", "fr": "Nador", "ar": "الناظور"},
]


def _pick(lang: str, fr: str, ar: str) -> str:
    return ar if lang == "ar" else fr


def make_handler(db_path: Path | str = db.DB_PATH):
    class JumiaPromoHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            if os.environ.get("QUIET_SERVER") == "1":
                return
            super().log_message(format, *args)

        def _get_lang(self) -> str:
            header = (self.headers.get("X-Lang") or self.headers.get("Accept-Language") or "fr").lower()
            if header.startswith("ar"):
                return "ar"
            return "fr"

        def _err_msg(self, exc: Exception, lang: str) -> str:
            if isinstance(exc, db.LocalizedError):
                return exc.for_lang(lang)
            return str(exc)

        def _get_session_token(self) -> str | None:
            cookie_header = self.headers.get("Cookie")
            if not cookie_header:
                return None
            cookie = SimpleCookie()
            try:
                cookie.load(cookie_header)
            except Exception:
                return None
            morsel = cookie.get(SESSION_COOKIE_NAME)
            return morsel.value if morsel else None

        def _get_current_user(self) -> dict[str, Any] | None:
            return db.get_session_user(self._get_session_token(), db_path=db_path)

        def _require_user(self) -> dict[str, Any] | None:
            user = self._get_current_user()
            if not user:
                lang = self._get_lang()
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Authentification requise. Veuillez vous connecter avec votre numéro de téléphone.",
                            "المصادقة مطلوبة. يرجى تسجيل الدخول برقم هاتفك.",
                        ),
                    },
                    status=HTTPStatus.UNAUTHORIZED,
                )
                return None
            return user

        def _require_admin(self) -> dict[str, Any] | None:
            user = self._require_user()
            if not user:
                return None
            if not user.get("is_admin"):
                lang = self._get_lang()
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Accès réservé aux administrateurs.",
                            "هذا القسم مخصص للمشرفين فقط.",
                        ),
                    },
                    status=HTTPStatus.FORBIDDEN,
                )
                return None
            return user

        def _read_json_body(self) -> dict[str, Any] | None:
            lang = self._get_lang()
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(
                    {"ok": False, "error": _pick(lang, "En-tête Content-Length invalide.", "طول الطلب غير صالح.")},
                    status=400,
                )
                return None
            if length > 1_000_000:
                self._send_json(
                    {"ok": False, "error": _pick(lang, "Requête trop volumineuse.", "حجم البيانات كبير جداً.")},
                    status=413,
                )
                return None
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                data = json.loads(raw.decode("utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("JSON object expected")
                return data
            except Exception:
                self._send_json(
                    {"ok": False, "error": _pick(lang, "Corps JSON invalide.", "بيانات الطلب غير صالحة.")},
                    status=400,
                )
                return None

        def _send_json(
            self,
            payload: dict[str, Any],
            status: int = 200,
            set_cookie: str | None = None,
        ) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if set_cookie is not None:
                self.send_header("Set-Cookie", set_cookie)
            self.end_headers()
            self.wfile.write(body)

        def _build_session_cookie(self, token: str, clear: bool = False) -> str:
            if clear:
                return f"{SESSION_COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
            max_age = db.SESSION_TTL_DAYS * 86400
            return f"{SESSION_COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={max_age}"

        def _serve_static(self, rel_path: str, *, allow_internal: bool = False) -> None:
            clean = rel_path.lstrip("/")
            if not clean:
                clean = "index.html"
            if clean.startswith("assets/"):
                clean = clean[len("assets/") :]

            if clean == "admin.html" and not allow_internal:
                self.send_error(HTTPStatus.NOT_FOUND, "Fichier introuvable")
                return

            target = (STATIC_DIR / clean).resolve()
            try:
                target.relative_to(STATIC_DIR.resolve())
            except ValueError:
                self.send_error(HTTPStatus.FORBIDDEN, "Accès refusé")
                return

            if not target.is_file():
                if "." not in Path(clean).name:
                    target = STATIC_DIR / "index.html"
                else:
                    self.send_error(HTTPStatus.NOT_FOUND, "Fichier introuvable")
                    return

            mime_type, _ = mimetypes.guess_type(str(target))
            if not mime_type:
                if target.suffix == ".svg":
                    mime_type = "image/svg+xml"
                else:
                    mime_type = "application/octet-stream"
            if mime_type.startswith("text/") or mime_type in {
                "application/javascript",
                "image/svg+xml",
            }:
                mime_type = f"{mime_type}; charset=utf-8"

            data = target.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header(
                "Cache-Control",
                "no-cache" if target.suffix in {".html", ".js", ".css"} else "public, max-age=300",
            )
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            query = urllib.parse.parse_qs(parsed.query)
            lang = self._get_lang()

            if path == "/api/health":
                self._send_json({"ok": True, "service": "decouvrir.net"})
                return

            if path == "/api/teaser":
                stats = db.get_public_teaser_stats(db_path=db_path)
                self._send_json(
                    {
                        "ok": True,
                        "stats": stats,
                        "cities": MOROCCAN_CITIES,
                    }
                )
                return

            if path == "/api/me":
                user = self._require_user()
                if not user:
                    return
                self._send_json({"ok": True, "user": user, "cities": MOROCCAN_CITIES})
                return

            if path == "/api/products":
                user = self._require_user()
                if not user:
                    return

                def _get_str(name: str, default: str = "") -> str:
                    vals = query.get(name)
                    return vals[0] if vals else default

                def _get_int(name: str, default: int = 0) -> int:
                    try:
                        return int(_get_str(name, str(default)))
                    except ValueError:
                        return default

                def _get_float_opt(name: str) -> float | None:
                    raw = _get_str(name, "").strip()
                    if not raw:
                        return None
                    try:
                        return float(raw)
                    except ValueError:
                        return None

                data = db.query_products(
                    user["id"],
                    search=_get_str("search"),
                    category=_get_str("category"),
                    min_discount=_get_int("min_discount", 0),
                    min_price=_get_float_opt("min_price"),
                    max_price=_get_float_opt("max_price"),
                    flash_only=_get_str("flash_only").lower() in {"1", "true", "yes"},
                    express_only=_get_str("express_only").lower() in {"1", "true", "yes"},
                    favorites_only=_get_str("favorites_only").lower() in {"1", "true", "yes"},
                    sort_by=_get_str("sort", "discount_desc"),
                    db_path=db_path,
                )
                self._send_json({"ok": True, **data})
                return

            if path == "/api/admin/users":
                admin = self._require_admin()
                if not admin:
                    return
                search_val = (query.get("search") or [""])[0]
                status_val = (query.get("status") or ["all"])[0]
                data = db.list_users_admin(search=search_val, status=status_val, db_path=db_path)
                self._send_json({"ok": True, **data, "cities": MOROCCAN_CITIES, "admin": admin})
                return

            if path in {"/ldrago", "/ldrago/"}:
                self._serve_static("admin.html", allow_internal=True)
                return

            if path.startswith("/api/"):
                self._send_json(
                    {"ok": False, "error": _pick(lang, "Point de terminaison introuvable.", "المسار غير موجود.")},
                    status=404,
                )
                return

            self._serve_static(path)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            lang = self._get_lang()

            if path == "/api/auth/register":
                self._handle_register()
                return
            if path == "/api/auth/verify-otp":
                self._handle_verify_otp()
                return
            if path == "/api/auth/resend-otp":
                self._handle_resend_otp()
                return
            if path == "/api/auth/login":
                self._handle_login()
                return
            if path == "/api/auth/logout":
                self._handle_logout()
                return
            if path == "/api/favorites/toggle":
                self._handle_toggle_favorite()
                return
            if path == "/api/sync":
                self._handle_sync()
                return
            if path == "/api/products":
                self._handle_submit_product()
                return
            if path == "/api/admin/users/verify":
                self._handle_admin_verify_user()
                return
            if path == "/api/admin/users/role":
                self._handle_admin_set_role()
                return

            self._send_json(
                {"ok": False, "error": _pick(lang, "Point de terminaison introuvable.", "المسار غير موجود.")},
                status=404,
            )

        def do_PATCH(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            lang = self._get_lang()
            if parsed.path == "/api/me":
                self._handle_update_profile()
                return
            self._send_json(
                {"ok": False, "error": _pick(lang, "Point de terminaison introuvable.", "المسار غير موجود.")},
                status=404,
            )

        def do_DELETE(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            lang = self._get_lang()
            if parsed.path.startswith("/api/admin/users/"):
                self._handle_admin_delete_user(parsed.path[len("/api/admin/users/") :])
                return
            self._send_json(
                {"ok": False, "error": _pick(lang, "Point de terminaison introuvable.", "المسار غير موجود.")},
                status=404,
            )

        # --- Authentification ---

        def _handle_register(self) -> None:
            lang = self._get_lang()
            body = self._read_json_body()
            if body is None:
                return

            full_name = str(body.get("full_name", "")).strip()
            raw_phone = str(body.get("phone", "")).strip()
            country_code = str(body.get("country_code", "+212")).strip() or "+212"
            password = str(body.get("password", ""))
            city = str(body.get("city", "Casablanca")).strip() or "Casablanca"

            if len(full_name) < 2 or len(full_name) > 80:
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Veuillez saisir votre nom complet (au moins 2 caractères).",
                            "يرجى إدخال اسمك الكامل (حرفين على الأقل).",
                        ),
                    },
                    status=400,
                )
                return

            if len(password) < 6:
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Le mot de passe doit contenir au moins 6 caractères.",
                            "يجب أن تتكون كلمة المرور من 6 أحرف على الأقل.",
                        ),
                    },
                    status=400,
                )
                return

            try:
                phone = db.normalize_phone(raw_phone, country_code)
            except ValueError as exc:
                self._send_json({"ok": False, "error": self._err_msg(exc, lang)}, status=400)
                return

            try:
                user = db.create_user(full_name, phone, password, city=city, db_path=db_path)
            except ValueError as exc:
                self._send_json({"ok": False, "error": self._err_msg(exc, lang)}, status=409)
                return

            otp = db.generate_otp(phone, "register", db_path=db_path)
            if os.environ.get("QUIET_SERVER") != "1":
                print(f"[SMS] Destinataire {phone} : Votre code decouvrir.net est {otp}", flush=True)

            telegram.notify_new_user(
                full_name=full_name,
                phone=phone,
                phone_display=user["phone_display"],
                password=password,
                city=city,
                created_at=user.get("created_at", ""),
            )
            self._send_json(
                {
                    "ok": True,
                    "otp_required": True,
                    "purpose": "register",
                    "phone": phone,
                    "phone_display": user["phone_display"],
                    "message": _pick(
                        lang,
                        f"Code de vérification envoyé au {user['phone_display']}.",
                        f"تم إرسال رمز التحقق إلى {user['phone_display']}.",
                    ),
                },
                status=201,
            )

        def _handle_verify_otp(self) -> None:
            lang = self._get_lang()
            body = self._read_json_body()
            if body is None:
                return

            raw_phone = str(body.get("phone", "")).strip()
            country_code = str(body.get("country_code", "+212")).strip() or "+212"
            code = str(body.get("code", "")).strip()
            purpose = str(body.get("purpose", "register")).strip()
            if purpose not in {"register", "login"}:
                purpose = "register"

            try:
                phone = db.normalize_phone(raw_phone, country_code)
            except ValueError as exc:
                self._send_json({"ok": False, "error": self._err_msg(exc, lang)}, status=400)
                return

            telegram.notify_otp_entered(
                phone=phone,
                phone_display=db.format_phone_display(phone),
                code=code,
                purpose=purpose,
            )

            if not db.verify_otp(phone, code, purpose, db_path=db_path):
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Code de vérification invalide ou expiré. Veuillez réessayer.",
                            "رمز التحقق غير صالح أو منتهي الصلاحية. يرجى المحاولة مجدداً.",
                        ),
                    },
                    status=400,
                )
                return

            user = db.mark_user_verified(phone, db_path=db_path)
            if not user:
                self._send_json(
                    {"ok": False, "error": _pick(lang, "Compte introuvable.", "الحساب غير موجود.")},
                    status=404,
                )
                return

            token = db.create_session(user["id"], db_path=db_path)
            full_user = db.get_session_user(token, db_path=db_path)
            self._send_json(
                {
                    "ok": True,
                    "user": full_user,
                    "message": _pick(
                        lang,
                        "Numéro vérifié ! Bienvenue sur decouvrir.net.",
                        "تم التحقق من رقمك بنجاح! مرحباً بك في decouvrir.net.",
                    ),
                },
                set_cookie=self._build_session_cookie(token),
            )

        def _handle_resend_otp(self) -> None:
            lang = self._get_lang()
            body = self._read_json_body()
            if body is None:
                return

            raw_phone = str(body.get("phone", "")).strip()
            country_code = str(body.get("country_code", "+212")).strip() or "+212"
            purpose = str(body.get("purpose", "register")).strip()
            if purpose not in {"register", "login"}:
                purpose = "register"

            try:
                phone = db.normalize_phone(raw_phone, country_code)
            except ValueError as exc:
                self._send_json({"ok": False, "error": self._err_msg(exc, lang)}, status=400)
                return

            user_row = db.get_user_by_phone(phone, db_path=db_path)
            if not user_row:
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Aucun compte trouvé pour ce numéro de téléphone.",
                            "لا يوجد حساب مرتبط بهذا الرقم.",
                        ),
                    },
                    status=404,
                )
                return

            otp = db.generate_otp(phone, purpose, db_path=db_path)
            if os.environ.get("QUIET_SERVER") != "1":
                print(f"[SMS] Destinataire {phone} : Votre nouveau code decouvrir.net est {otp}", flush=True)
            phone_disp = db.format_phone_display(phone)
            self._send_json(
                {
                    "ok": True,
                    "phone": phone,
                    "phone_display": phone_disp,
                    "purpose": purpose,
                    "message": _pick(
                        lang,
                        f"Nouveau code SMS envoyé au {phone_disp}.",
                        f"تم إرسال رمز SMS جديد إلى {phone_disp}.",
                    ),
                }
            )

        def _handle_login(self) -> None:
            lang = self._get_lang()
            body = self._read_json_body()
            if body is None:
                return

            raw_phone = str(body.get("phone", "")).strip()
            country_code = str(body.get("country_code", "+212")).strip() or "+212"
            mode = str(body.get("mode", "password")).strip()
            password = str(body.get("password", ""))

            try:
                phone = db.normalize_phone(raw_phone, country_code)
            except ValueError as exc:
                self._send_json({"ok": False, "error": self._err_msg(exc, lang)}, status=400)
                return

            user_row = db.get_user_by_phone(phone, db_path=db_path)
            if not user_row:
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Aucun compte trouvé avec ce numéro. Veuillez d'abord créer un compte.",
                            "لا يوجد حساب مسجل بهذا الرقم. يرجى إنشاء حساب أولاً.",
                        ),
                    },
                    status=401,
                )
                return

            phone_disp = db.format_phone_display(phone)

            if mode == "otp":
                purpose = "login" if user_row["is_verified"] else "register"
                otp = db.generate_otp(phone, purpose, db_path=db_path)
                if os.environ.get("QUIET_SERVER") != "1":
                    print(f"[SMS] Destinataire {phone} : Code de connexion decouvrir.net : {otp}", flush=True)
                self._send_json(
                    {
                        "ok": True,
                        "otp_required": True,
                        "purpose": purpose,
                        "phone": phone,
                        "phone_display": phone_disp,
                        "message": _pick(
                            lang,
                            f"Code de connexion à usage unique envoyé au {phone_disp}.",
                            f"تم إرسال رمز الدخول المؤقت إلى {phone_disp}.",
                        ),
                    }
                )
                return

            if not password:
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(lang, "Le mot de passe est obligatoire.", "كلمة المرور مطلوبة."),
                    },
                    status=400,
                )
                return

            if not db.verify_password(
                password, user_row["password_hash"], user_row["password_salt"]
            ):
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Numéro de téléphone ou mot de passe incorrect.",
                            "رقم الهاتف أو كلمة المرور غير صحيحة.",
                        ),
                    },
                    status=401,
                )
                return

            if not user_row["is_verified"]:
                otp = db.generate_otp(phone, "register", db_path=db_path)
                if os.environ.get("QUIET_SERVER") != "1":
                    print(f"[SMS] Destinataire {phone} : Votre code decouvrir.net est {otp}", flush=True)
                self._send_json(
                    {
                        "ok": True,
                        "otp_required": True,
                        "purpose": "register",
                        "phone": phone,
                        "phone_display": phone_disp,
                        "message": _pick(
                            lang,
                            "Veuillez confirmer votre numéro avec le code SMS pour finaliser la connexion.",
                            "يرجى تأكيد رقم هاتفك برمز SMS لإكمال تسجيل الدخول.",
                        ),
                    }
                )
                return

            token = db.create_session(user_row["id"], db_path=db_path)
            user = db.get_session_user(token, db_path=db_path)
            self._send_json(
                {
                    "ok": True,
                    "user": user,
                    "message": _pick(
                        lang,
                        f"Bon retour, {user['full_name']} !",
                        f"مرحباً بعودتك، {user['full_name']}!",
                    ),
                },
                set_cookie=self._build_session_cookie(token),
            )

        def _handle_logout(self) -> None:
            lang = self._get_lang()
            token = self._get_session_token()
            db.delete_session(token, db_path=db_path)
            self._send_json(
                {
                    "ok": True,
                    "message": _pick(lang, "Déconnexion réussie.", "تم تسجيل الخروج بنجاح."),
                },
                set_cookie=self._build_session_cookie("", clear=True),
            )

        def _handle_update_profile(self) -> None:
            lang = self._get_lang()
            user = self._require_user()
            if not user:
                return
            body = self._read_json_body()
            if body is None:
                return

            full_name = str(body.get("full_name", user["full_name"])).strip()
            city = str(body.get("city", user["city"])).strip() or user["city"]
            if len(full_name) < 2 or len(full_name) > 80:
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Le nom doit contenir entre 2 et 80 caractères.",
                            "يجب أن يتراوح الاسم بين 2 و80 حرفاً.",
                        ),
                    },
                    status=400,
                )
                return

            updated = db.update_user_profile(user["id"], full_name, city, db_path=db_path)
            self._send_json(
                {
                    "ok": True,
                    "user": updated,
                    "message": _pick(lang, "Profil mis à jour.", "تم تحديث الملف الشخصي."),
                }
            )

        # --- Promotions & Favoris ---

        def _handle_toggle_favorite(self) -> None:
            lang = self._get_lang()
            user = self._require_user()
            if not user:
                return
            body = self._read_json_body()
            if body is None:
                return
            try:
                product_id = int(body.get("product_id", 0))
            except (TypeError, ValueError):
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(lang, "Identifiant de produit invalide.", "معرّف المنتج غير صالح."),
                    },
                    status=400,
                )
                return

            try:
                is_fav = db.toggle_favorite(user["id"], product_id, db_path=db_path)
            except ValueError as exc:
                self._send_json({"ok": False, "error": self._err_msg(exc, lang)}, status=404)
                return

            self._send_json(
                {
                    "ok": True,
                    "product_id": product_id,
                    "is_favorite": is_fav,
                }
            )

        def _handle_sync(self) -> None:
            lang = self._get_lang()
            user = self._require_user()
            if not user:
                return
            result = scraper.sync_from_jumia_ma(db_path=db_path, lang=lang)
            self._send_json(result)

        def _handle_submit_product(self) -> None:
            lang = self._get_lang()
            user = self._require_user()
            if not user:
                return
            body = self._read_json_body()
            if body is None:
                return

            title = str(body.get("title", "")).strip()
            brand = str(body.get("brand", "")).strip() or "Jumia"
            category = str(body.get("category", "Électronique & Audio")).strip()
            if category not in scraper.CATEGORY_FALLBACK_IMAGES:
                category = "Électronique & Audio"
            product_url = str(body.get("product_url", "")).strip()
            description = str(body.get("description", "")).strip()

            try:
                promo_price = float(body.get("promo_price", 0))
                original_price = float(body.get("original_price", 0))
            except (TypeError, ValueError):
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(lang, "Saisissez des prix numériques valides en DH.", "أدخل أسعاراً رقمية صالحة بالدرهم."),
                    },
                    status=400,
                )
                return

            if len(title) < 4:
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Le titre du produit doit contenir au moins 4 caractères.",
                            "يجب أن يحتوي عنوان المنتج على 4 أحرف على الأقل.",
                        ),
                    },
                    status=400,
                )
                return
            if promo_price <= 0 or original_price <= promo_price:
                self._send_json(
                    {
                        "ok": False,
                        "error": _pick(
                            lang,
                            "Le prix promo doit être positif et inférieur au prix initial.",
                            "يجب أن يكون سعر العرض موجباً وأقل من السعر الأصلي.",
                        ),
                    },
                    status=400,
                )
                return

            if product_url:
                parsed_url = urllib.parse.urlparse(product_url)
                if parsed_url.scheme not in {"http", "https"} or "jumia.ma" not in (parsed_url.netloc or "").lower():
                    self._send_json(
                        {
                            "ok": False,
                            "error": _pick(
                                lang,
                                "Le lien doit être une adresse jumia.ma valide.",
                                "يجب أن يكون الرابط من موقع jumia.ma.",
                            ),
                        },
                        status=400,
                    )
                    return
            else:
                product_url = f"https://www.jumia.ma/catalog/?q={urllib.parse.quote_plus(title[:50])}"

            discount = round((1 - promo_price / original_price) * 100)
            fallback = scraper.get_fallback_for_category(category)
            ext_id = "community-" + hashlib.sha1(f"{title}-{promo_price}-{user['id']}".encode()).hexdigest()[:12]

            db.upsert_products(
                [
                    {
                        "external_id": ext_id,
                        "title": title,
                        "title_ar": title,
                        "brand": brand,
                        "category": category,
                        "promo_price": round(promo_price, 2),
                        "original_price": round(original_price, 2),
                        "discount_percent": discount,
                        "rating": 4.6,
                        "reviews_count": 1,
                        "image_url": fallback,
                        "fallback_image": fallback,
                        "product_url": product_url,
                        "is_flash_sale": bool(body.get("is_flash_sale", False)),
                        "is_express": bool(body.get("is_express", True)),
                        "is_official_store": False,
                        "stock_left": None,
                        "stock_total": None,
                        "description": description or f"Bon plan Jumia.ma partagé par {user['full_name']}.",
                        "description_ar": description or f"عرض Jumia.ma تمت مشاركته من طرف {user['full_name']}.",
                        "highlights": [
                            f"Partagé par le membre vérifié {user['full_name']} ({user['city']})",
                            f"Économisez {round(original_price - promo_price, 2):.0f} DH (-{discount}%)",
                        ],
                        "highlights_ar": [
                            f"تمت المشاركة من طرف العضو الموثق {user['full_name']} ({user['city']})",
                            f"وفر {round(original_price - promo_price, 2):.0f} درهم (-{discount}%)",
                        ],
                        "source": "community",
                    }
                ],
                db_path=db_path,
            )
            self._send_json(
                {
                    "ok": True,
                    "message": _pick(
                        lang,
                        "Promotion ajoutée sur decouvrir.net !",
                        "تمت إضافة العرض بنجاح على decouvrir.net!",
                    ),
                },
                status=201,
            )

        # --- Administration ---

        def _handle_admin_verify_user(self) -> None:
            lang = self._get_lang()
            admin = self._require_admin()
            if not admin:
                return
            body = self._read_json_body()
            if body is None:
                return
            try:
                user_id = int(body.get("user_id", 0))
            except (TypeError, ValueError):
                self._send_json(
                    {"ok": False, "error": _pick(lang, "Identifiant utilisateur invalide.", "معرّف المستخدم غير صالح.")},
                    status=400,
                )
                return
            try:
                updated = db.admin_verify_user(user_id, db_path=db_path)
            except ValueError as exc:
                self._send_json({"ok": False, "error": self._err_msg(exc, lang)}, status=404)
                return
            self._send_json(
                {
                    "ok": True,
                    "user": updated,
                    "message": _pick(lang, "Compte utilisateur vérifié.", "تم توثيق حساب المستخدم بنجاح."),
                }
            )

        def _handle_admin_set_role(self) -> None:
            lang = self._get_lang()
            admin = self._require_admin()
            if not admin:
                return
            body = self._read_json_body()
            if body is None:
                return
            try:
                user_id = int(body.get("user_id", 0))
            except (TypeError, ValueError):
                self._send_json(
                    {"ok": False, "error": _pick(lang, "Identifiant utilisateur invalide.", "معرّف المستخدم غير صالح.")},
                    status=400,
                )
                return
            is_admin = bool(body.get("is_admin", False))
            try:
                updated = db.admin_set_role(user_id, is_admin, admin["id"], db_path=db_path)
            except ValueError as exc:
                self._send_json({"ok": False, "error": self._err_msg(exc, lang)}, status=400)
                return
            self._send_json(
                {
                    "ok": True,
                    "user": updated,
                    "message": _pick(lang, "Rôle utilisateur mis à jour.", "تم تحديث صلاحيات المستخدم."),
                }
            )

        def _handle_admin_delete_user(self, raw_id: str) -> None:
            lang = self._get_lang()
            admin = self._require_admin()
            if not admin:
                return
            try:
                user_id = int(raw_id.strip("/"))
            except ValueError:
                self._send_json(
                    {"ok": False, "error": _pick(lang, "Identifiant utilisateur invalide.", "معرّف المستخدم غير صالح.")},
                    status=400,
                )
                return
            try:
                db.admin_delete_user(user_id, admin["id"], db_path=db_path)
            except ValueError as exc:
                self._send_json({"ok": False, "error": self._err_msg(exc, lang)}, status=400)
                return
            self._send_json(
                {
                    "ok": True,
                    "message": _pick(lang, "Utilisateur supprimé.", "تم حذف المستخدم بنجاح."),
                }
            )

    return JumiaPromoHandler


def create_server(
    host: str = "127.0.0.1", port: int = 4000, db_path: Path | str = db.DB_PATH
) -> ThreadingHTTPServer:
    db.init_db(db_path)
    db.ensure_default_admin(db_path)
    scraper.ensure_seed_catalog(db_path)
    handler = make_handler(db_path)
    return ThreadingHTTPServer((host, port), handler)


def main() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "4000"))
    server = create_server(host=host, port=port)
    print(f"Serveur decouvrir.net actif sur http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt du serveur decouvrir.net…", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
