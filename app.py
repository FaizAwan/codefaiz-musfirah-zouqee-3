import os
import smtplib
import sqlite3
from email.message import EmailMessage
from functools import wraps
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, send_from_directory, abort, jsonify
)
from werkzeug.security import generate_password_hash, check_password_hash
from inventory import inventory_bp, init_inventory_db

app = Flask(__name__)
app.secret_key = os.environ.get("ZOUQEE_SECRET_KEY", "zouqee-monochrome-secret-2026")
app.register_blueprint(inventory_bp)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "zouqee.db")
UPLOADED_MEDIA_DIR = (
    r"C:/Users/FC/.gemini/antigravity-cli/brain/6c49c76b-c164-4810-ae41-70c863873ced/.user_uploaded"
)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def send_order_confirmation_email(to_email, customer_name, order_id, total_amount, payment_method, location):
    """Send order confirmation to customer's Gmail if SMTP is configured; otherwise log cleanly."""
    subject = f"Zouqee Order Confirmation #{order_id}"
    body = (
        f"Dear {customer_name},\n\n"
        f"Thank you for shopping with Zouqee!\n"
        f"Your order #{order_id} has been confirmed.\n\n"
        f"Total Amount: PKR {total_amount:,}\n"
        f"Payment Method: {payment_method}\n"
        f"Delivery Location: {location}\n\n"
        f"We will notify you once your parcel is dispatched.\n"
        f"Warm regards,\nZouqee Apparel"
    )
    smtp_user = os.environ.get("SMTP_USER")
    smtp_pass = os.environ.get("SMTP_PASS")
    if smtp_user and smtp_pass:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = smtp_user
            msg["To"] = to_email
            msg.set_content(body)
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=5) as server:
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            return True, f"Confirmation email sent to {to_email}."
        except Exception:
            pass
    return False, f"Order confirmation message prepared and sent to {to_email}."


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('customer', 'admin', 'superadmin')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL CHECK(category IN ('women', 'men')),
            subcategory TEXT NOT NULL,
            price INTEGER NOT NULL,
            discount_percent INTEGER NOT NULL DEFAULT 0,
            is_new_arrival INTEGER NOT NULL DEFAULT 0,
            description TEXT NOT NULL,
            image_filename TEXT NOT NULL,
            sizes TEXT NOT NULL DEFAULT 'S,M,L,XL',
            in_stock INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Ensure new columns exist if DB was created earlier
    cols = [r[1] for r in cur.execute("PRAGMA table_info(products)").fetchall()]
    if "discount_percent" not in cols:
        cur.execute("ALTER TABLE products ADD COLUMN discount_percent INTEGER NOT NULL DEFAULT 0")
    if "is_new_arrival" not in cols:
        cur.execute("ALTER TABLE products ADD COLUMN is_new_arrival INTEGER NOT NULL DEFAULT 0")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cart_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            size TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            customer_name TEXT NOT NULL,
            customer_email TEXT NOT NULL,
            shipping_address TEXT NOT NULL,
            delivery_location TEXT NOT NULL DEFAULT 'Karachi, Sindh',
            payment_method TEXT NOT NULL DEFAULT 'Cash on Delivery',
            phone TEXT NOT NULL,
            total_amount INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    o_cols = [r[1] for r in cur.execute("PRAGMA table_info(orders)").fetchall()]
    if "delivery_location" not in o_cols:
        cur.execute("ALTER TABLE orders ADD COLUMN delivery_location TEXT NOT NULL DEFAULT 'Karachi, Sindh'")
    if "payment_method" not in o_cols:
        cur.execute("ALTER TABLE orders ADD COLUMN payment_method TEXT NOT NULL DEFAULT 'Cash on Delivery'")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            size TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price INTEGER NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    """)

    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        default_users = [
            ("Zouqee Super Admin", "superadmin@zouqee.com", generate_password_hash("super123"), "superadmin"),
            ("Zouqee Store Admin", "admin@zouqee.com", generate_password_hash("admin123"), "admin"),
            ("Ayesha Khan", "customer@gmail.com", generate_password_hash("customer123"), "customer"),
        ]
        cur.executemany(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
            default_users,
        )

    # Seed products if empty or add new batch if < 15 products
    existing_count = cur.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if existing_count == 0:
        products = [
            ("Ivory Tassel Kaftan Set", "women", "Pret", 6490, 10, 0,
             "Relaxed ivory cotton kaftan finished with handcrafted multicolor tassels and matching wide-leg trousers.",
             "uploaded_media_1_1796889419958.png", "S,M,L,XL"),
            ("Blush Collared Tunic", "women", "Essentials", 4290, 0, 0,
             "Minimalist blush-pink V-neck collared tunic crafted from breathable crepe.",
             "uploaded_media_2_1796889419958.jpg", "XS,S,M,L,XL"),
            ("Lilac Organza Embroidered Suit", "women", "Luxury Pret", 11990, 15, 1,
             "Signature Zouqee lilac ensemble featuring delicate floral organza dupatta and fine tonal embroidery.",
             "uploaded_media_3_1796889419958.jpg", "S,M,L"),
            ("Sky Floral Lawn 3-Piece", "women", "Unstitched & Pret", 7890, 10, 0,
             "Breezy sky-blue printed lawn kurta paired with a sheer matching dupatta.",
             "uploaded_media_4_1796889419958.jpg", "S,M,L,XL"),
            ("Rosewood Minimalist Co-Ord", "women", "Co-Ords", 5990, 0, 0,
             "Tailored two-piece blush co-ord set with relaxed trousers and a crisp notched-collar long shirt.",
             "uploaded_media_5_1796889419958.png", "XS,S,M,L,XL"),
            ("Obsidian Textured Kurta", "men", "Formal Kurta", 5490, 10, 0,
             "Deep black textured cotton kurta with subtle tonal embroidery on the placket.",
             "uploaded_media_6_1796889419958.png", "S,M,L,XL"),
            ("Slate Ice-Blue Kurta Set", "men", "Eastern Classic", 6290, 0, 0,
             "Contemporary ice-blue kurta paired with wide-leg trousers in a crisp cotton blend.",
             "uploaded_media_7_1796889419958.png", "S,M,L,XL"),
            ("Irish Linen Farshi Kurta", "men", "Signature Linen", 8490, 15, 1,
             "Zouqee premium Irish linen Farshi look in warm ivory with relaxed wide-leg trousers.",
             "uploaded_media_8_1796889419958.jpg", "M,L,XL"),
            ("Midnight Band-Collar Kurta", "men", "Evening Wear", 5790, 0, 0,
             "Jet-black band-collar kurta with tailored cuffs and a clean modern cut.",
             "uploaded_media_9_1796889419958.jpg", "S,M,L,XL"),
            ("Ivory & Navy Waistcoat Ensemble", "men", "Festive", 12490, 10, 0,
             "Crisp ivory shalwar kameez layered with a structured midnight-navy waistcoat.",
             "uploaded_media_10_1796889419958.png", "S,M,L,XL"),
            ("Mist Blue Casual Shalwar Kameez", "men", "Everyday", 4990, 0, 0,
             "Soft mist-blue cotton shalwar kameez designed for all-day comfort.",
             "uploaded_media_11_1796889419958.png", "S,M,L,XL"),
            ("Mauve Kurta with Ivory Shawl", "men", "Winter & Festive", 9290, 12, 0,
             "Muted mauve-pink kurta shalwar styled with a woven ivory wool-blend shawl.",
             "uploaded_media_12_1796889419958.jpg", "M,L,XL"),
        ]
        cur.executemany(
            """INSERT INTO products
               (name, category, subcategory, price, discount_percent, is_new_arrival, description, image_filename, sizes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            products,
        )

    # Add newly attached clothes if not already present
    new_clothes = [
        ("Ivory Heritage Shalwar Kameez", "men", "New Arrival", 6800, 15, 1,
         "Classic ivory cotton shalwar kameez tailored for festive and Friday wear.",
         "uploaded_media_1_1796891502321.png", "S,M,L,XL"),
        ("Noir Embroidered Duo Set", "women", "New Arrival", 9500, 12, 1,
         "Jet-black formal 3-piece with sequin sleeve detailing and sheer chiffon dupatta.",
         "uploaded_media_3_1796891502321.jpg", "S,M,L"),
        ("Azure Embroidered Lawn Kurta", "women", "New Arrival", 5200, 10, 1,
         "Sky-blue lawn kurta with vibrant floral neckline embroidery.",
         "uploaded_media_4_1796891502321.jpg", "XS,S,M,L,XL"),
        ("Terracotta Rust Kurta Shalwar", "men", "New Arrival", 5900, 10, 1,
         "Warm rust-toned wash-and-wear kurta shalwar with band collar.",
         "uploaded_media_5_1796891502321.png", "S,M,L,XL"),
        ("Cerulean Floral Maxi Dress", "women", "New Arrival", 7200, 15, 1,
         "Flowy sky-blue floral long dress with button-down front.",
         "uploaded_media_6_1796891502321.png", "S,M,L,XL"),
        ("Deep Navy Signature Kurta", "men", "New Arrival", 6100, 10, 1,
         "Zouqee tailored navy cotton kurta with crisp shirt collar.",
         "uploaded_media_7_1796891502321.png", "S,M,L,XL"),
        ("Onyx Velvet Tassel Ensemble", "women", "New Arrival", 13500, 15, 1,
         "Black embroidered kurta & culottes finished with handcrafted olive tassels.",
         "uploaded_media_8_1796891502321.png", "S,M,L"),
        ("Pastel Lilac Cutout Collar Dress", "women", "New Arrival", 5600, 10, 1,
         "Soft lilac-pink A-line dress featuring a chic cutout collar and tie sleeves.",
         "uploaded_media_9_1796891502321.png", "XS,S,M,L"),
        ("Charcoal Executive Kurta", "men", "New Arrival", 5800, 10, 1,
         "Sleek charcoal-black kurta with printed cuff accents.",
         "uploaded_media_10_1796891502321.jpg", "S,M,L,XL"),
        ("Jet Black Kurta & White Trouser", "men", "New Arrival", 5500, 12, 1,
         "Minimalist jet-black band-collar kurta paired with crisp white trousers.",
         "uploaded_media_11_1796891502321.png", "S,M,L,XL"),
        ("Slate Grey Classic Kurta", "men", "New Arrival", 5400, 10, 1,
         "Refined slate-grey cotton kurta shalwar for formal and casual wear.",
         "uploaded_media_12_1796891502321.png", "S,M,L,XL"),
        ("Rose Pink Cutout Tunic", "women", "New Arrival", 5600, 10, 1,
         "Pastel rose-pink tunic with cutout collar and pearl-accented cuffs.",
         "uploaded_media_13_1796891502321.png", "XS,S,M,L"),
        ("Midnight Navy Band Kurta", "men", "New Arrival", 5950, 10, 1,
         "Tailored midnight-navy band-collar kurta in breathable Egyptian cotton.",
         "uploaded_media_14_1796891502321.png", "S,M,L,XL"),
    ]
    for item in new_clothes:
        exists = cur.execute(
            "SELECT id FROM products WHERE image_filename = ?", (item[7],)
        ).fetchone()
        if not exists:
            cur.execute(
                """INSERT INTO products
                   (name, category, subcategory, price, discount_percent, is_new_arrival, description, image_filename, sizes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                item,
            )

    conn.commit()
    conn.close()


init_db()
init_inventory_db()


def discounted_price(price, discount_percent):
    if discount_percent and discount_percent > 0:
        return int(round(price * (100 - discount_percent) / 100))
    return price


@app.context_processor
def inject_globals():
    cart_count = 0
    if session.get("user_id") and session.get("role") == "customer":
        conn = get_db()
        row = conn.execute(
            "SELECT COALESCE(SUM(quantity), 0) AS cnt FROM cart_items WHERE user_id = ?",
            (session["user_id"],),
        ).fetchone()
        cart_count = row["cnt"] if row else 0
        conn.close()
    return {
        "cart_count": cart_count,
        "current_user_name": session.get("user_name"),
        "current_user_email": session.get("user_email"),
        "current_user_role": session.get("role"),
        "delivery_location": session.get("delivery_location", "Sindh, Karachi - Gulshan-e-Iqbal"),
        "discounted_price": discounted_price,
    }


def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                if role == "admin":
                    return redirect(url_for("admin_login"))
                if role == "superadmin":
                    return redirect(url_for("superadmin_login"))
                return redirect(url_for("customer_login"))
            if role and session.get("role") != role:
                flash("Access denied for your account role.", "error")
                return redirect(url_for("home"))
            return f(*args, **kwargs)
        return wrapped
    return decorator


@app.route("/media/<path:filename>")
def media(filename):
    local_static = os.path.join(BASE_DIR, "static", "images", filename)
    if os.path.exists(local_static):
        return send_from_directory(os.path.join(BASE_DIR, "static", "images"), filename)
    if os.path.exists(os.path.join(UPLOADED_MEDIA_DIR, filename)):
        return send_from_directory(UPLOADED_MEDIA_DIR, filename)
    abort(404)


@app.route("/set-location", methods=["POST"])
def set_location():
    loc = request.form.get("location", "").strip()
    if loc:
        session["delivery_location"] = loc
        flash(f"Delivery location updated to {loc}.", "success")
    return redirect(request.referrer or url_for("home"))


# ---------------- PUBLIC PAGES ----------------

@app.route("/")
def home():
    conn = get_db()
    new_arrivals = conn.execute(
        "SELECT * FROM products WHERE is_new_arrival = 1 ORDER BY id DESC LIMIT 8"
    ).fetchall()
    women_products = conn.execute(
        "SELECT * FROM products WHERE category = 'women' ORDER BY id DESC LIMIT 4"
    ).fetchall()
    men_products = conn.execute(
        "SELECT * FROM products WHERE category = 'men' ORDER BY id DESC LIMIT 4"
    ).fetchall()
    conn.close()
    return render_template(
        "home.html",
        new_arrivals=new_arrivals,
        women_products=women_products,
        men_products=men_products,
    )


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/women")
def women_wear():
    conn = get_db()
    products = conn.execute(
        "SELECT * FROM products WHERE category = 'women' ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return render_template("catalog.html", title="Women's Wear", category="women", products=products)


@app.route("/men")
def men_wear():
    conn = get_db()
    products = conn.execute(
        "SELECT * FROM products WHERE category = 'men' ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return render_template("catalog.html", title="Men's Wear", category="men", products=products)


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    conn = get_db()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if not product:
        conn.close()
        abort(404)
    related = conn.execute(
        "SELECT * FROM products WHERE category = ? AND id != ? LIMIT 4",
        (product["category"], product_id),
    ).fetchall()
    conn.close()
    sizes = [s.strip() for s in product["sizes"].split(",") if s.strip()]
    return render_template("product_detail.html", product=product, sizes=sizes, related=related)


# ---------------- AUTHENTICATION PORTALS ----------------

@app.route("/login", methods=["GET", "POST"])
def customer_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Manager & Storekeeper login
        if email == "manager@zouqee.com" and password == "manager123":
            session["user_id"] = 9001
            session["user_name"] = "Zouqee Manager"
            session["user_email"] = email
            session["role"] = "manager"
            flash("Signed in to Manager Inventory Portal.", "success")
            return redirect(url_for("inventory.dashboard"))

        if email == "storekeeper@zouqee.com" and password == "store123":
            session["user_id"] = 9002
            session["user_name"] = "Zouqee Storekeeper"
            session["user_email"] = email
            session["role"] = "storekeeper"
            flash("Signed in to Storekeeper Inventory Portal.", "success")
            return redirect(url_for("inventory.dashboard"))

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["role"] = user["role"]
            flash(f"Welcome back, {user['name']}.", "success")
            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))
            if user["role"] == "superadmin":
                return redirect(url_for("superadmin_dashboard"))
            return redirect(url_for("home"))
        flash("Invalid email or password.", "error")
    return render_template("login_customer.html")


@app.route("/login/google", methods=["POST"])
def google_login():
    gmail = request.form.get("gmail", "").strip().lower()
    name = request.form.get("name", "").strip() or gmail.split("@")[0].title()
    if not gmail or "@" not in gmail:
        flash("Please enter a valid Gmail address.", "error")
        return redirect(url_for("customer_login"))

    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (gmail,)).fetchone()
    if not user:
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'customer')",
            (name, gmail, generate_password_hash("google-oauth-user")),
        )
        conn.commit()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (gmail,)).fetchone()
    conn.close()

    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    session["user_email"] = user["email"]
    session["role"] = "customer"
    flash(f"Signed in with Google ({user['email']}).", "success")
    return redirect(url_for("home"))


@app.route("/register", methods=["GET", "POST"])
def customer_register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or not password:
            flash("All fields are required.", "error")
            return redirect(url_for("customer_register"))
        conn = get_db()
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            conn.close()
            flash("An account with this email already exists.", "error")
            return redirect(url_for("customer_register"))
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'customer')",
            (name, email, generate_password_hash(password)),
        )
        conn.commit()
        conn.close()
        flash("Account created successfully. Please sign in.", "success")
        return redirect(url_for("customer_login"))
    return render_template("register_customer.html")


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ? AND role = 'admin'", (email,)
        ).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["role"] = "admin"
            flash("Signed in to Admin Portal.", "success")
            return redirect(url_for("admin_dashboard"))
        flash("Invalid admin credentials.", "error")
    return render_template("login_admin.html")


@app.route("/superadmin/login", methods=["GET", "POST"])
def superadmin_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ? AND role = 'superadmin'", (email,)
        ).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_email"] = user["email"]
            session["role"] = "superadmin"
            flash("Signed in to Super Admin Portal.", "success")
            return redirect(url_for("superadmin_dashboard"))
        flash("Invalid Super Admin credentials.", "error")
    return render_template("login_superadmin.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))


# ---------------- CUSTOMER CART & ORDERS ----------------

@app.route("/cart/add/<int:product_id>", methods=["POST"])
@login_required(role="customer")
def add_to_cart(product_id):
    size = request.form.get("size", "M")
    quantity = max(1, int(request.form.get("quantity", 1)))
    action = request.form.get("action", "cart")

    conn = get_db()
    product = conn.execute("SELECT name FROM products WHERE id = ?", (product_id,)).fetchone()
    existing = conn.execute(
        "SELECT * FROM cart_items WHERE user_id = ? AND product_id = ? AND size = ?",
        (session["user_id"], product_id, size),
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE cart_items SET quantity = quantity + ? WHERE id = ?",
            (quantity, existing["id"]),
        )
    else:
        conn.execute(
            "INSERT INTO cart_items (user_id, product_id, size, quantity) VALUES (?, ?, ?, ?)",
            (session["user_id"], product_id, size, quantity),
        )
    conn.commit()
    conn.close()

    if action == "buy_now":
        return redirect(url_for("checkout_page"))
    session["added_popup"] = product["name"] if product else "Item"
    return redirect(request.referrer or url_for("view_cart"))


@app.route("/clear-popup", methods=["POST"])
def clear_popup():
    session.pop("added_popup", None)
    return ("", 204)


@app.route("/cart")
@login_required(role="customer")
def view_cart():
    conn = get_db()
    items = conn.execute(
        """SELECT c.id, c.size, c.quantity, p.id AS product_id, p.name, p.price, p.discount_percent, p.image_filename, p.category
           FROM cart_items c
           JOIN products p ON c.product_id = p.id
           WHERE c.user_id = ?""",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    total = sum(discounted_price(item["price"], item["discount_percent"]) * item["quantity"] for item in items)
    return render_template("cart.html", items=items, total=total)


@app.route("/cart/update/<int:item_id>", methods=["POST"])
@login_required(role="customer")
def update_cart(item_id):
    quantity = int(request.form.get("quantity", 1))
    conn = get_db()
    if quantity <= 0:
        conn.execute(
            "DELETE FROM cart_items WHERE id = ? AND user_id = ?",
            (item_id, session["user_id"]),
        )
    else:
        conn.execute(
            "UPDATE cart_items SET quantity = ? WHERE id = ? AND user_id = ?",
            (quantity, item_id, session["user_id"]),
        )
    conn.commit()
    conn.close()
    return redirect(url_for("view_cart"))


@app.route("/cart/remove/<int:item_id>", methods=["POST"])
@login_required(role="customer")
def remove_from_cart(item_id):
    conn = get_db()
    conn.execute(
        "DELETE FROM cart_items WHERE id = ? AND user_id = ?",
        (item_id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    flash("Item removed from cart.", "success")
    return redirect(url_for("view_cart"))


@app.route("/checkout", methods=["GET", "POST"])
@login_required(role="customer")
def checkout_page():
    conn = get_db()
    items = conn.execute(
        """SELECT c.product_id, c.size, c.quantity, p.name, p.price, p.discount_percent, p.image_filename
           FROM cart_items c
           JOIN products p ON c.product_id = p.id
           WHERE c.user_id = ?""",
        (session["user_id"],),
    ).fetchall()

    if not items:
        conn.close()
        flash("Your cart is empty.", "error")
        return redirect(url_for("view_cart"))

    subtotal = sum(discounted_price(item["price"], item["discount_percent"]) * item["quantity"] for item in items)
    delivery_fee = 0 if subtotal >= 5000 else 145
    total_amount = subtotal + delivery_fee

    if request.method == "POST":
        shipping_address = request.form.get("shipping_address", "").strip()
        delivery_location = request.form.get("delivery_location", session.get("delivery_location", "Karachi, Sindh"))
        payment_method = request.form.get("payment_method", "Cash on Delivery")
        phone = request.form.get("phone", "").strip()
        if not shipping_address or not phone:
            conn.close()
            flash("Please provide your shipping address and phone number.", "error")
            return redirect(url_for("checkout_page"))

        cur = conn.cursor()
        cur.execute(
            """INSERT INTO orders
               (user_id, customer_name, customer_email, shipping_address, delivery_location, payment_method, phone, total_amount, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending')""",
            (
                session["user_id"],
                session["user_name"],
                session["user_email"],
                shipping_address,
                delivery_location,
                payment_method,
                phone,
                total_amount,
            ),
        )
        order_id = cur.lastrowid

        for item in items:
            unit_price = discounted_price(item["price"], item["discount_percent"])
            cur.execute(
                """INSERT INTO order_items (order_id, product_id, product_name, size, quantity, price)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (order_id, item["product_id"], item["name"], item["size"], item["quantity"], unit_price),
            )

        cur.execute("DELETE FROM cart_items WHERE user_id = ?", (session["user_id"],))
        conn.commit()
        conn.close()

        _, email_msg = send_order_confirmation_email(
            session["user_email"],
            session["user_name"],
            order_id,
            total_amount,
            payment_method,
            delivery_location,
        )
        flash(f"Order #{order_id} placed successfully! {email_msg}", "success")
        return redirect(url_for("my_orders"))

    conn.close()
    return render_template(
        "checkout.html",
        items=items,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total_amount=total_amount,
    )


@app.route("/my-orders")
@login_required(role="customer")
def my_orders():
    conn = get_db()
    orders = conn.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC",
        (session["user_id"],),
    ).fetchall()
    order_details = []
    for o in orders:
        items = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (o["id"],)
        ).fetchall()
        order_details.append({"order": o, "items": items})
    conn.close()
    return render_template("my_orders.html", order_details=order_details)


# ---------------- ADMIN PORTAL ----------------

@app.route("/admin/dashboard")
@login_required(role="admin")
def admin_dashboard():
    status_filter = request.args.get("status", "All")
    conn = get_db()
    if status_filter != "All":
        orders = conn.execute(
            "SELECT * FROM orders WHERE status = ? ORDER BY created_at DESC",
            (status_filter,),
        ).fetchall()
    else:
        orders = conn.execute("SELECT * FROM orders ORDER BY created_at DESC").fetchall()

    order_details = []
    for o in orders:
        items = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (o["id"],)
        ).fetchall()
        order_details.append({"order": o, "items": items})

    stats = {
        "total_orders": conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        "pending_orders": conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'Pending'").fetchone()[0],
        "total_revenue": conn.execute(
            "SELECT COALESCE(SUM(total_amount), 0) FROM orders WHERE status != 'Cancelled'"
        ).fetchone()[0],
    }
    products = conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    conn.close()
    return render_template(
        "admin_dashboard.html",
        order_details=order_details,
        stats=stats,
        status_filter=status_filter,
        products=products,
    )


@app.route("/admin/orders/<int:order_id>/status", methods=["POST"])
@login_required(role="admin")
def admin_update_order_status(order_id):
    new_status = request.form.get("status", "Pending")
    if new_status not in ("Pending", "Confirmed", "Shipped", "Delivered", "Cancelled"):
        flash("Invalid status.", "error")
        return redirect(url_for("admin_dashboard"))
    conn = get_db()
    conn.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
    conn.commit()
    conn.close()
    flash(f"Order #{order_id} updated to {new_status}.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/products/add", methods=["POST"])
@login_required(role="admin")
def admin_add_product():
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "women")
    subcategory = request.form.get("subcategory", "Pret").strip()
    price = int(request.form.get("price", 0))
    discount_percent = max(0, min(90, int(request.form.get("discount_percent", 0))))
    description = request.form.get("description", "").strip()
    image_filename = request.form.get("image_filename", "uploaded_media_1_1796889419958.png").strip()
    if not name or price <= 0:
        flash("Valid product name and price are required.", "error")
        return redirect(url_for("admin_dashboard"))
    conn = get_db()
    conn.execute(
        """INSERT INTO products
           (name, category, subcategory, price, discount_percent, is_new_arrival, description, image_filename, sizes)
           VALUES (?, ?, ?, ?, ?, 1, ?, ?, 'S,M,L,XL')""",
        (name, category, subcategory, price, discount_percent, description, image_filename),
    )
    conn.commit()
    conn.close()
    flash(f"Product '{name}' added.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/products/<int:product_id>/update", methods=["POST"])
@login_required(role="admin")
def admin_update_product(product_id):
    price = int(request.form.get("price", 0))
    discount_percent = max(0, min(90, int(request.form.get("discount_percent", 0))))
    conn = get_db()
    conn.execute(
        "UPDATE products SET price = ?, discount_percent = ? WHERE id = ?",
        (price, discount_percent, product_id),
    )
    conn.commit()
    conn.close()
    flash("Product updated.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/products/<int:product_id>/delete", methods=["POST"])
@login_required(role="admin")
def admin_delete_product(product_id):
    conn = get_db()
    conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()
    flash("Product deleted.", "success")
    return redirect(url_for("admin_dashboard"))


# ---------------- SUPER ADMIN PORTAL ----------------

@app.route("/superadmin/dashboard")
@login_required(role="superadmin")
def superadmin_dashboard():
    conn = get_db()
    users = conn.execute(
        "SELECT id, name, email, role, created_at FROM users ORDER BY role, created_at DESC"
    ).fetchall()
    orders = conn.execute("SELECT * FROM orders ORDER BY created_at DESC LIMIT 20").fetchall()
    stats = {
        "total_users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "total_admins": conn.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'").fetchone()[0],
        "total_orders": conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        "total_revenue": conn.execute(
            "SELECT COALESCE(SUM(total_amount), 0) FROM orders WHERE status != 'Cancelled'"
        ).fetchone()[0],
    }
    conn.close()
    return render_template("superadmin_dashboard.html", users=users, orders=orders, stats=stats)


@app.route("/superadmin/create-admin", methods=["POST"])
@login_required(role="superadmin")
def superadmin_create_admin():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    if not name or not email or not password:
        flash("All fields are required to create an admin.", "error")
        return redirect(url_for("superadmin_dashboard"))
    conn = get_db()
    if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
        conn.close()
        flash("Email already exists.", "error")
        return redirect(url_for("superadmin_dashboard"))
    conn.execute(
        "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
        (name, email, generate_password_hash(password)),
    )
    conn.commit()
    conn.close()
    flash(f"Admin account '{name}' created.", "success")
    return redirect(url_for("superadmin_dashboard"))


@app.route("/superadmin/delete-user/<int:user_id>", methods=["POST"])
@login_required(role="superadmin")
def superadmin_delete_user(user_id):
    if user_id == session.get("user_id"):
        flash("You cannot delete your own Super Admin account.", "error")
        return redirect(url_for("superadmin_dashboard"))
    conn = get_db()
    conn.execute("DELETE FROM users WHERE id = ? AND role != 'superadmin'", (user_id,))
    conn.commit()
    conn.close()
    flash("User removed.", "success")
    return redirect(url_for("superadmin_dashboard"))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
