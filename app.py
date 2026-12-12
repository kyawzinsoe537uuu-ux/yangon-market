import os
from flask import Flask

app = Flask(__name__)

@app.route("/")
def home():
    return "<h1>Yangon Market</h1><p>Server is live!</p>"

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    import os
import sqlite3
from datetime import datetime
from flask import Flask, request, redirect, url_for, session, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "yangon-market-revenue-v4-2026")

ADMIN_PIN = os.environ.get("ADMIN_PIN", "1234")
TELEGRAM_LINK = os.environ.get("TELEGRAM_LINK", "https://t.me/")
DB_PATH = os.environ.get("DB_PATH", "yangon_market_v4.db")

DEFAULT_OWNER_PAY = os.environ.get(
    "OWNER_PAY_INFO",
    "KBZPay / WavePay: 09-777-888-999 (Yangon Market Admin)",
)

DEFAULT_PAY_INFO = {
    "kbzpay": os.environ.get("KBZPAY_INFO", "KBZPay: 09-777-888-999 (Yangon Market)"),
    "wavepay": os.environ.get("WAVEPAY_INFO", "WavePay: 09-777-888-999 (Yangon Market)"),
    "ayapay": os.environ.get("AYAPAY_INFO", "AYA Pay: 09-777-888-999 (Yangon Market)"),
    "cbpay": os.environ.get("CBPAY_INFO", "CB Pay: 09-777-888-999 (Yangon Market)"),
    "bank": os.environ.get("BANK_INFO", "KBZ / CB / AYA Bank: Contact Seller or See Checkout"),
}

PAYMENT_OPTIONS = [
    ("Cash on Delivery", "Cash on Delivery (ပစ္စည်းရောက်မှ ငွေရှင်းမည်)"),
    ("KBZPay", "KBZPay"),
    ("WavePay", "WavePay"),
    ("AYA Pay", "AYA Pay"),
    ("CB Pay", "CB Pay"),
    ("Bank Transfer", "Bank Transfer (ဘဏ်အကောင့်ဖြင့် ငွေလွှဲမည်)"),
]

COUPONS = {
    "YANGON10": 10,
    "WELCOME5": 5,
}

CAT_LABELS = {
    "All": ("အားလုံး", "All"),
    "Groceries": ("စားသောက်ကုန်", "Groceries"),
    "Fashion": ("ဖက်ရှင်", "Fashion"),
    "Electronics": ("အီလက်ထရောနစ်", "Electronics"),
    "Lifestyle": ("လူသုံးကုန်", "Lifestyle"),
}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def get_setting(db, key, default=""):
    row = db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(db, key, value):
    db.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, str(value)),
    )


def init_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'buyer',
            shop_name TEXT DEFAULT '',
            address TEXT DEFAULT '',
            seller_approved INTEGER NOT NULL DEFAULT 0,
            is_official INTEGER NOT NULL DEFAULT 0,
            sub_fee_paid INTEGER NOT NULL DEFAULT 0,
            sub_pay_ref TEXT DEFAULT '',
            kbzpay_info TEXT DEFAULT '',
            wavepay_info TEXT DEFAULT '',
            ayapay_info TEXT DEFAULT '',
            cbpay_info TEXT DEFAULT '',
            bank_info TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seller_id INTEGER NOT NULL,
            shop_name TEXT NOT NULL,
            name_mm TEXT NOT NULL,
            name_en TEXT NOT NULL,
            price INTEGER NOT NULL,
            sale_price INTEGER,
            category TEXT NOT NULL,
            stock INTEGER NOT NULL DEFAULT 10,
            image TEXT DEFAULT '',
            badge TEXT DEFAULT '',
            is_featured INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            buyer_id INTEGER,
            seller_id INTEGER NOT NULL,
            shop_name TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            pay_ref TEXT DEFAULT '',
            coupon_code TEXT DEFAULT '',
            discount_amount INTEGER NOT NULL DEFAULT 0,
            total_amount INTEGER NOT NULL,
            commission_rate REAL NOT NULL DEFAULT 5.0,
            commission_amount INTEGER NOT NULL DEFAULT 0,
            seller_payout INTEGER NOT NULL DEFAULT 0,
            items_summary TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            reviewer_name TEXT NOT NULL,
            rating INTEGER NOT NULL DEFAULT 5,
            comment TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )

    defaults = {
        "commission_rate": "5",
        "seller_fee_mmk": "5000",
        "featured_fee_mmk": "3000",
        "owner_pay_info": DEFAULT_OWNER_PAY,
        "require_seller_approval": "1",
    }
    for k, v in defaults.items():
        if not db.execute("SELECT 1 FROM settings WHERE key = ?", (k,)).fetchone():
            db.execute("INSERT INTO settings (key, value) VALUES (?, ?)", (k, v))

    user_count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count == 0:
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        cur = db.execute(
            """
            INSERT INTO users
            (name, phone, password_hash, role, shop_name, address, seller_approved, is_official,
             kbzpay_info, wavepay_info, ayapay_info, cbpay_info, bank_info, created_at)
            VALUES (?, ?, ?, 'seller', ?, ?, 1, 1, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Yangon Official",
                "09777888999",
                generate_password_hash("123456"),
                "Yangon Official Shop",
                "ရန်ကုန်မြို့",
                DEFAULT_PAY_INFO["kbzpay"],
                DEFAULT_PAY_INFO["wavepay"],
                DEFAULT_PAY_INFO["ayapay"],
                DEFAULT_PAY_INFO["cbpay"],
                DEFAULT_PAY_INFO["bank"],
                now,
            ),
        )
        seller_id = cur.lastrowid
        samples = [
            (
                seller_id,
                "Yangon Official Shop",
                "ရွှေဘိုပေါ်ဆန်း ဆန် (၅ ပြည်)",
                "Shwe Bo Pawsan Rice (5 Pyi)",
                32000,
                29500,
                "Groceries",
                20,
                "",
                "Best Seller",
                1,
            ),
            (
                seller_id,
                "Yangon Official Shop",
                "မြေပဲဆီစစ်စစ် (၁ ပိဿာ)",
                "Pure Peanut Oil (1 Viss)",
                18500,
                None,
                "Groceries",
                25,
                "",
                "Popular",
                0,
            ),
            (
                seller_id,
                "Yangon Official Shop",
                "ရန်ကုန် ရှပ်အင်္ကျီ (Cotton)",
                "Yangon Cotton Shirt",
                22000,
                18000,
                "Fashion",
                12,
                "",
                "Sale",
                1,
            ),
            (
                seller_id,
                "Yangon Official Shop",
                "Wireless Earbuds Pro",
                "Wireless Earbuds Pro",
                45000,
                39000,
                "Electronics",
                8,
                "",
                "New Arrival",
                0,
            ),
        ]
        db.executemany(
            """
            INSERT INTO products
            (seller_id, shop_name, name_mm, name_en, price, sale_price, category, stock, image, badge, is_featured)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            samples,
        )
    db.commit()
    db.close()


init_db()


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()


def get_lang():
    return session.get("lang", "mm")


def is_dark():
    return session.get("dark", False)


def fmt_mmk(amount):
    return f"{int(amount):,} MMK"


def cat_name(cat, lang):
    pair = CAT_LABELS.get(cat, (cat, cat))
    return pair[0] if lang == "mm" else pair[1]


def get_seller_payment_summary(db, cart_items):
    seller_ids = []
    for prod, _, _, _ in cart_items:
        if prod["seller_id"] not in seller_ids:
            seller_ids.append(prod["seller_id"])

    lines = []
    for sid in seller_ids:
        s = db.execute("SELECT * FROM users WHERE id = ?", (sid,)).fetchone()
        sname = (s["shop_name"] or s["name"]) if s else "Shop"
        kbz = s["kbzpay_info"] if s and s["kbzpay_info"] else DEFAULT_PAY_INFO["kbzpay"]
        wave = s["wavepay_info"] if s and s["wavepay_info"] else DEFAULT_PAY_INFO["wavepay"]
        aya = s["ayapay_info"] if s and s["ayapay_info"] else DEFAULT_PAY_INFO["ayapay"]
        cb = s["cbpay_info"] if s and s["cbpay_info"] else DEFAULT_PAY_INFO["cbpay"]
        bank = s["bank_info"] if s and s["bank_info"] else DEFAULT_PAY_INFO["bank"]
        lines.append(
            f"<div style='margin-bottom:8px;'><strong>🏪 {sname}</strong><br>"
            f"• {kbz}<br>• {wave}<br>• {aya}<br>• {cb}<br>• {bank}</div>"
        )
    return "".join(lines)


def page_shell(title, body_html, active_nav="store"):
    lang = get_lang()
    dark = is_dark()
    user = current_user()
    cart = session.get("cart", {})
    cart_count = sum(cart.values())
    msg = session.pop("flash", "")

    store_txt = "ဆိုင်" if lang == "mm" else "Store"
    cart_txt = f"ခြင်း ({cart_count})" if lang == "mm" else f"Cart ({cart_count})"
    orders_txt = "Order များ" if lang == "mm" else "Orders"
    seller_txt = "ရောင်းသူဆိုင်" if lang == "mm" else "Seller Panel"
    login_txt = "အကောင့်ဝင်ရန်" if lang == "mm" else "Login / Register"
    theme_txt = "☀️" if dark else "🌙"

    auth_links = ""
    if user:
        role_badge = "🏪" if user["role"] == "seller" else "👤"
        seller_btn = (
            f'<a class="btn {"btn-primary" if active_nav=="seller" else ""}" href="/seller">{seller_txt}</a>'
            if user["role"] == "seller"
            else ""
        )
        auth_links = f"""
        {seller_btn}
        <a class="btn {'btn-primary' if active_nav=='orders' else ''}" href="/my-orders">{orders_txt}</a>
        <a class="btn {'btn-primary' if active_nav=='profile' else ''}" href="/profile">{role_badge} {user['name']}</a>
        """
    else:
        auth_links = f"""
        <a class="btn {'btn-primary' if active_nav=='orders' else ''}" href="/my-orders">{orders_txt}</a>
        <a class="btn {'btn-primary' if active_nav=='auth' else ''}" href="/login">{login_txt}</a>
        """

    msg_html = f'<div class="alert">{msg}</div>' if msg else ""

    return f"""<!doctype html>
<html lang="{'my' if lang == 'mm' else 'en'}" data-theme="{'dark' if dark else 'light'}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} - Yangon Market</title>
<style>
  :root {{
    --bg: #f4f6fa;
    --card: #ffffff;
    --text: #111827;
    --muted: #6b7280;
    --primary: #0f766e;
    --primary-hover: #115e59;
    --accent: #ea580c;
    --border: #e5e7eb;
    --soft: #f9fafb;
  }}
  [data-theme="dark"] {{
    --bg: #0f172a;
    --card: #1e293b;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --primary: #14b8a6;
    --primary-hover: #0d9488;
    --accent: #fb923c;
    --border: #334155;
    --soft: #162032;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }}
  header {{
    position: sticky;
    top: 0;
    z-index: 20;
    background: var(--card);
    border-bottom: 1px solid var(--border);
    padding: 10px 14px;
  }}
  .header-inner {{
    max-width: 1080px;
    margin: 0 auto;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
    justify-content: space-between;
  }}
  .brand {{
    font-weight: 800;
    font-size: 1.2rem;
    color: var(--primary);
    text-decoration: none;
  }}
  .nav {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    align-items: center;
  }}
  .btn {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    padding: 7px 11px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--card);
    color: var(--text);
    text-decoration: none;
    font-size: 0.86rem;
    font-weight: 500;
    cursor: pointer;
  }}
  .btn:hover {{ border-color: var(--primary); }}
  .btn-primary {{
    background: var(--primary);
    color: #ffffff;
    border-color: var(--primary);
  }}
  .btn-primary:hover {{ background: var(--primary-hover); }}
  .btn-warn {{
    background: #d97706;
    color: #ffffff;
    border-color: #d97706;
  }}
  .btn-danger {{
    background: #dc2626;
    color: #ffffff;
    border-color: #dc2626;
  }}
  .btn-sm {{ padding: 4px 8px; font-size: 0.8rem; }}
  .container {{
    max-width: 1080px;
    margin: 16px auto;
    padding: 0 14px 50px;
  }}
  .alert {{
    background: #ecfdf5;
    border: 1px solid #6ee7b7;
    color: #065f46;
    padding: 10px 14px;
    border-radius: 10px;
    margin-bottom: 14px;
    font-weight: 500;
  }}
  .warn-box {{
    background: #fffbeb;
    border: 1px solid #fcd34d;
    color: #92400e;
    padding: 12px 14px;
    border-radius: 10px;
    margin-bottom: 14px;
  }}
  .pay-box {{
    background: var(--soft);
    border: 1px dashed var(--primary);
    border-radius: 10px;
    padding: 12px;
    margin-bottom: 12px;
    font-size: 0.88rem;
  }}
  .hero {{
    background: linear-gradient(135deg, #0f766e, #115e59);
    color: #ffffff;
    border-radius: 14px;
    padding: 18px 20px;
    margin-bottom: 16px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }}
  .pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 14px;
  }}
  .pill {{
    padding: 6px 12px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--card);
    color: var(--text);
    text-decoration: none;
    font-size: 0.85rem;
  }}
  .pill.active {{
    background: var(--primary);
    color: #fff;
    border-color: var(--primary);
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(245px, 1fr));
    gap: 14px;
  }}
  .card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 10px;
  }}
  .featured-card {{
    border: 2px solid #f59e0b;
  }}
  .img-box {{
    height: 150px;
    border-radius: 9px;
    background: var(--soft);
    border: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--muted);
    font-weight: 600;
    overflow: hidden;
  }}
  .img-box img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
  }}
  .badge {{
    display: inline-block;
    font-size: 0.74rem;
    padding: 2px 8px;
    border-radius: 999px;
    background: #fff7ed;
    color: #c2410c;
    border: 1px solid #fed7aa;
    font-weight: 600;
  }}
  .feat-badge {{
    display: inline-block;
    font-size: 0.74rem;
    padding: 2px 8px;
    border-radius: 999px;
    background: #fef3c7;
    color: #b45309;
    border: 1px solid #fde68a;
    font-weight: 700;
  }}
  .shop-tag {{
    display: inline-block;
    font-size: 0.75rem;
    padding: 2px 7px;
    border-radius: 6px;
    background: var(--soft);
    border: 1px solid var(--border);
    color: var(--muted);
  }}
  .status-pill {{
    display: inline-block;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    background: #e0f2fe;
    color: #0369a1;
  }}
  .price-now {{ font-weight: 700; font-size: 1.05rem; color: var(--primary); }}
  .price-old {{ text-decoration: line-through; color: var(--muted); font-size: 0.84rem; margin-left: 6px; }}
  .muted {{ color: var(--muted); font-size: 0.86rem; }}
  input, select, textarea {{
    width: 100%;
    padding: 9px 10px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--card);
    color: var(--text);
    font-size: 0.94rem;
    margin-top: 4px;
  }}
  .field {{ margin-bottom: 11px; }}
  .stat-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
    gap: 12px;
    margin-bottom: 18px;
  }}
  .stat-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px;
  }}
  .stat-num {{ font-size: 1.28rem; font-weight: 800; color: var(--primary); }}
  .table-wrap {{ overflow-x: auto; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    background: var(--card);
    border-radius: 10px;
    overflow: hidden;
  }}
  th, td {{
    padding: 10px;
    border-bottom: 1px solid var(--border);
    text-align: left;
    font-size: 0.88rem;
    vertical-align: top;
  }}
  footer {{
    max-width: 1080px;
    margin: 24px auto 0;
    padding: 16px 14px 32px;
    border-top: 1px solid var(--border);
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 10px;
    color: var(--muted);
    font-size: 0.86rem;
  }}
</style>
</head>
<body>
<header>
  <div class="header-inner">
    <a class="brand" href="/">🛍️ Yangon Market</a>
    <div class="nav">
      <a class="btn {'btn-primary' if active_nav=='store' else ''}" href="/">{store_txt}</a>
      <a class="btn {'btn-primary' if active_nav=='cart' else ''}" href="/cart">{cart_txt}</a>
      {auth_links}
      <a class="btn" href="/toggle-lang">{'EN' if lang == 'mm' else 'မြန်မာ'}</a>
      <a class="btn" href="/toggle-theme" title="Dark/Light Mode">{theme_txt}</a>
    </div>
  </div>
</header>
<div class="container">
  {msg_html}
  {body_html}
</div>
<footer>
  <div>Yangon Market — Myanmar Marketplace</div>
  <div style="display:flex;gap:6px;flex-wrap:wrap;">
    <a class="btn btn-sm" href="{TELEGRAM_LINK}" target="_blank">Telegram Support</a>
    <a class="btn btn-sm" href="/admin">Admin</a>
  </div>
</footer>
</body>
</html>"""


@app.route("/toggle-lang")
def toggle_lang():
    session["lang"] = "en" if get_lang() == "mm" else "mm"
    return redirect(request.referrer or url_for("home"))


@app.route("/toggle-theme")
def toggle_theme():
    session["dark"] = not is_dark()
    return redirect(request.referrer or url_for("home"))


@app.route("/register", methods=["GET", "POST"])
def register():
    lang = get_lang()
    db = get_db()
    seller_fee = int(get_setting(db, "seller_fee_mmk", "5000") or "5000")
    owner_pay = get_setting(db, "owner_pay_info", DEFAULT_OWNER_PAY)
    req_approval = get_setting(db, "require_seller_approval", "1") == "1"

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "").strip()
        role = request.form.get("role", "buyer")
        shop_name = request.form.get("shop_name", "").strip()
        address = request.form.get("address", "").strip()
        sub_pay_ref = request.form.get("sub_pay_ref", "").strip()

        if role not in ("buyer", "seller"):
            role = "buyer"
        if role == "seller" and not shop_name:
            shop_name = f"{name}'s Shop"

        approved = 0 if (role == "seller" and req_approval) else 1

        if name and phone and len(password) >= 4:
            existing = db.execute("SELECT id FROM users WHERE phone = ?", (phone,)).fetchone()
            if existing:
                session["flash"] = "ဒီဖုန်းနံပါတ်ဖြင့် အကောင့်ဖွင့်ပြီးသား ဖြစ်နေပါသည်။ Login ဝင်ပါ။"
                return redirect(url_for("login"))

            cur = db.execute(
                """
                INSERT INTO users
                (name, phone, password_hash, role, shop_name, address, seller_approved, sub_pay_ref, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    phone,
                    generate_password_hash(password),
                    role,
                    shop_name,
                    address,
                    approved,
                    sub_pay_ref,
                    datetime.now().strftime("%Y-%m-%d %H:%M"),
                ),
            )
            db.commit()
            session["user_id"] = cur.lastrowid
            if role == "seller" and approved == 0:
                session["flash"] = "ရောင်းသူအကောင့် ဖွင့်ပြီးပါပြီ! ဆိုင်ဖွင့်ခ ငွေလွှဲစစ်ဆေးပြီး Admin Approve လုပ်ပေးပါမည်။"
            else:
                session["flash"] = "အကောင့်ဖွင့်ပြီးပါပြီ! ကြိုဆိုပါတယ် 🎉"
            return redirect(url_for("seller_panel") if role == "seller" else url_for("home"))
        session["flash"] = "အမည်၊ ဖုန်းနံပါတ် နဲ့ Password (အနည်းဆုံး ၄ လုံး) ပြည့်စုံစွာ ဖြည့်ပါ။"

    body = f"""
    <div class="card" style="max-width:480px;margin:16px auto;">
      <h2>📝 {'အကောင့်အသစ်ဖွင့်ရန်' if lang == 'mm' else 'Create Account'}</h2>
      <form method="post">
        <div class="field">
          <label>{'အကောင့်အမျိုးအစား ရွေးပါ' if lang == 'mm' else 'Account Type'}</label>
          <select name="role">
            <option value="buyer">🛒 {'ဝယ်သူ (Buyer Account - အခမဲ့)' if lang == 'mm' else 'Buyer Account (Free)'}</option>
            <option value="seller">🏪 {'ရောင်းသူ (Seller Account - ဆိုင်ဖွင့်ရန်)' if lang == 'mm' else 'Seller Account (Open Shop)'}</option>
          </select>
        </div>
        <div class="field">
          <label>{'အမည်' if lang == 'mm' else 'Full Name'}</label>
          <input type="text" name="name" required>
        </div>
        <div class="field">
          <label>{'ဖုန်းနံပါတ် (Login ဝင်ရန်သုံးမည်)' if lang == 'mm' else 'Phone Number (for Login)'}</label>
          <input type="text" name="phone" placeholder="09..." required>
        </div>
        <div class="field">
          <label>{'လျှို့ဝှက်နံပါတ် (Password)' if lang == 'mm' else 'Password'}</label>
          <input type="password" name="password" placeholder="••••" required>
        </div>
        <div class="field">
          <label>{'ဆိုင်နာမည် (ရောင်းသူဖြစ်ပါက ဖြည့်ပါ)' if lang == 'mm' else 'Shop Name (For Sellers)'}</label>
          <input type="text" name="shop_name" placeholder="e.g. Yangon Fashion House">
        </div>
        <div class="pay-box">
          <strong>🏪 {'ရောင်းသူ ဆိုင်ဖွင့်ခ / လစဉ်ကြေး' if lang == 'mm' else 'Seller Shop Fee'}: {fmt_mmk(seller_fee)}</strong><br>
          <span>{'ရောင်းသူအဖြစ် ဆိုင်ဖွင့်လိုပါက အောက်ပါ Admin Pay ဆီ လွှဲပြီး Transaction ID ထည့်ပေးပါ (ဝယ်သူအတွက် မလိုပါ)' if lang == 'mm' else 'Sellers: Transfer shop fee to Admin Pay below and enter Transaction Ref (Buyers skip this)'}</span><br>
          <strong>{owner_pay}</strong>
        </div>
        <div class="field">
          <label>{'ဆိုင်ဖွင့်ခ ငွေလွှဲ Transaction Ref (ရောင်းသူအတွက်)' if lang == 'mm' else 'Shop Fee Transaction Ref (For Sellers)'}</label>
          <input type="text" name="sub_pay_ref" placeholder="e.g. TXN987654">
        </div>
        <div class="field">
          <label>{'လိပ်စာ (မြို့နယ် / လမ်း)' if lang == 'mm' else 'Address (Township / Street)'}</label>
          <textarea name="address" rows="2"></textarea>
        </div>
        <button class="btn btn-primary" type="submit" style="width:100%;">
          {'အကောင့်ဖွင့်မည်' if lang == 'mm' else 'Register'}
        </button>
      </form>
      <p class="muted" style="text-align:center;margin:8px 0 0;">
        {'အကောင့်ရှိပြီးသားလား?' if lang == 'mm' else 'Already have an account?'}
        <a href="/login">{'Login ဝင်ရန်' if lang == 'mm' else 'Login'}</a>
      </p>
    </div>
    """
    return page_shell("Register", body, active_nav="auth")


@app.route("/login", methods=["GET", "POST"])
def login():
    lang = get_lang()
    db = get_db()

    if request.method == "POST":
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "").strip()
        user = db.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["flash"] = f"မင်္ဂလာပါ {user['name']}! Login ဝင်ပြီးပါပြီ။"
            return redirect(url_for("seller_panel") if user["role"] == "seller" else url_for("home"))
        session["flash"] = "ဖုန်းနံပါတ် သို့မဟုတ် Password မှားနေပါသည်။"

    body = f"""
    <div class="card" style="max-width:420px;margin:16px auto;">
      <h2>🔑 {'အကောင့်ဝင်ရန်' if lang == 'mm' else 'Login'}</h2>
      <form method="post">
        <div class="field">
          <label>{'ဖုန်းနံပါတ်' if lang == 'mm' else 'Phone Number'}</label>
          <input type="text" name="phone" placeholder="09..." required>
        </div>
        <div class="field">
          <label>{'လျှို့ဝှက်နံပါတ် (Password)' if lang == 'mm' else 'Password'}</label>
          <input type="password" name="password" required>
        </div>
        <button class="btn btn-primary" type="submit" style="width:100%;">
          {'ဝင်မည်' if lang == 'mm' else 'Login'}
        </button>
      </form>
      <p class="muted" style="text-align:center;margin:8px 0 0;">
        {'အကောင့်မရှိသေးဘူးလား?' if lang == 'mm' else 'New to Yangon Market?'}
        <a href="/register">{'အကောင့်အသစ်ဖွင့်ရန်' if lang == 'mm' else 'Create Account'}</a>
      </p>
    </div>
    """
    return page_shell("Login", body, active_nav="auth")


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    session["flash"] = "Logout ထွက်ပြီးပါပြီ။"
    return redirect(url_for("home"))


@app.route("/profile", methods=["GET", "POST"])
def profile():
    lang = get_lang()
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip() or user["name"]
        shop_name = request.form.get("shop_name", "").strip()
        address = request.form.get("address", "").strip()
        role = request.form.get("role", user["role"])
        kbz = request.form.get("kbzpay_info", "").strip()
        wave = request.form.get("wavepay_info", "").strip()
        aya = request.form.get("ayapay_info", "").strip()
        cb = request.form.get("cbpay_info", "").strip()
        bank = request.form.get("bank_info", "").strip()
        sub_ref = request.form.get("sub_pay_ref", "").strip() or (user["sub_pay_ref"] or "")

        if role not in ("buyer", "seller"):
            role = "buyer"
        if role == "seller" and not shop_name:
            shop_name = f"{name}'s Shop"

        db.execute(
            """
            UPDATE users
            SET name = ?, role = ?, shop_name = ?, address = ?, sub_pay_ref = ?,
                kbzpay_info = ?, wavepay_info = ?, ayapay_info = ?, cbpay_info = ?, bank_info = ?
            WHERE id = ?
            """,
            (name, role, shop_name, address, sub_ref, kbz, wave, aya, cb, bank, user["id"]),
        )
        if role == "seller":
            db.execute("UPDATE products SET shop_name = ? WHERE seller_id = ?", (shop_name, user["id"]))
        db.commit()
        session["flash"] = "Profile နှင့် Pay / Bank အချက်အလက်များ သိမ်းပြီးပါပြီ။"
        return redirect(url_for("profile"))

    body = f"""
    <div class="card" style="max-width:560px;margin:16px auto;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <h2 style="margin:0;">👤 {'ကိုယ်ရေးအချက်အလက် & Pay/Bank' if lang == 'mm' else 'Profile & Payment Accounts'}</h2>
        <a class="btn btn-danger btn-sm" href="/logout">Logout</a>
      </div>
      <p class="muted">Phone: <strong>{user['phone']}</strong></p>
      <form method="post">
        <div class="field">
          <label>{'အကောင့်အမျိုးအစား' if lang == 'mm' else 'Account Role'}</label>
          <select name="role">
            <option value="buyer" {'selected' if user['role']=='buyer' else ''}>🛒 ဝယ်သူ (Buyer)</option>
            <option value="seller" {'selected' if user['role']=='seller' else ''}>🏪 ရောင်းသူ (Seller)</option>
          </select>
        </div>
        <div class="field">
          <label>{'အမည်' if lang == 'mm' else 'Full Name'}</label>
          <input type="text" name="name" value="{user['name']}" required>
        </div>
        <div class="field">
          <label>{'ဆိုင်နာမည် (ရောင်းသူအတွက်)' if lang == 'mm' else 'Shop Name (For Sellers)'}</label>
          <input type="text" name="shop_name" value="{user['shop_name'] or ''}">
        </div>
        <div class="field">
          <label>{'ဆိုင်ဖွင့်ခ ငွေလွှဲ Transaction Ref (ရောင်းသူအတွက်)' if lang == 'mm' else 'Shop Fee Payment Ref'}</label>
          <input type="text" name="sub_pay_ref" value="{user['sub_pay_ref'] or ''}">
        </div>
        <div class="field">
          <label>{'ပုံမှန်ပို့ဆောင်ရမည့် လိပ်စာ' if lang == 'mm' else 'Default Delivery Address'}</label>
          <textarea name="address" rows="2">{user['address'] or ''}</textarea>
        </div>

        <h3 style="margin:14px 0 6px;">💳 {'ရောင်းသူ Pay / Bank အကောင့်များ (ငွေလက်ခံရန်)' if lang == 'mm' else 'Seller Pay & Bank Receiving Accounts'}</h3>
        <div class="field">
          <label>KBZPay</label>
          <input type="text" name="kbzpay_info" value="{user['kbzpay_info'] or ''}" placeholder="09... (Account Name)">
        </div>
        <div class="field">
          <label>WavePay</label>
          <input type="text" name="wavepay_info" value="{user['wavepay_info'] or ''}" placeholder="09... (Account Name)">
        </div>
        <div class="field">
          <label>AYA Pay</label>
          <input type="text" name="ayapay_info" value="{user['ayapay_info'] or ''}" placeholder="09... (Account Name)">
        </div>
        <div class="field">
          <label>CB Pay</label>
          <input type="text" name="cbpay_info" value="{user['cbpay_info'] or ''}" placeholder="09... (Account Name)">
        </div>
        <div class="field">
          <label>Bank Account (KBZ / CB / AYA / Yoma etc.)</label>
          <input type="text" name="bank_info" value="{user['bank_info'] or ''}" placeholder="Bank Name - Acc No - Name">
        </div>

        <button class="btn btn-primary" type="submit" style="width:100%;">
          {'သိမ်းဆည်းမည်' if lang == 'mm' else 'Save Profile'}
        </button>
      </form>
    </div>
    """
    return page_shell("Profile", body, active_nav="profile")


@app.route("/")
def home():
    lang = get_lang()
    user = current_user()
    db = get_db()
    q = request.args.get("q", "").strip()
    selected_cat = request.args.get("cat", "All")

    query = "SELECT * FROM products WHERE 1=1"
    params = []
    if selected_cat != "All":
        query += " AND category = ?"
        params.append(selected_cat)
    if q:
        query += " AND (name_mm LIKE ? OR name_en LIKE ? OR shop_name LIKE ?)"
        like_q = f"%{q}%"
        params.extend([like_q, like_q, like_q])
    query += " ORDER BY is_featured DESC, id DESC"
    products = db.execute(query, params).fetchall()

    pills_html = []
    for key in CAT_LABELS:
        active = "active" if selected_cat == key else ""
        pills_html.append(
            f'<a class="pill {active}" href="/?cat={key}&q={q}">{cat_name(key, lang)}</a>'
        )

    cards_html = []
    for p in products:
        name = p["name_mm"] if lang == "mm" else p["name_en"]
        cname = cat_name(p["category"], lang)
        eff_price = p["sale_price"] if p["sale_price"] else p["price"]
        price_html = f'<span class="price-now">{fmt_mmk(eff_price)}</span>'
        if p["sale_price"]:
            price_html += f'<span class="price-old">{fmt_mmk(p["price"])}</span>'

        img_html = (
            f'<img src="{p["image"]}" alt="{name}">'
            if p["image"]
            else f'<span>{cname}</span>'
        )
        feat_html = '<span class="feat-badge">⭐ Featured</span>' if p["is_featured"] else ""
        badge_html = f'<span class="badge">{p["badge"]}</span>' if p["badge"] else ""
        out_of_stock = p["stock"] <= 0
        btn_label = (
            ("ပစ္စည်းကုန်နေပါပြီ" if lang == "mm" else "Out of Stock")
            if out_of_stock
            else ("ခြင်းထဲထည့်မည်" if lang == "mm" else "Add to Cart")
        )
        disabled_attr = "disabled style='opacity:0.55;width:100%;'" if out_of_stock else "style='width:100%;'"
        card_cls = "card featured-card" if p["is_featured"] else "card"

        cards_html.append(f"""
        <div class="{card_cls}">
          <div>
            <a href="/product/{p['id']}" style="text-decoration:none;color:inherit;">
              <div class="img-box">{img_html}</div>
            </a>
            <div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:4px;align-items:center;">
              {feat_html}
              {badge_html}
              <span class="shop-tag">🏪 {p['shop_name']}</span>
            </div>
            <h3 style="margin:6px 0 4px;font-size:1.03rem;">
              <a href="/product/{p['id']}" style="text-decoration:none;color:inherit;">{name}</a>
            </h3>
            <div>{price_html}</div>
            <div class="muted" style="margin-top:4px;">
              {cname} · {'လက်ကျန်' if lang == 'mm' else 'Stock'}: {p['stock']}
            </div>
          </div>
          <div style="display:flex;gap:6px;">
            <form method="post" action="/cart/add/{p['id']}" style="flex:1;margin:0;">
              <button class="btn btn-primary" type="submit" {disabled_attr}>{btn_label}</button>
            </form>
            <a class="btn" href="/product/{p['id']}">{'ကြည့်ရန်' if lang == 'mm' else 'Details'}</a>
          </div>
        </div>
        """)

    hero_cta = ""
    if not user:
        hero_cta = f"""
        <a class="btn" href="/register" style="background:#fff;color:#0f766e;border:none;font-weight:700;">
          {'ဝယ်သူ / ရောင်းသူ အကောင့်ဖွင့်ရန်' if lang == 'mm' else 'Register (Buyer / Seller)'}
        </a>
        """
    elif user["role"] == "seller":
        hero_cta = f"""
        <a class="btn" href="/seller" style="background:#fff;color:#0f766e;border:none;font-weight:700;">
          🏪 {'ကိုယ့်ဆိုင် စီမံရန်' if lang == 'mm' else 'Manage My Shop'}
        </a>
        """

    body = f"""
    <div class="hero">
      <div>
        <h2 style="margin:0 0 4px;font-size:1.22rem;">
          {'ရန်ကုန်မြို့တွင်း Pay・Bank・COD ဖြင့် ဝယ်ယူရောင်းချနိုင်သော ဈေးကွက်' if lang == 'mm' else 'Yangon Marketplace — Pay, Bank & COD'}
        </h2>
        <div style="opacity:0.92;font-size:0.9rem;">
          {'KBZPay, WavePay, AYA Pay, CB Pay, Bank Transfer နှင့် Cash on Delivery တို့ဖြင့် ဝယ်ယူနိုင်ပါသည်' if lang == 'mm' else 'Supports KBZPay, WavePay, AYA Pay, CB Pay, Bank Transfer & COD'}
        </div>
      </div>
      {hero_cta}
    </div>

    <form method="get" style="display:flex;gap:8px;margin-bottom:12px;">
      <input type="hidden" name="cat" value="{selected_cat}">
      <input type="text" name="q" value="{q}" placeholder="{'ပစ္စည်း သို့မဟုတ် ဆိုင်နာမည် ရှာရန်...' if lang == 'mm' else 'Search products or shops...'}" style="margin:0;">
      <button class="btn btn-primary" type="submit">{'ရှာမည်' if lang == 'mm' else 'Search'}</button>
    </form>

    <div class="pills">{''.join(pills_html)}</div>

    <div class="grid">
      {''.join(cards_html) if cards_html else f'<p>{"ပစ္စည်းမတွေ့ပါ။" if lang == "mm" else "No products found."}</p>'}
    </div>
    """
    return page_shell("Store", body, active_nav="store")


@app.route("/product/<int:pid>", methods=["GET", "POST"])
def product_detail(pid):
    lang = get_lang()
    user = current_user()
    db = get_db()
    prod = db.execute("SELECT * FROM products WHERE id = ?", (pid,)).fetchone()
    if not prod:
        return redirect(url_for("home"))

    if request.method == "POST":
        rname = (user["name"] if user else request.form.get("reviewer_name", "")).strip()
        rating = int(request.form.get("rating", "5"))
        comment = request.form.get("comment", "").strip()
        if rname and comment:
            db.execute(
                "INSERT INTO reviews (product_id, reviewer_name, rating, comment, created_at) VALUES (?, ?, ?, ?, ?)",
                (pid, rname, rating, comment, datetime.now().strftime("%Y-%m-%d %H:%M")),
            )
            db.commit()
            session["flash"] = "Review တင်ပြီးပါပြီ။"
            return redirect(url_for("product_detail", pid=pid))

    reviews = db.execute(
        "SELECT * FROM reviews WHERE product_id = ? ORDER BY id DESC", (pid,)
    ).fetchall()

    name = prod["name_mm"] if lang == "mm" else prod["name_en"]
    cname = cat_name(prod["category"], lang)
    eff_price = prod["sale_price"] if prod["sale_price"] else prod["price"]
    price_html = f'<span class="price-now">{fmt_mmk(eff_price)}</span>'
    if prod["sale_price"]:
        price_html += f'<span class="price-old">{fmt_mmk(prod["price"])}</span>'

    img_html = (
        f'<img src="{prod["image"]}" alt="{name}">'
        if prod["image"]
        else f'<span>{cname}</span>'
    )

    rev_html = []
    for r in reviews:
        stars = "⭐" * int(r["rating"])
        rev_html.append(f"""
        <div style="padding:10px 0;border-bottom:1px solid var(--border);">
          <strong>{r['reviewer_name']}</strong> <span>{stars}</span>
          <div class="muted">{r['created_at']}</div>
          <div style="margin-top:4px;">{r['comment']}</div>
        </div>
        """)

    default_rname = user["name"] if user else ""

    body = f"""
    <a class="btn" href="/" style="margin-bottom:14px;">← {'နောက်သို့' if lang == 'mm' else 'Back'}</a>
    <div class="card" style="margin-bottom:16px;">
      <div class="img-box" style="height:220px;">{img_html}</div>
      <div>
        <span class="shop-tag">🏪 {prod['shop_name']}</span> <span class="muted">{cname}</span>
        <h2 style="margin:6px 0;">{name}</h2>
        <div>{price_html}</div>
        <p class="muted">{'လက်ကျန်အရေအတွက်' if lang == 'mm' else 'Available Stock'}: {prod['stock']}</p>
        <form method="post" action="/cart/add/{prod['id']}">
          <button class="btn btn-primary" type="submit" {'disabled' if prod['stock'] <= 0 else ''}>
            {'ခြင်းထဲထည့်မည်' if lang == 'mm' else 'Add to Cart'}
          </button>
        </form>
      </div>
    </div>

    <div class="card">
      <h3>{'ဝယ်ယူသူများ၏ သုံးသပ်ချက်များ' if lang == 'mm' else 'Customer Reviews'} ({len(reviews)})</h3>
      <form method="post" style="margin-bottom:14px;">
        <div class="field">
          <label>{'သင့်အမည်' if lang == 'mm' else 'Your Name'}</label>
          <input type="text" name="reviewer_name" value="{default_rname}" required>
        </div>
        <div class="field">
          <label>Rating</label>
          <select name="rating">
            <option value="5">⭐⭐⭐⭐⭐ (5)</option>
            <option value="4">⭐⭐⭐⭐ (4)</option>
            <option value="3">⭐⭐⭐ (3)</option>
          </select>
        </div>
        <div class="field">
          <label>{'မှတ်ချက်' if lang == 'mm' else 'Comment'}</label>
          <textarea name="comment" rows="2" required></textarea>
        </div>
        <button class="btn btn-primary" type="submit">{'Review ရေးမည်' if lang == 'mm' else 'Submit Review'}</button>
      </form>
      {''.join(rev_html) if rev_html else f'<p class="muted">{"Review မရှိသေးပါ။" if lang == "mm" else "No reviews yet."}</p>'}
    </div>
    """
    return page_shell(name, body, active_nav="store")


@app.route("/cart/add/<int:pid>", methods=["POST"])
def add_to_cart(pid):
    db = get_db()
    prod = db.execute("SELECT * FROM products WHERE id = ?", (pid,)).fetchone()
    if prod and prod["stock"] > 0:
        cart = session.get("cart", {})
        key = str(pid)
        current_qty = cart.get(key, 0)
        if current_qty < prod["stock"]:
            cart[key] = current_qty + 1
            session["cart"] = cart
            session["flash"] = "ခြင်းထဲ ထည့်ပြီးပါပြီ။ / Added to cart."
        else:
            session["flash"] = "လက်ကျန်ပစ္စည်း အရေအတွက် ပြည့်နေပါပြီ။"
    return redirect(request.referrer or url_for("home"))


@app.route("/cart/update/<int:pid>/<action>", methods=["POST"])
def update_cart(pid, action):
    cart = session.get("cart", {})
    key = str(pid)
    if key in cart:
        if action == "inc":
            cart[key] += 1
        elif action == "dec":
            cart[key] -= 1
            if cart[key] <= 0:
                del cart[key]
        elif action == "del":
            del cart[key]
        session["cart"] = cart
    return redirect(url_for("cart_view"))


@app.route("/cart", methods=["GET", "POST"])
def cart_view():
    lang = get_lang()
    user = current_user()
    db = get_db()
    cart = session.get("cart", {})

    rows = []
    subtotal = 0
    cart_items = []
    for k, qty in list(cart.items()):
        prod = db.execute("SELECT * FROM products WHERE id = ?", (int(k),)).fetchone()
        if prod and qty > 0:
            name = prod["name_mm"] if lang == "mm" else prod["name_en"]
            unit = prod["sale_price"] if prod["sale_price"] else prod["price"]
            line = unit * qty
            subtotal += line
            cart_items.append((prod, qty, unit, line))
            rows.append(f"""
            <tr>
              <td>{name}<br><span class="muted">🏪 {prod['shop_name']}</span></td>
              <td>
                <div style="display:flex;gap:4px;align-items:center;">
                  <form method="post" action="/cart/update/{prod['id']}/dec" style="margin:0;">
                    <button class="btn btn-sm" type="submit">-</button>
                  </form>
                  <span style="padding:0 6px;font-weight:700;">{qty}</span>
                  <form method="post" action="/cart/update/{prod['id']}/inc" style="margin:0;">
                    <button class="btn btn-sm" type="submit">+</button>
                  </form>
                </div>
              </td>
              <td>{fmt_mmk(unit)}</td>
              <td>{fmt_mmk(line)}</td>
              <td>
                <form method="post" action="/cart/update/{prod['id']}/del" style="margin:0;">
                  <button class="btn btn-sm btn-danger" type="submit">x</button>
                </form>
              </td>
            </tr>
            """)

    coupon_code = session.get("coupon", "")
    discount_pct = COUPONS.get(coupon_code, 0)
    discount_amt = int(subtotal * discount_pct / 100)
    final_total = max(0, subtotal - discount_amt)

    if request.method == "POST":
        form_type = request.form.get("form_type")
        if form_type == "apply_coupon":
            code = request.form.get("coupon_code", "").strip().upper()
            if code in COUPONS:
                session["coupon"] = code
                session["flash"] = f"Coupon {code} ({COUPONS[code]}% OFF) အသုံးပြုပြီးပါပြီ။"
            else:
                session["coupon"] = ""
                session["flash"] = "Coupon code မမှန်ပါ။ (စမ်းသုံးရန်: YANGON10)"
            return redirect(url_for("cart_view"))

        if form_type == "checkout" and cart_items:
            cname = request.form.get("customer_name", "").strip()
            phone = request.form.get("phone", "").strip()
            address = request.form.get("address", "").strip()
            payment = request.form.get("payment_method", "Cash on Delivery")
            pay_ref = request.form.get("pay_ref", "").strip()
            comm_rate = float(get_setting(db, "commission_rate", "5") or "5")

            if cname and phone and address:
                by_seller = {}
                for prod, qty, unit, line in cart_items:
                    sid = prod["seller_id"]
                    by_seller.setdefault(sid, {"shop": prod["shop_name"], "items": [], "sub": 0})
                    by_seller[sid]["items"].append(f"{prod['name_mm']} x{qty}")
                    by_seller[sid]["sub"] += line
                    new_stock = max(0, prod["stock"] - qty)
                    db.execute("UPDATE products SET stock = ? WHERE id = ?", (new_stock, prod["id"]))

                created_ids = []
                for sid, info in by_seller.items():
                    s_row = db.execute("SELECT is_official FROM users WHERE id = ?", (sid,)).fetchone()
                    is_off = (s_row["is_official"] == 1) if s_row else False
                    effective_rate = 0.0 if is_off else comm_rate

                    s_disc = int(info["sub"] * discount_pct / 100)
                    s_total = max(0, info["sub"] - s_disc)
                    comm_amt = int(round(s_total * effective_rate / 100.0))
                    seller_net = max(0, s_total - comm_amt)

                    cur = db.execute(
                        """
                        INSERT INTO orders
                        (buyer_id, seller_id, shop_name, customer_name, phone, address, payment_method, pay_ref,
                         coupon_code, discount_amount, total_amount, commission_rate, commission_amount, seller_payout,
                         items_summary, status, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
                        """,
                        (
                            user["id"] if user else None,
                            sid,
                            info["shop"],
                            cname,
                            phone,
                            address,
                            payment,
                            pay_ref,
                            coupon_code,
                            s_disc,
                            s_total,
                            effective_rate,
                            comm_amt,
                            seller_net,
                            ", ".join(info["items"]),
                            datetime.now().strftime("%Y-%m-%d %H:%M"),
                        ),
                    )
                    created_ids.append(f"#{cur.lastrowid}")

                db.commit()
                session["cart"] = {}
                session["coupon"] = ""

                return page_shell(
                    "Order Confirmed",
                    f"""
                    <div class="card">
                      <h2>🎉 {'မှာယူမှု အောင်မြင်ပါပြီ!' if lang == 'mm' else 'Order Placed Successfully!'}</h2>
                      <p>Order ID: <strong>{', '.join(created_ids)}</strong></p>
                      <p>{'စုစုပေါင်းကျသင့်ငွေ' if lang == 'mm' else 'Total'}: <strong>{fmt_mmk(final_total)}</strong> ({payment})</p>
                      {f'<p>{"ငွေလွှဲအတည်ပြုချက်" if lang == "mm" else "Payment Ref"}: <strong>{pay_ref}</strong></p>' if pay_ref else ''}
                      <div style="display:flex;gap:8px;flex-wrap:wrap;">
                        <a class="btn btn-primary" href="/my-orders?phone={phone}">
                          {'Order စာရင်းကြည့်ရန်' if lang == 'mm' else 'View My Orders'}
                        </a>
                        <a class="btn" href="/">{'ဆိုင်သို့ပြန်သွားရန်' if lang == 'mm' else 'Continue Shopping'}</a>
                      </div>
                    </div>
                    """,
                    active_nav="cart",
                )

    default_name = user["name"] if user else ""
    default_phone = user["phone"] if user else ""
    default_addr = (user["address"] or "") if user else ""

    pay_opts_html = "".join(
        f'<option value="{val}">{label}</option>' for val, label in PAYMENT_OPTIONS
    )
    pay_summary_html = get_seller_payment_summary(db, cart_items) if cart_items else ""

    checkout_section = ""
    if rows:
        checkout_section = f"""
        <form method="post" class="card" style="margin-top:14px;">
          <input type="hidden" name="form_type" value="apply_coupon">
          <label>{'Discount Coupon Code (ဥပမာ - YANGON10)' if lang == 'mm' else 'Promo / Coupon Code (e.g. YANGON10)'}</label>
          <div style="display:flex;gap:8px;">
            <input type="text" name="coupon_code" value="{coupon_code}" placeholder="YANGON10" style="margin:0;">
            <button class="btn" type="submit">{'အသုံးပြုမည်' if lang == 'mm' else 'Apply'}</button>
          </div>
        </form>

        <form method="post" class="card" style="margin-top:14px;">
          <input type="hidden" name="form_type" value="checkout">
          <h3>{'အိမ်အရောက်ပို့ရန် နှင့် ငွေပေးချေမှု အချက်အလက်' if lang == 'mm' else 'Delivery & Payment Details'}</h3>
          <div class="field">
            <label>{'ဝယ်သူအမည်' if lang == 'mm' else 'Full Name'}</label>
            <input type="text" name="customer_name" value="{default_name}" required>
          </div>
          <div class="field">
            <label>{'ဖုန်းနံပါတ်' if lang == 'mm' else 'Phone Number'}</label>
            <input type="text" name="phone" value="{default_phone}" placeholder="09..." required>
          </div>
          <div class="field">
            <label>{'ပို့ဆောင်ရမည့် လိပ်စာ (မြို့နယ် / လမ်း / အိမ်နံပါတ်)' if lang == 'mm' else 'Delivery Address'}</label>
            <textarea name="address" rows="2" required>{default_addr}</textarea>
          </div>
          <div class="field">
            <label>{'ငွေပေးချေမှုနည်းလမ်း (Pay / Bank / COD)' if lang == 'mm' else 'Payment Method (Pay / Bank / COD)'}</label>
            <select name="payment_method">{pay_opts_html}</select>
          </div>

          <div class="pay-box">
            <div style="font-weight:700;margin-bottom:6px;">
              💳 {'ငွေလွှဲရန် Pay / Bank အကောင့် အချက်အလက်များ' if lang == 'mm' else 'Pay / Bank Account Details'}
            </div>
            {pay_summary_html}
          </div>

          <div class="field">
            <label>{'ငွေလွှဲပြီးပါက Transaction ID / ငွေလွှဲသူအမည် / မှတ်ချက် ထည့်ပါ' if lang == 'mm' else 'Transaction ID / Sender Name / Note (if prepaid)'}</label>
            <input type="text" name="pay_ref" placeholder="e.g. TXN123456 - Mg Mg (COD ဖြစ်ပါက မထည့်လည်းရပါသည်)">
          </div>
          <button class="btn btn-primary" type="submit">{'Order တင်မည်' if lang == 'mm' else 'Place Order'}</button>
        </form>
        """

    body = f"""
    <h2>{'ဈေးဝယ်ခြင်းတောင်း' if lang == 'mm' else 'Shopping Cart'}</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>{'ပစ္စည်း' if lang == 'mm' else 'Item'}</th>
            <th>{'အရေအတွက်' if lang == 'mm' else 'Qty'}</th>
            <th>{'ဈေးနှုန်း' if lang == 'mm' else 'Price'}</th>
            <th>{'သင့်ငွေ' if lang == 'mm' else 'Subtotal'}</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {''.join(rows) if rows else f'<tr><td colspan="5">{"ခြင်းထဲမှာ ပစ္စည်းမရှိသေးပါ။" if lang == "mm" else "Your cart is empty."}</td></tr>'}
        </tbody>
      </table>
    </div>
    <div style="text-align:right;margin-top:12px;">
      <div>Subtotal: <strong>{fmt_mmk(subtotal)}</strong></div>
      {f'<div style="color:#ea580c;">Discount ({coupon_code}): -{fmt_mmk(discount_amt)}</div>' if discount_amt > 0 else ''}
      <div style="font-size:1.15rem;font-weight:800;margin-top:4px;">
        {'စုစုပေါင်းကျသင့်ငွေ' if lang == 'mm' else 'Total'}: {fmt_mmk(final_total)}
      </div>
    </div>
    {checkout_section}
    """
    return page_shell("Cart", body, active_nav="cart")


@app.route("/my-orders")
def my_orders():
    lang = get_lang()
    user = current_user()
    db = get_db()
    phone = request.args.get("phone", "").strip()

    if user:
        orders = db.execute(
            "SELECT * FROM orders WHERE buyer_id = ? OR phone = ? ORDER BY id DESC",
            (user["id"], user["phone"]),
        ).fetchall()
    elif phone:
        orders = db.execute(
            "SELECT * FROM orders WHERE phone LIKE ? ORDER BY id DESC",
            (f"%{phone}%",),
        ).fetchall()
    else:
        orders = []

    cards = []
    for o in orders:
        cards.append(f"""
        <div class="card" style="margin-top:12px;">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
            <div><strong>Order #{o['id']}</strong> · <span class="shop-tag">🏪 {o['shop_name']}</span></div>
            <span class="status-pill">{o['status']}</span>
          </div>
          <div>{o['items_summary']}</div>
          <div class="muted">{o['customer_name']} · {o['phone']} · {o['address']}</div>
          <div>
            <strong>{fmt_mmk(o['total_amount'])}</strong> · {o['payment_method']}
            {f'({o["pay_ref"]})' if o['pay_ref'] else ''} ·
            <span class="muted">{o['created_at']}</span>
          </div>
        </div>
        """)

    search_box = (
        ""
        if user
        else f"""
        <form method="get" class="card">
          <p class="muted" style="margin:0;">
            {'အကောင့်ဝင်ထားရင် ကိုယ့် Order တွေ အလိုအလျောက် ပေါ်ပါမည်။ အကောင့်မဝင်ထားပါက ဖုန်းနံပါတ်ဖြင့် ရှာနိုင်ပါသည်။' if lang == 'mm' else 'Login to see all your orders, or search by phone number below.'}
          </p>
          <div style="display:flex;gap:8px;">
            <input type="text" name="phone" value="{phone}" placeholder="09..." style="margin:0;">
            <button class="btn btn-primary" type="submit">{'ရှာမည်' if lang == 'mm' else 'Search'}</button>
          </div>
        </form>
        """
    )

    body = f"""
    <h2>{'မှာယူထားသော Order များ' if lang == 'mm' else 'My Orders'}</h2>
    {search_box}
    {''.join(cards) if cards else f'<p class="muted" style="margin-top:12px;">{"Order မှတ်တမ်း မရှိသေးပါ။" if lang == "mm" else "No orders found."}</p>'}
    """
    return page_shell("My Orders", body, active_nav="orders")


@app.route("/seller", methods=["GET", "POST"])
def seller_panel():
    lang = get_lang()
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    if user["role"] != "seller":
        session["flash"] = "ရောင်းသူအဖြစ် ပစ္စည်းတင်ရန် Profile ထဲမှာ Account Role ကို Seller သို့ ပြောင်းပါ။"
        return redirect(url_for("profile"))

    db = get_db()
    shop_name = user["shop_name"] or f"{user['name']}'s Shop"
    comm_rate = 0.0 if user["is_official"] else float(get_setting(db, "commission_rate", "5") or "5")
    seller_fee = int(get_setting(db, "seller_fee_mmk", "5000") or "5000")
    featured_fee = int(get_setting(db, "featured_fee_mmk", "3000") or "3000")
    owner_pay = get_setting(db, "owner_pay_info", DEFAULT_OWNER_PAY)

    if request.method == "POST":
        action = request.form.get("action")
        if action == "submit_sub_ref":
            ref = request.form.get("sub_pay_ref", "").strip()
            if ref:
                db.execute("UPDATE users SET sub_pay_ref = ? WHERE id = ?", (ref, user["id"]))
                db.commit()
                session["flash"] = "ဆိုင်ဖွင့်ခ ငွေလွှဲ Ref တင်ပြီးပါပြီ။ Admin အတည်ပြုချက် စောင့်ပါ။"
            return redirect(url_for("seller_panel"))

        if user["seller_approved"] != 1:
            session["flash"] = "Admin Approve မရသေးခင် ပစ္စည်းတင်၍ မရသေးပါ။"
            return redirect(url_for("seller_panel"))

        if action == "add_product":
            name_mm = request.form.get("name_mm", "").strip()
            name_en = request.form.get("name_en", "").strip() or name_mm
            price = int(request.form.get("price", "0") or "0")
            sale_raw = request.form.get("sale_price", "").strip()
            sale_price = int(sale_raw) if sale_raw else None
            category = request.form.get("category", "Groceries")
            stock = int(request.form.get("stock", "10") or "10")
            image = request.form.get("image", "").strip()
            badge = request.form.get("badge", "").strip()
            if name_mm and price > 0:
                db.execute(
                    """
                    INSERT INTO products
                    (seller_id, shop_name, name_mm, name_en, price, sale_price, category, stock, image, badge, is_featured)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                    """,
                    (user["id"], shop_name, name_mm, name_en, price, sale_price, category, stock, image, badge),
                )
                db.commit()
                session["flash"] = "ပစ္စည်းအသစ် တင်ပြီးပါပြီ။"

        elif action == "edit_product":
            pid = int(request.form.get("product_id", "0"))
            price = int(request.form.get("price", "0") or "0")
            sale_raw = request.form.get("sale_price", "").strip()
            sale_price = int(sale_raw) if sale_raw else None
            stock = int(request.form.get("stock", "0") or "0")
            db.execute(
                "UPDATE products SET price = ?, sale_price = ?, stock = ? WHERE id = ? AND seller_id = ?",
                (price, sale_price, stock, pid, user["id"]),
            )
            db.commit()
            session["flash"] = "ဈေးနှုန်းနှင့် Stock ပြင်ပြီးပါပြီ။"

        elif action == "delete_product":
            pid = int(request.form.get("product_id", "0"))
            db.execute("DELETE FROM products WHERE id = ? AND seller_id = ?", (pid, user["id"]))
            db.commit()
            session["flash"] = "ပစ္စည်းဖျက်ပြီးပါပြီ။"

        elif action == "update_order":
            oid = int(request.form.get("order_id", "0"))
            status = request.form.get("status", "Pending")
            db.execute(
                "UPDATE orders SET status = ? WHERE id = ? AND seller_id = ?",
                (status, oid, user["id"]),
            )
            db.commit()
            session["flash"] = f"Order #{oid} status ကို {status} သို့ ပြောင်းပြီးပါပြီ။"

        return redirect(url_for("seller_panel"))

    if user["seller_approved"] != 1:
        pending_body = f"""
        <div class="warn-box">
          <h3 style="margin:0 0 6px;">⏳ ဆိုင်ဖွင့်ခွင့် Admin အတည်ပြုချက် စောင့်ဆိုင်းနေပါသည်</h3>
          <p style="margin:0 0 8px;">
            ဆိုင်ဖွင့်ခ / လစဉ်ကြေး <strong>{fmt_mmk(seller_fee)}</strong> ကို အောက်ပါ Admin Pay အကောင့်သို့ လွှဲပြီး Transaction ID ထည့်ပေးပါ။
          </p>
          <p style="margin:0 0 10px;"><strong>{owner_pay}</strong></p>
          <form method="post" style="display:flex;gap:8px;flex-wrap:wrap;">
            <input type="hidden" name="action" value="submit_sub_ref">
            <input type="text" name="sub_pay_ref" value="{user['sub_pay_ref'] or ''}" placeholder="Transaction ID ထည့်ရန်" style="max-width:280px;margin:0;" required>
            <button class="btn btn-primary" type="submit">ငွေလွှဲ Ref တင်မည်</button>
          </form>
        </div>
        """
        return page_shell("Seller Approval Pending", pending_body, active_nav="seller")

    my_products = db.execute(
        "SELECT * FROM products WHERE seller_id = ? ORDER BY id DESC", (user["id"],)
    ).fetchall()
    my_orders = db.execute(
        "SELECT * FROM orders WHERE seller_id = ? ORDER BY id DESC", (user["id"],)
    ).fetchall()

    gross_sales = sum(o["total_amount"] for o in my_orders if o["status"] != "Cancelled")
    net_payout = sum(o["seller_payout"] for o in my_orders if o["status"] != "Cancelled")
    pending_count = sum(1 for o in my_orders if o["status"] == "Pending")

    prod_rows = []
    for p in my_products:
        feat_tag = "⭐ Featured" if p["is_featured"] else "Standard"
        prod_rows.append(f"""
        <tr>
          <td>
            <strong>{p['name_mm']}</strong><br>
            <span class="muted">{cat_name(p['category'], lang)} · {feat_tag}</span>
          </td>
          <td>
            <form method="post" style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0;">
              <input type="hidden" name="action" value="edit_product">
              <input type="hidden" name="product_id" value="{p['id']}">
              <input type="number" name="price" value="{p['price']}" style="width:95px;margin:0;" title="Price">
              <input type="number" name="sale_price" value="{p['sale_price'] or ''}" placeholder="Sale" style="width:95px;margin:0;" title="Sale Price">
              <input type="number" name="stock" value="{p['stock']}" style="width:70px;margin:0;" title="Stock">
              <button class="btn btn-sm btn-primary" type="submit">Save</button>
            </form>
          </td>
          <td>
            <form method="post" style="margin:0;">
              <input type="hidden" name="action" value="delete_product">
              <input type="hidden" name="product_id" value="{p['id']}">
              <button class="btn btn-sm btn-danger" type="submit">Delete</button>
            </form>
          </td>
        </tr>
        """)

    order_rows = []
    for o in my_orders:
        order_rows.append(f"""
        <tr>
          <td><strong>#{o['id']}</strong><br><span class="muted">{o['created_at']}</span></td>
          <td>
            <strong>{o['customer_name']}</strong> ({o['phone']})<br>
            <span class="muted">{o['address']}</span><br>
            <div>{o['items_summary']}</div>
          </td>
          <td>
            <strong>{fmt_mmk(o['total_amount'])}</strong><br>
            <span class="muted">Net: {fmt_mmk(o['seller_payout'])} (Fee: {fmt_mmk(o['commission_amount'])})</span><br>
            <span class="muted">{o['payment_method']} {f'· {o["pay_ref"]}' if o['pay_ref'] else ''}</span>
          </td>
          <td>
            <form method="post" style="display:flex;gap:6px;margin:0;">
              <input type="hidden" name="action" value="update_order">
              <input type="hidden" name="order_id" value="{o['id']}">
              <select name="status" style="margin:0;width:auto;">
                <option value="Pending" {'selected' if o['status']=='Pending' else ''}>Pending</option>
                <option value="Confirmed" {'selected' if o['status']=='Confirmed' else ''}>Confirmed</option>
                <option value="Shipping" {'selected' if o['status']=='Shipping' else ''}>Shipping</option>
                <option value="Delivered" {'selected' if o['status']=='Delivered' else ''}>Delivered</option>
                <option value="Cancelled" {'selected' if o['status']=='Cancelled' else ''}>Cancelled</option>
              </select>
              <button class="btn btn-sm btn-primary" type="submit">Save</button>
            </form>
          </td>
        </tr>
        """)

    body = f"""
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px;">
      <h2 style="margin:0;">🏪 {shop_name} — Seller Dashboard</h2>
      <a class="btn" href="/profile">Pay / Bank & ဆိုင်ပြင်ရန်</a>
    </div>

    <div class="pay-box">
      <strong>ℹ️ Platform Policy:</strong>
      ရောင်းချမှုအပေါ် Platform Commission <strong>{comm_rate:.0f}%</strong> ရှိပါသည်။
      ပစ္စည်းကို Homepage ထိပ်ဆုံး (⭐ Featured) မှာ ကြော်ငြာလိုပါက <strong>{fmt_mmk(featured_fee)}</strong> ဖြင့် Admin ဆီ ဆက်သွယ်နိုင်ပါသည်။
    </div>

    <div class="stat-grid">
      <div class="stat-card">
        <div class="muted">စုစုပေါင်းရောင်းရငွေ (Gross)</div>
        <div class="stat-num">{fmt_mmk(gross_sales)}</div>
      </div>
      <div class="stat-card">
        <div class="muted">ရောင်းသူရမည့် အသားတင်ငွေ (Net)</div>
        <div class="stat-num">{fmt_mmk(net_payout)}</div>
      </div>
      <div class="stat-card">
        <div class="muted">Order စုစုပေါင်း</div>
        <div class="stat-num">{len(my_orders)}</div>
      </div>
      <div class="stat-card">
        <div class="muted">Pending Orders</div>
        <div class="stat-num">{pending_count}</div>
      </div>
    </div>

    <form method="post" class="card" style="margin-bottom:18px;">
      <h3>➕ ပစ္စည်းအသစ်တင်ရန် (Add Product)</h3>
      <input type="hidden" name="action" value="add_product">
      <div class="field">
        <label>ပစ္စည်းအမည် (မြန်မာ)</label>
        <input type="text" name="name_mm" required>
      </div>
      <div class="field">
        <label>Product Name (English)</label>
        <input type="text" name="name_en">
      </div>
      <div class="field">
        <label>အမျိုးအစား (Category)</label>
        <select name="category">
          <option value="Groceries">စားသောက်ကုန် (Groceries)</option>
          <option value="Fashion">ဖက်ရှင် (Fashion)</option>
          <option value="Electronics">အီလက်ထရောနစ် (Electronics)</option>
          <option value="Lifestyle">လူသုံးကုန် (Lifestyle)</option>
        </select>
      </div>
      <div class="field">
        <label>မူရင်းဈေးနှုန်း (MMK)</label>
        <input type="number" name="price" required>
      </div>
      <div class="field">
        <label>Discount / Sale ဈေးနှုန်း (MMK - Optional)</label>
        <input type="number" name="sale_price">
      </div>
      <div class="field">
        <label>Stock အရေအတွက်</label>
        <input type="number" name="stock" value="10">
      </div>
      <div class="field">
        <label>Badge (ဥပမာ - New Arrival, Best Seller, Sale)</label>
        <input type="text" name="badge" placeholder="New Arrival">
      </div>
      <div class="field">
        <label>ပစ္စည်းဓာတ်ပုံ Link (URL - Optional)</label>
        <input type="text" name="image" placeholder="https://...">
      </div>
      <button class="btn btn-primary" type="submit">ပစ္စည်းတင်မည်</button>
    </form>

    <h3>📦 ကိုယ့်ဆိုင်မှ ပစ္စည်းစာရင်း</h3>
    <div class="table-wrap" style="margin-bottom:20px;">
      <table>
        <thead>
          <tr>
            <th>ပစ္စည်း</th>
            <th>ဈေးနှုန်း / Sale / Stock</th>
            <th>ဖျက်ရန်</th>
          </tr>
        </thead>
        <tbody>
          {''.join(prod_rows) if prod_rows else '<tr><td colspan="3">ပစ္စည်း မတင်ရသေးပါ။</td></tr>'}
        </tbody>
      </table>
    </div>

    <h3>🧾 ဆိုင်သို့ တက်လာသော Order များ</h3>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>ဝယ်သူနှင့် ပစ္စည်း</th>
            <th>ကျသင့်ငွေ / Net / Pay</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {''.join(order_rows) if order_rows else '<tr><td colspan="4">Order မရှိသေးပါ။</td></tr>'}
        </tbody>
      </table>
    </div>
    """
    return page_shell("Seller Dashboard", body, active_nav="seller")


@app.route("/admin", methods=["GET", "POST"])
def admin_view():
    db = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "login":
            if request.form.get("pin", "").strip() == ADMIN_PIN:
                session["is_admin"] = True
                session["flash"] = "Admin Login အောင်မြင်ပါသည်။"
            else:
                session["flash"] = "Admin PIN မမှန်ပါ။"
            return redirect(url_for("admin_view"))

        if session.get("is_admin"):
            if action == "save_revenue_settings":
                comm = request.form.get("commission_rate", "5").strip() or "5"
                sfee = request.form.get("seller_fee_mmk", "5000").strip() or "5000"
                ffee = request.form.get("featured_fee_mmk", "3000").strip() or "3000"
                opay = request.form.get("owner_pay_info", DEFAULT_OWNER_PAY).strip()
                req_app = "1" if request.form.get("require_seller_approval") == "1" else "0"
                set_setting(db, "commission_rate", comm)
                set_setting(db, "seller_fee_mmk", sfee)
                set_setting(db, "featured_fee_mmk", ffee)
                set_setting(db, "owner_pay_info", opay)
                set_setting(db, "require_seller_approval", req_app)
                db.commit()
                session["flash"] = "Platform ဝင်ငွေ/ကော်မရှင် ဆက်တင်များ သိမ်းပြီးပါပြီ။"

            elif action == "toggle_approve_seller":
                uid = int(request.form.get("user_id", "0"))
                u = db.execute("SELECT seller_approved FROM users WHERE id = ?", (uid,)).fetchone()
                if u:
                    new_val = 0 if u["seller_approved"] == 1 else 1
                    paid_val = 1 if new_val == 1 else 0
                    db.execute(
                        "UPDATE users SET seller_approved = ?, sub_fee_paid = ? WHERE id = ?",
                        (new_val, paid_val, uid),
                    )
                    db.commit()
                    session["flash"] = "ရောင်းသူ ခွင့်ပြုချက် အခြေအနေ ပြောင်းပြီးပါပြီ။"

            elif action == "toggle_official":
                uid = int(request.form.get("user_id", "0"))
                u = db.execute("SELECT is_official FROM users WHERE id = ?", (uid,)).fetchone()
                if u:
                    new_val = 0 if u["is_official"] == 1 else 1
                    db.execute("UPDATE users SET is_official = ? WHERE id = ?", (new_val, uid))
                    db.commit()
                    session["flash"] = "Official Shop (0% Commission) သတ်မှတ်ချက် ပြောင်းပြီးပါပြီ။"

            elif action == "toggle_featured":
                pid = int(request.form.get("product_id", "0"))
                p = db.execute("SELECT is_featured FROM products WHERE id = ?", (pid,)).fetchone()
                if p:
                    new_val = 0 if p["is_featured"] == 1 else 1
                    db.execute("UPDATE products SET is_featured = ? WHERE id = ?", (new_val, pid))
                    db.commit()
                    session["flash"] = "Featured ကြော်ငြာ အခြေအနေ ပြောင်းပြီးပါပြီ။"

            elif action == "delete_product":
                db.execute("DELETE FROM products WHERE id = ?", (int(request.form.get("product_id", "0")),))
                db.commit()
                session["flash"] = "ပစ္စည်းဖျက်ပြီးပါပြီ။"

            elif action == "update_order":
                db.execute(
                    "UPDATE orders SET status = ? WHERE id = ?",
                    (request.form.get("status", "Pending"), int(request.form.get("order_id", "0"))),
                )
                db.commit()
                session["flash"] = "Order status ပြောင်းပြီးပါပြီ။"

        return redirect(url_for("admin_view"))

    if not session.get("is_admin"):
        return page_shell(
            "Admin",
            """
            <div class="card" style="max-width:400px;margin:20px auto;">
              <h2>🔐 Platform Admin Login</h2>
              <form method="post">
                <input type="hidden" name="action" value="login">
                <div class="field">
                  <label>Admin PIN (Default: 1234)</label>
                  <input type="password" name="pin" required>
                </div>
                <button class="btn btn-primary" type="submit" style="width:100%;">Login</button>
              </form>
            </div>
            """,
        )

    comm_rate = get_setting(db, "commission_rate", "5")
    seller_fee = int(get_setting(db, "seller_fee_mmk", "5000") or "5000")
    featured_fee = int(get_setting(db, "featured_fee_mmk", "3000") or "3000")
    owner_pay = get_setting(db, "owner_pay_info", DEFAULT_OWNER_PAY)
    req_app = get_setting(db, "require_seller_approval", "1")

    users = db.execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    products = db.execute("SELECT * FROM products ORDER BY is_featured DESC, id DESC").fetchall()
    orders = db.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()

    total_gmv = sum(o["total_amount"] for o in orders if o["status"] != "Cancelled")
    total_commission = sum(o["commission_amount"] for o in orders if o["status"] != "Cancelled")
    paid_sellers = sum(1 for u in users if u["role"] == "seller" and u["sub_fee_paid"] == 1 and u["is_official"] == 0)
    sub_income = paid_sellers * seller_fee
    featured_count = sum(1 for p in products if p["is_featured"] == 1)
    ad_income = featured_count * featured_fee
    owner_total_income = total_commission + sub_income + ad_income

    seller_rows = []
    for u in users:
        if u["role"] != "seller":
            continue
        status_txt = "✅ Approved" if u["seller_approved"] == 1 else "⏳ Pending"
        off_txt = "👑 Official (0%)" if u["is_official"] == 1 else f"Standard ({comm_rate}%)"
        seller_rows.append(f"""
        <tr>
          <td><strong>{u['shop_name'] or u['name']}</strong><br><span class="muted">{u['name']} · {u['phone']}</span></td>
          <td>{status_txt}<br><span class="muted">Ref: {u['sub_pay_ref'] or '-'}</span></td>
          <td>{off_txt}</td>
          <td style="display:flex;gap:6px;flex-wrap:wrap;">
            <form method="post" style="margin:0;">
              <input type="hidden" name="action" value="toggle_approve_seller">
              <input type="hidden" name="user_id" value="{u['id']}">
              <button class="btn btn-sm {'btn-warn' if u['seller_approved']==1 else 'btn-primary'}" type="submit">
                {'Suspend' if u['seller_approved']==1 else 'Approve'}
              </button>
            </form>
            <form method="post" style="margin:0;">
              <input type="hidden" name="action" value="toggle_official">
              <input type="hidden" name="user_id" value="{u['id']}">
              <button class="btn btn-sm" type="submit">Official Toggle</button>
            </form>
          </td>
        </tr>
        """)

    prod_rows = []
    for p in products:
        prod_rows.append(f"""
        <tr>
          <td>
            <strong>{p['name_mm']}</strong> <span class="muted">({p['shop_name']})</span><br>
            <span class="muted">{'⭐ Featured (Top)' if p['is_featured']==1 else 'Normal'}</span>
          </td>
          <td>{fmt_mmk(p['sale_price'] or p['price'])} · Stock: {p['stock']}</td>
          <td style="display:flex;gap:6px;flex-wrap:wrap;">
            <form method="post" style="margin:0;">
              <input type="hidden" name="action" value="toggle_featured">
              <input type="hidden" name="product_id" value="{p['id']}">
              <button class="btn btn-sm {'btn-warn' if p['is_featured']==1 else 'btn-primary'}" type="submit">
                {'Unfeature' if p['is_featured']==1 else '⭐ Feature'}
              </button>
            </form>
            <form method="post" style="margin:0;">
              <input type="hidden" name="action" value="delete_product">
              <input type="hidden" name="product_id" value="{p['id']}">
              <button class="btn btn-sm btn-danger" type="submit">Delete</button>
            </form>
          </td>
        </tr>
        """)

    order_rows = []
    for o in orders:
        order_rows.append(f"""
        <tr>
          <td><strong>#{o['id']}</strong><br><span class="muted">{o['shop_name']}</span></td>
          <td>{o['customer_name']} ({o['phone']})<br><span class="muted">{o['items_summary']}</span></td>
          <td>
            <strong>{fmt_mmk(o['total_amount'])}</strong><br>
            <span style="color:#0f766e;font-weight:700;">Owner Fee: +{fmt_mmk(o['commission_amount'])}</span><br>
            <span class="muted">Seller Net: {fmt_mmk(o['seller_payout'])}</span>
          </td>
          <td>
            <form method="post" style="display:flex;gap:6px;margin:0;">
              <input type="hidden" name="action" value="update_order">
              <input type="hidden" name="order_id" value="{o['id']}">
              <select name="status" style="margin:0;width:auto;">
                <option value="Pending" {'selected' if o['status']=='Pending' else ''}>Pending</option>
                <option value="Confirmed" {'selected' if o['status']=='Confirmed' else ''}>Confirmed</option>
                <option value="Shipping" {'selected' if o['status']=='Shipping' else ''}>Shipping</option>
                <option value="Delivered" {'selected' if o['status']=='Delivered' else ''}>Delivered</option>
                <option value="Cancelled" {'selected' if o['status']=='Cancelled' else ''}>Cancelled</option>
              </select>
              <button class="btn btn-sm btn-primary" type="submit">Save</button>
            </form>
          </td>
        </tr>
        """)

    body = f"""
    <h2>💰 Platform Owner Revenue & Admin Dashboard</h2>

    <div class="stat-grid">
      <div class="stat-card">
        <div class="muted">သင့်စုစုပေါင်းဝင်ငွေ (Total Owner Income)</div>
        <div class="stat-num">{fmt_mmk(owner_total_income)}</div>
      </div>
      <div class="stat-card">
        <div class="muted">ကော်မရှင်ဝင်ငွေ ({comm_rate}%)</div>
        <div class="stat-num">{fmt_mmk(total_commission)}</div>
      </div>
      <div class="stat-card">
        <div class="muted">ဆိုင်ဖွင့်ခ & ကြော်ငြာဝင်ငွေ</div>
        <div class="stat-num">{fmt_mmk(sub_income + ad_income)}</div>
      </div>
      <div class="stat-card">
        <div class="muted">ဈေးကွက်စုစုပေါင်းရောင်းအား (GMV)</div>
        <div class="stat-num">{fmt_mmk(total_gmv)}</div>
      </div>
    </div>

    <form method="post" class="card" style="margin-bottom:18px;">
      <h3>⚙️ ဝင်ငွေနှင့် ကော်မရှင် ဆက်တင်များ (Owner Monetization Settings)</h3>
      <input type="hidden" name="action" value="save_revenue_settings">
      <div class="field">
        <label>အရောင်းတိုင်းက ကော်မရှင် % (Commission Rate %)</label>
        <input type="number" step="0.5" name="commission_rate" value="{comm_rate}" required>
      </div>
      <div class="field">
        <label>ရောင်းသူ ဆိုင်ဖွင့်ခ / လစဉ်ကြေး (MMK)</label>
        <input type="number" name="seller_fee_mmk" value="{seller_fee}" required>
      </div>
      <div class="field">
        <label>Featured ပစ္စည်း ကြော်ငြာခ (MMK)</label>
        <input type="number" name="featured_fee_mmk" value="{featured_fee}" required>
      </div>
      <div class="field">
        <label>သင့် (Admin) ငွေလက်ခံမည့် KBZPay / WavePay အကောင့်</label>
        <input type="text" name="owner_pay_info" value="{owner_pay}" required>
      </div>
      <div class="field">
        <label>ရောင်းသူအသစ်များ Admin Approve လုပ်မှ ရောင်းခွင့်ပေးမည်လား?</label>
        <select name="require_seller_approval">
          <option value="1" {'selected' if req_app=='1' else ''}>Yes — ဆိုင်ဖွင့်ခစစ်ပြီး Approve လုပ်မှ ရောင်းခွင့်ပေးမည်</option>
          <option value="0" {'selected' if req_app=='0' else ''}>No — Register လုပ်တာနဲ့ တန်းရောင်းခွင့်ပေးမည်</option>
        </select>
      </div>
      <button class="btn btn-primary" type="submit">ဆက်တင်သိမ်းမည်</button>
    </form>

    <h3>🏪 ရောင်းသူများ စီမံခန့်ခွဲမှု (Approve Sellers)</h3>
    <div class="table-wrap" style="margin-bottom:18px;">
      <table>
        <thead><tr><th>ဆိုင် / ရောင်းသူ</th><th>အခြေအနေ / Pay Ref</th><th>Commission</th><th>Action</th></tr></thead>
        <tbody>{''.join(seller_rows) if seller_rows else '<tr><td colspan="4">Seller မရှိသေးပါ။</td></tr>'}</tbody>
      </table>
    </div>

    <h3>⭐ ပစ္စည်းများနှင့် Featured ကြော်ငြာ စီမံရန်</h3>
    <div class="table-wrap" style="margin-bottom:18px;">
      <table>
        <thead><tr><th>ပစ္စည်း / ဆိုင်</th><th>ဈေးနှုန်း / Stock</th><th>Action</th></tr></thead>
        <tbody>{''.join(prod_rows)}</tbody>
      </table>
    </div>

    <h3>🧾 Order နှင့် ကော်မရှင် ခွဲဝေမှုစာရင်း</h3>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Order / ဆိုင်</th><th>ဝယ်သူ / ပစ္စည်း</th><th>Owner Fee & Seller Net</th><th>Status</th></tr></thead>
        <tbody>{''.join(order_rows) if order_rows else '<tr><td colspan="4">Order မရှိသေးပါ။</td></tr>'}</tbody>
      </table>
    </div>
    """
    return page_shell("Admin Dashboard", body)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
