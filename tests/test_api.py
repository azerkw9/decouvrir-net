"""End-to-end automated tests for decouvrir.net backend, phone auth, and promotions API."""

from __future__ import annotations

import http.cookiejar
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import db  # noqa: E402
import scraper  # noqa: E402
import server  # noqa: E402


class JumiaPromoAPITest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ["QUIET_SERVER"] = "1"
        cls.tmp_dir = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls.tmp_dir.name) / "test.db"
        cls.httpd = server.create_server(host="127.0.0.1", port=0, db_path=cls.db_path)
        cls.port = cls.httpd.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmp_dir.cleanup()

    def _new_client(self):
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

        def req(method: str, path: str, body: dict | None = None, lang: str = "fr"):
            data = json.dumps(body).encode("utf-8") if body is not None else None
            request = urllib.request.Request(
                f"{self.base_url}{path}",
                data=data,
                method=method,
                headers={"Content-Type": "application/json", "X-Lang": lang},
            )
            try:
                with opener.open(request, timeout=10) as resp:
                    return resp.status, json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as err:
                payload = err.read().decode("utf-8")
                return err.code, json.loads(payload)

        return req

    def test_01_phone_normalization(self) -> None:
        self.assertEqual(db.normalize_phone("06 12 34 56 78", "+212"), "+212612345678")
        self.assertEqual(db.normalize_phone("0712345678", "+212"), "+212712345678")
        self.assertEqual(db.normalize_phone("+212 06 12 34 56 78", "+212"), "+212612345678")
        self.assertEqual(db.normalize_phone("00212612345678", "+212"), "+212612345678")
        with self.assertRaises(ValueError):
            db.normalize_phone("0123456789", "+212")  # Moroccan numbers start with 5, 6, or 7
        with self.assertRaises(ValueError):
            db.normalize_phone("abc", "+212")

    def test_02_unauthenticated_access_blocked(self) -> None:
        req = self._new_client()
        status, teaser = req("GET", "/api/teaser")
        self.assertEqual(status, 200)
        self.assertTrue(teaser["ok"])
        self.assertGreaterEqual(teaser["stats"]["total_deals"], 20)
        self.assertNotIn("products", teaser)

        for protected in [
            ("GET", "/api/me", None),
            ("GET", "/api/products", None),
            ("POST", "/api/favorites/toggle", {"product_id": 1}),
            ("POST", "/api/sync", {}),
        ]:
            st, body = req(*protected)
            self.assertEqual(st, 401, f"Expected 401 for {protected[1]}")
            self.assertFalse(body["ok"])

    def test_03_register_verify_browse_favorite_and_logout(self) -> None:
        req = self._new_client()

        # Register with Moroccan phone number
        st, reg = req(
            "POST",
            "/api/auth/register",
            {
                "full_name": "Salma El Idrissi",
                "country_code": "+212",
                "phone": "06 55 44 33 22",
                "city": "Rabat",
                "password": "mysecurepassword",
            },
        )
        self.assertEqual(st, 201)
        self.assertTrue(reg["ok"])
        self.assertEqual(reg["phone"], "+212655443322")
        self.assertNotIn("demo_otp", reg)

        with db.get_connection(self.db_path) as conn:
            reg_otp = conn.execute(
                "SELECT code FROM otp_codes WHERE phone = ? AND purpose = 'register' AND used = 0 ORDER BY id DESC LIMIT 1",
                ("+212655443322",),
            ).fetchone()["code"]
        self.assertEqual(len(reg_otp), 6)

        # Wrong OTP fails
        st, bad_otp = req(
            "POST",
            "/api/auth/verify-otp",
            {"phone": "+212655443322", "purpose": "register", "code": "000000"},
        )
        self.assertEqual(st, 400)
        self.assertFalse(bad_otp["ok"])

        # Correct OTP succeeds and sets session cookie
        st, verified = req(
            "POST",
            "/api/auth/verify-otp",
            {"phone": "+212655443322", "purpose": "register", "code": reg_otp},
        )
        self.assertEqual(st, 200)
        self.assertTrue(verified["ok"])
        self.assertTrue(verified["user"]["is_verified"])

        # Authenticated /api/products works with filtering
        st, catalog = req("GET", "/api/products?min_discount=30&flash_only=1")
        self.assertEqual(st, 200)
        self.assertTrue(catalog["ok"])
        self.assertGreater(len(catalog["products"]), 0)
        for p in catalog["products"]:
            self.assertGreaterEqual(p["discount_percent"], 30)
            self.assertTrue(p["is_flash_sale"])

        # Favorite toggle persists
        first_id = catalog["products"][0]["id"]
        st, fav = req("POST", "/api/favorites/toggle", {"product_id": first_id})
        self.assertEqual(st, 200)
        self.assertTrue(fav["is_favorite"])

        st, saved = req("GET", "/api/products?favorites_only=1")
        self.assertEqual(st, 200)
        self.assertEqual(len(saved["products"]), 1)
        self.assertEqual(saved["products"][0]["id"], first_id)

        # Submit community deal
        st, sub = req(
            "POST",
            "/api/products",
            {
                "title": "Samsung Galaxy Buds FE Graphite",
                "brand": "Samsung",
                "category": "Électronique & Audio",
                "promo_price": 599,
                "original_price": 999,
                "product_url": "https://www.jumia.ma/catalog/?q=Galaxy+Buds+FE",
                "is_flash_sale": True,
            },
        )
        self.assertEqual(st, 201)
        self.assertTrue(sub["ok"])

        st, found = req("GET", "/api/products?search=Buds+FE")
        self.assertEqual(st, 200)
        self.assertEqual(len(found["products"]), 1)
        self.assertEqual(found["products"][0]["discount_percent"], 40)

        # Profile update
        st, prof = req("PATCH", "/api/me", {"full_name": "Salma Idrissi", "city": "Marrakech"})
        self.assertEqual(st, 200)
        self.assertEqual(prof["user"]["city"], "Marrakech")

        # Logout revokes session
        st, out = req("POST", "/api/auth/logout", {})
        self.assertEqual(st, 200)
        st, blocked = req("GET", "/api/products")
        self.assertEqual(st, 401)

        # Re-login with Phone + Password
        st, login_pwd = req(
            "POST",
            "/api/auth/login",
            {"country_code": "+212", "phone": "0655443322", "mode": "password", "password": "mysecurepassword"},
        )
        self.assertEqual(st, 200)
        self.assertTrue(login_pwd["ok"])

        # Logout and test Phone + OTP login
        req("POST", "/api/auth/logout", {})
        st, login_otp = req(
            "POST",
            "/api/auth/login",
            {"country_code": "+212", "phone": "0655443322", "mode": "otp"},
        )
        self.assertEqual(st, 200)
        self.assertTrue(login_otp["otp_required"])
        self.assertNotIn("demo_otp", login_otp)
        with db.get_connection(self.db_path) as conn:
            login_code = conn.execute(
                "SELECT code FROM otp_codes WHERE phone = ? AND purpose = 'login' AND used = 0 ORDER BY id DESC LIMIT 1",
                (login_otp["phone"],),
            ).fetchone()["code"]
        st, verified_login = req(
            "POST",
            "/api/auth/verify-otp",
            {"phone": login_otp["phone"], "purpose": "login", "code": login_code},
        )
        self.assertEqual(st, 200)
        self.assertTrue(verified_login["ok"])

    def test_04_jumia_html_parser(self) -> None:
        sample_html = """
        <article class="prd _fb col c-prd">
          <a class="core" href="/samsung-galaxy-a25.html" data-brand="Samsung">
            <img data-src="https://ma.jumia.is/unsafe/fit-in/300x300/a25.jpg" />
            <h3 class="name">Samsung Galaxy A25 5G 128GB</h3>
            <div class="prc">2,199.00 Dhs</div>
            <div class="old">3,199.00 Dhs</div>
            <div class="bdg _dsct _sm">31%</div>
            <div class="rev">4.6 out of 5 (42)</div>
            <svg class="ic xprss"></svg>
          </a>
        </article>
        """
        parser = scraper.JumiaHTMLParser()
        parser.feed(sample_html)
        self.assertEqual(len(parser.items), 1)
        item = parser.items[0]
        self.assertEqual(item["brand"], "Samsung")
        self.assertEqual(item["promo_price"], 2199.0)
        self.assertEqual(item["original_price"], 3199.0)
        self.assertEqual(item["discount_percent"], 31)
        self.assertEqual(item["category"], "Smartphones & Tablettes")
        self.assertTrue(item["is_express"])
        self.assertEqual(item["reviews_count"], 42)

    def test_05_french_and_arabic_localization(self) -> None:
        req = self._new_client()
        st_fr, err_fr = req("GET", "/api/products", lang="fr")
        self.assertEqual(st_fr, 401)
        self.assertIn("Authentification requise", err_fr["error"])

        st_ar, err_ar = req("GET", "/api/products", lang="ar")
        self.assertEqual(st_ar, 401)
        self.assertIn("المصادقة مطلوبة", err_ar["error"])

    def test_06_admin_users_access_and_actions(self) -> None:
        # Unauthenticated blocked (401)
        anon = self._new_client()
        st, _ = anon("GET", "/api/admin/users")
        self.assertEqual(st, 401)

        # Create unverified regular user
        reg_client = self._new_client()
        st, reg = reg_client(
            "POST",
            "/api/auth/register",
            {
                "full_name": "Karim Tazi",
                "country_code": "+212",
                "phone": "07 11 22 33 44",
                "city": "Tanger",
                "password": "password123",
            },
        )
        self.assertEqual(st, 201)

        # Log in as existing verified non-admin user -> 403 Forbidden on admin endpoint
        user_client = self._new_client()
        st, _ = user_client(
            "POST",
            "/api/auth/login",
            {"country_code": "+212", "phone": "0655443322", "mode": "password", "password": "mysecurepassword"},
        )
        self.assertEqual(st, 200)
        st, forbidden = user_client("GET", "/api/admin/users", lang="fr")
        self.assertEqual(st, 403)
        self.assertIn("administrateurs", forbidden["error"])

        # Log in as default seeded admin -> 200 OK
        admin_client = self._new_client()
        st, admin_login = admin_client(
            "POST",
            "/api/auth/login",
            {"country_code": "+212", "phone": "06 00 00 00 00", "mode": "password", "password": "admin1234"},
        )
        self.assertEqual(st, 200)
        self.assertTrue(admin_login["user"]["is_admin"])

        st, listing = admin_client("GET", "/api/admin/users")
        self.assertEqual(st, 200)
        self.assertTrue(listing["ok"])
        self.assertGreaterEqual(listing["stats"]["total_users"], 3)

        # Filter unverified -> finds Karim Tazi
        st, pending = admin_client("GET", "/api/admin/users?status=unverified&search=Karim")
        self.assertEqual(st, 200)
        self.assertEqual(len(pending["users"]), 1)
        karim_id = pending["users"][0]["id"]

        # Admin verifies Karim manually
        st, ver = admin_client("POST", "/api/admin/users/verify", {"user_id": karim_id})
        self.assertEqual(st, 200)
        self.assertTrue(ver["user"]["is_verified"])

        # Admin deletes Karim
        st, deleted = admin_client("DELETE", f"/api/admin/users/{karim_id}")
        self.assertEqual(st, 200)
        self.assertTrue(deleted["ok"])

        # Admin cannot delete self
        st, self_del = admin_client("DELETE", f"/api/admin/users/{admin_login['user']['id']}")
        self.assertEqual(st, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
