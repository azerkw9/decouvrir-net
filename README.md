# decouvrir.net — Jumia Morocco Promotions Web App

A full-stack web application that tracks and lists promotional products from **jumia.ma** (priced in Moroccan Dirhams `MAD`), gated behind **phone-number account creation & verification**.

## Features

- **Phone-Number Account Creation & Login (Strictly Gated)**:
  - Unauthenticated users see only aggregate teaser metrics — all product endpoints (`/api/products`, `/api/favorites/toggle`, `/api/sync`, `/api/me`) enforce HTTP `401 Unauthorized` on the backend.
  - Supports Moroccan (`+212` with automatic normalization of `06...` / `07...` / `+212...`) and international phone numbers.
  - Salted `scrypt` password hashing, 6-digit SMS OTP verification (logged to the server console in local mode), and both **Phone + Password** and **Phone + SMS Code** login modes.
  - Server-side `HttpOnly` cookie sessions persisted in SQLite.
- **Jumia.ma Promotions Hub**:
  - 24 curated Jumia.ma promotional products across 7 categories (*Smartphones & Tablets*, *Electronics & Audio*, *Computing*, *Home & Appliances*, *Gaming*, *Fashion*, *Beauty & Health*).
  - **Sync Live from Jumia.ma**: Attempts live HTML scraping of `jumia.ma` promotion pages and falls back cleanly to the curated catalog when offline or rate-limited.
  - Real-time search, category pills, minimum discount filter, MAD price range filter, Flash Sale & Jumia Express toggles, and multi-option sorting.
  - Personal **Saved Deals / Watchlist** with total MAD savings calculation, product detail modal with direct `jumia.ma` links, community deal submission, and account profile editor.

## Quick Start

Zero external dependencies — requires only Python 3.10+.

```bash
python3 server.py
```

Then open **http://127.0.0.1:4000** in your browser.

Optional environment variables:
- `HOST` (default: `127.0.0.1`)
- `PORT` (default: `4000`)
- `ADMIN_PHONE` (default: `+212600000000`)
- `ADMIN_PASSWORD` (default: `admin1234`)

## Admin Dashboard (`/ldrago`)

Visit **http://127.0.0.1:4000/ldrago** and sign in with the administrator account (`06 00 00 00 00` / `admin1234` by default) to view all created users, search/filter by verification status, verify pending users, manage admin roles, delete accounts, or export the list as CSV.

## Running Automated Tests

```bash
python3 tests/test_api.py
```
