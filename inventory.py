import os
import sqlite3
from functools import wraps
from flask import (
    Blueprint, render_template, request, redirect, url_for,
    session, flash
)
from werkzeug.security import generate_password_hash, check_password_hash

try:
    import psycopg2
    import psycopg2.extras
except ImportError:
    psycopg2 = None

inventory_bp = Blueprint("inventory", __name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
SQLITE_PATH = os.path.join(BASE_DIR, "zouqee.db")
DATABASE_URL = os.environ.get("DATABASE_URL", "")


def is_postgres():
    return bool(DATABASE_URL and psycopg2 is not None)


def get_inv_db():
    if is_postgres():
        conn = psycopg2.connect(DATABASE_URL)
        return conn
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def q_param():
    return "%s" if is_postgres() else "?"


def fetch_all(conn, sql, params=()):
    if is_postgres():
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        rows = cur.fetchall()
        cur.close()
        return rows
    return conn.execute(sql, params).fetchall()


def fetch_one(conn, sql, params=()):
    if is_postgres():
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql, params)
        row = cur.fetchone()
        cur.close()
        return row
    return conn.execute(sql, params).fetchone()


def execute_db(conn, sql, params=()):
    if is_postgres():
        cur = conn.cursor()
        cur.execute(sql, params)
        cur.close()
    else:
        conn.execute(sql, params)


def init_inventory_db():
    conn = get_inv_db()
    pk = "SERIAL PRIMARY KEY" if is_postgres() else "INTEGER PRIMARY KEY AUTOINCREMENT"

    execute_db(conn, f"""
        CREATE TABLE IF NOT EXISTS warehouses (
            id {pk},
            name TEXT NOT NULL,
            location TEXT NOT NULL,
            capacity INTEGER NOT NULL DEFAULT 1000,
            manager_name TEXT NOT NULL DEFAULT ''
        )
    """)

    execute_db(conn, f"""
        CREATE TABLE IF NOT EXISTS suppliers (
            id {pk},
            name TEXT NOT NULL,
            contact_person TEXT NOT NULL DEFAULT '',
            phone TEXT NOT NULL DEFAULT '',
            email TEXT NOT NULL DEFAULT '',
            address TEXT NOT NULL DEFAULT ''
        )
    """)

    execute_db(conn, f"""
        CREATE TABLE IF NOT EXISTS items (
            id {pk},
            sku TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Apparel',
            unit_price INTEGER NOT NULL DEFAULT 0,
            quantity INTEGER NOT NULL DEFAULT 0,
            physical_count INTEGER NOT NULL DEFAULT 0,
            reorder_level INTEGER NOT NULL DEFAULT 10,
            warehouse_id INTEGER REFERENCES warehouses(id),
            supplier_id INTEGER REFERENCES suppliers(id)
        )
    """)

    execute_db(conn, f"""
        CREATE TABLE IF NOT EXISTS stock_movements (
            id {pk},
            item_id INTEGER NOT NULL REFERENCES items(id),
            warehouse_id INTEGER REFERENCES warehouses(id),
            movement_type TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            reference_note TEXT NOT NULL DEFAULT '',
            performed_by TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Seed warehouses
    cnt_w = fetch_one(conn, "SELECT COUNT(*) AS cnt FROM warehouses")["cnt"]
    if cnt_w == 0:
        p = q_param()
        execute_db(conn, f"INSERT INTO warehouses (name, location, capacity, manager_name) VALUES ({p},{p},{p},{p})",
                   ("Bahadurabad Central Store", "Bahadurabad, Karachi", 2500, "Zouqee Manager"))
        execute_db(conn, f"INSERT INTO warehouses (name, location, capacity, manager_name) VALUES ({p},{p},{p},{p})",
                   ("Malir Cantt Warehouse", "Safa Mall, Malir Cantt", 1800, "Zouqee Storekeeper"))

    # Seed suppliers
    cnt_s = fetch_one(conn, "SELECT COUNT(*) AS cnt FROM suppliers")["cnt"]
    if cnt_s == 0:
        p = q_param()
        execute_db(conn, f"INSERT INTO suppliers (name, contact_person, phone, email, address) VALUES ({p},{p},{p},{p},{p})",
                   ("Karachi Textile Mills", "Tariq Mehmood", "+92 300 1112233", "supply@ktm.pk", "SITE Area, Karachi"))
        execute_db(conn, f"INSERT INTO suppliers (name, contact_person, phone, email, address) VALUES ({p},{p},{p},{p},{p})",
                   ("Zouqee Apparel Manufacturing", "Production Lead", "+92 321 2985825", "mfg@zouqee.com", "4H6H+3CC, Karachi"))

    # Seed items
    cnt_i = fetch_one(conn, "SELECT COUNT(*) AS cnt FROM items")["cnt"]
    if cnt_i == 0:
        p = q_param()
        execute_db(conn, f"""INSERT INTO items
            (sku, name, category, unit_price, quantity, physical_count, reorder_level, warehouse_id, supplier_id)
            VALUES ({p},{p},{p},{p},{p},{p},{p},{p},{p})""",
            ("ZQ-W-001", "Ivory Tassel Kaftan Set", "Women's Wear", 6490, 25, 25, 10, 1, 2))
        execute_db(conn, f"""INSERT INTO items
            (sku, name, category, unit_price, quantity, physical_count, reorder_level, warehouse_id, supplier_id)
            VALUES ({p},{p},{p},{p},{p},{p},{p},{p},{p})""",
            ("ZQ-M-001", "Irish Linen Farshi Kurta", "Men's Wear", 8490, 6, 6, 10, 1, 1))
        execute_db(conn, f"""INSERT INTO items
            (sku, name, category, unit_price, quantity, physical_count, reorder_level, warehouse_id, supplier_id)
            VALUES ({p},{p},{p},{p},{p},{p},{p},{p},{p})""",
            ("ZQ-W-002", "Lilac Organza Embroidered Suit", "Women's Wear", 11990, 14, 14, 8, 2, 2))

    # Seed Manager & Storekeeper in SQLite users table
    if not is_postgres():
        for name, email, pw, role in [
            ("Zouqee Manager", "manager@zouqee.com", "manager123", "manager"),
            ("Zouqee Storekeeper", "storekeeper@zouqee.com", "store123", "storekeeper"),
        ]:
            # Ensure users table allows manager & storekeeper (if created with old CHECK, we still insert or handle gracefully)
            try:
                existing = fetch_one(conn, "SELECT id FROM users WHERE email = ?", (email,))
                if not existing:
                    execute_db(conn, "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                               (name, email, generate_password_hash(pw), role))
            except Exception:
                pass

    conn.commit()
    conn.close()


def inventory_role_required(f):
    @wraps(f)
    def wrapped(*args, **kwargs):
        if session.get("role") not in ("manager", "storekeeper", "admin", "superadmin"):
            flash("Please sign in as Manager, Storekeeper, Admin, or Super Admin.", "error")
            return redirect(url_for("inventory.manager_login"))
        return f(*args, **kwargs)
    return wrapped


# ---------------- ROLE LOGIN SCREENS ----------------

@inventory_bp.route("/manager/login", methods=["GET", "POST"])
def manager_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if email == "manager@zouqee.com" and password == "manager123":
            session["user_id"] = 9001
            session["user_name"] = "Zouqee Manager"
            session["user_email"] = email
            session["role"] = "manager"
            flash("Signed in as Inventory Manager.", "success")
            return redirect(url_for("inventory.dashboard"))
        flash("Invalid Manager credentials.", "error")
    return render_template("login_role.html", role_title="Manager Portal", role_sub="Sign in to manage inventory, warehouses, and stock reports.", placeholder_email="manager@zouqee.com")


@inventory_bp.route("/storekeeper/login", methods=["GET", "POST"])
def storekeeper_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if email == "storekeeper@zouqee.com" and password == "store123":
            session["user_id"] = 9002
            session["user_name"] = "Zouqee Storekeeper"
            session["user_email"] = email
            session["role"] = "storekeeper"
            flash("Signed in as Storekeeper.", "success")
            return redirect(url_for("inventory.dashboard"))
        flash("Invalid Storekeeper credentials.", "error")
    return render_template("login_role.html", role_title="Storekeeper Portal", role_sub="Sign in to record stock in/out, transfers, and physical counts.", placeholder_email="storekeeper@zouqee.com")


# ---------------- INVENTORY DASHBOARD ----------------

@inventory_bp.route("/inventory")
@inventory_role_required
def dashboard():
    q = request.args.get("q", "").strip()
    conn = get_inv_db()
    p = q_param()

    if q:
        like = f"%{q}%"
        items = fetch_all(conn, f"""
            SELECT i.*, w.name AS warehouse_name, s.name AS supplier_name
            FROM items i
            LEFT JOIN warehouses w ON i.warehouse_id = w.id
            LEFT JOIN suppliers s ON i.supplier_id = s.id
            WHERE i.name LIKE {p} OR i.sku LIKE {p} OR i.category LIKE {p}
            ORDER BY i.id DESC
        """, (like, like, like))
    else:
        items = fetch_all(conn, """
            SELECT i.*, w.name AS warehouse_name, s.name AS supplier_name
            FROM items i
            LEFT JOIN warehouses w ON i.warehouse_id = w.id
            LEFT JOIN suppliers s ON i.supplier_id = s.id
            ORDER BY i.id DESC
        """)

    low_stock = fetch_all(conn, "SELECT * FROM items WHERE quantity <= reorder_level ORDER BY quantity ASC")
    mismatches = fetch_all(conn, "SELECT * FROM items WHERE quantity != physical_count")
    total_items = fetch_one(conn, "SELECT COUNT(*) AS cnt FROM items")["cnt"]
    total_qty = fetch_one(conn, "SELECT COALESCE(SUM(quantity), 0) AS qty FROM items")["qty"]
    total_warehouses = fetch_one(conn, "SELECT COUNT(*) AS cnt FROM warehouses")["cnt"]
    total_suppliers = fetch_one(conn, "SELECT COUNT(*) AS cnt FROM suppliers")["cnt"]
    warehouses = fetch_all(conn, "SELECT * FROM warehouses ORDER BY id")
    suppliers = fetch_all(conn, "SELECT * FROM suppliers ORDER BY id")
    movements = fetch_all(conn, """
        SELECT m.*, i.name AS item_name, w.name AS warehouse_name
        FROM stock_movements m
        JOIN items i ON m.item_id = i.id
        LEFT JOIN warehouses w ON m.warehouse_id = w.id
        ORDER BY m.id DESC LIMIT 20
    """)
    conn.close()

    return render_template(
        "inventory_dashboard.html",
        items=items,
        low_stock=low_stock,
        mismatches=mismatches,
        warehouses=warehouses,
        suppliers=suppliers,
        movements=movements,
        stats={
            "total_items": total_items,
            "total_qty": total_qty,
            "total_warehouses": total_warehouses,
            "total_suppliers": total_suppliers,
            "low_stock_count": len(low_stock),
        },
        q=q,
        db_engine="PostgreSQL" if is_postgres() else "SQLite",
    )


# ---------------- ITEMS CRUD & PHYSICAL COUNT ----------------

@inventory_bp.route("/inventory/items/add", methods=["POST"])
@inventory_role_required
def add_item():
    sku = request.form.get("sku", "").strip()
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "Apparel").strip()
    unit_price = int(request.form.get("unit_price", 0))
    quantity = int(request.form.get("quantity", 0))
    reorder_level = int(request.form.get("reorder_level", 10))
    warehouse_id = int(request.form.get("warehouse_id", 1))
    supplier_id = int(request.form.get("supplier_id", 1))

    conn = get_inv_db()
    p = q_param()
    execute_db(conn, f"""
        INSERT INTO items (sku, name, category, unit_price, quantity, physical_count, reorder_level, warehouse_id, supplier_id)
        VALUES ({p},{p},{p},{p},{p},{p},{p},{p},{p})
    """, (sku, name, category, unit_price, quantity, quantity, reorder_level, warehouse_id, supplier_id))
    conn.commit()
    conn.close()
    flash(f"Item '{name}' added.", "success")
    return redirect(url_for("inventory.dashboard"))


@inventory_bp.route("/inventory/items/<int:item_id>/edit", methods=["POST"])
@inventory_role_required
def edit_item(item_id):
    name = request.form.get("name", "").strip()
    unit_price = int(request.form.get("unit_price", 0))
    reorder_level = int(request.form.get("reorder_level", 10))
    physical_count = int(request.form.get("physical_count", 0))
    conn = get_inv_db()
    p = q_param()
    execute_db(conn, f"""
        UPDATE items SET name = {p}, unit_price = {p}, reorder_level = {p}, physical_count = {p}
        WHERE id = {p}
    """, (name, unit_price, reorder_level, physical_count, item_id))
    conn.commit()
    conn.close()
    flash("Item updated.", "success")
    return redirect(url_for("inventory.dashboard"))


@inventory_bp.route("/inventory/items/<int:item_id>/reconcile", methods=["POST"])
@inventory_role_required
def reconcile_item(item_id):
    """Make system stock match physical count."""
    conn = get_inv_db()
    p = q_param()
    item = fetch_one(conn, f"SELECT * FROM items WHERE id = {p}", (item_id,))
    if item:
        diff = item["physical_count"] - item["quantity"]
        execute_db(conn, f"UPDATE items SET quantity = {p} WHERE id = {p}", (item["physical_count"], item_id))
        execute_db(conn, f"""
            INSERT INTO stock_movements (item_id, warehouse_id, movement_type, quantity, reference_note, performed_by)
            VALUES ({p},{p},{p},{p},{p},{p})
        """, (item_id, item["warehouse_id"], "ADJUSTMENT", diff, "Physical count reconciliation", session.get("user_name", "Staff")))
        conn.commit()
    conn.close()
    flash("System stock reconciled to match physical count.", "success")
    return redirect(url_for("inventory.dashboard"))


@inventory_bp.route("/inventory/items/<int:item_id>/delete", methods=["POST"])
@inventory_role_required
def delete_item(item_id):
    conn = get_inv_db()
    p = q_param()
    execute_db(conn, f"DELETE FROM stock_movements WHERE item_id = {p}", (item_id,))
    execute_db(conn, f"DELETE FROM items WHERE id = {p}", (item_id,))
    conn.commit()
    conn.close()
    flash("Item deleted.", "success")
    return redirect(url_for("inventory.dashboard"))


# ---------------- STOCK IN / OUT / TRANSFER ----------------

@inventory_bp.route("/inventory/movements/add", methods=["POST"])
@inventory_role_required
def add_movement():
    item_id = int(request.form.get("item_id"))
    movement_type = request.form.get("movement_type", "IN")
    qty = max(1, int(request.form.get("quantity", 1)))
    warehouse_id = int(request.form.get("warehouse_id", 1))
    note = request.form.get("reference_note", "").strip()

    conn = get_inv_db()
    p = q_param()
    item = fetch_one(conn, f"SELECT * FROM items WHERE id = {p}", (item_id,))
    if item:
        if movement_type == "IN":
            new_qty = item["quantity"] + qty
            execute_db(conn, f"UPDATE items SET quantity = {p}, physical_count = {p} WHERE id = {p}", (new_qty, new_qty, item_id))
        elif movement_type == "OUT":
            new_qty = max(0, item["quantity"] - qty)
            execute_db(conn, f"UPDATE items SET quantity = {p}, physical_count = {p} WHERE id = {p}", (new_qty, new_qty, item_id))
        elif movement_type == "TRANSFER":
            execute_db(conn, f"UPDATE items SET warehouse_id = {p} WHERE id = {p}", (warehouse_id, item_id))

        execute_db(conn, f"""
            INSERT INTO stock_movements (item_id, warehouse_id, movement_type, quantity, reference_note, performed_by)
            VALUES ({p},{p},{p},{p},{p},{p})
        """, (item_id, warehouse_id, movement_type, qty, note, session.get("user_name", "Staff")))
        conn.commit()
    conn.close()
    flash(f"Stock {movement_type} recorded.", "success")
    return redirect(url_for("inventory.dashboard"))


# ---------------- WAREHOUSES & SUPPLIERS CRUD ----------------

@inventory_bp.route("/inventory/warehouses/add", methods=["POST"])
@inventory_role_required
def add_warehouse():
    name = request.form.get("name", "").strip()
    location = request.form.get("location", "").strip()
    capacity = int(request.form.get("capacity", 1000))
    manager_name = request.form.get("manager_name", "").strip()
    conn = get_inv_db()
    p = q_param()
    execute_db(conn, f"INSERT INTO warehouses (name, location, capacity, manager_name) VALUES ({p},{p},{p},{p})",
               (name, location, capacity, manager_name))
    conn.commit()
    conn.close()
    flash("Warehouse added.", "success")
    return redirect(url_for("inventory.dashboard"))


@inventory_bp.route("/inventory/warehouses/<int:w_id>/delete", methods=["POST"])
@inventory_role_required
def delete_warehouse(w_id):
    conn = get_inv_db()
    p = q_param()
    execute_db(conn, f"DELETE FROM warehouses WHERE id = {p}", (w_id,))
    conn.commit()
    conn.close()
    flash("Warehouse deleted.", "success")
    return redirect(url_for("inventory.dashboard"))


@inventory_bp.route("/inventory/suppliers/add", methods=["POST"])
@inventory_role_required
def add_supplier():
    name = request.form.get("name", "").strip()
    contact = request.form.get("contact_person", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()
    conn = get_inv_db()
    p = q_param()
    execute_db(conn, f"INSERT INTO suppliers (name, contact_person, phone, email) VALUES ({p},{p},{p},{p})",
               (name, contact, phone, email))
    conn.commit()
    conn.close()
    flash("Supplier added.", "success")
    return redirect(url_for("inventory.dashboard"))


@inventory_bp.route("/inventory/suppliers/<int:s_id>/delete", methods=["POST"])
@inventory_role_required
def delete_supplier(s_id):
    conn = get_inv_db()
    p = q_param()
    execute_db(conn, f"DELETE FROM suppliers WHERE id = {p}", (s_id,))
    conn.commit()
    conn.close()
    flash("Supplier deleted.", "success")
    return redirect(url_for("inventory.dashboard"))


# ---------------- PRINTABLE STOCK REPORT ----------------

@inventory_bp.route("/inventory/report")
@inventory_role_required
def printable_report():
    conn = get_inv_db()
    items = fetch_all(conn, """
        SELECT i.*, w.name AS warehouse_name, s.name AS supplier_name
        FROM items i
        LEFT JOIN warehouses w ON i.warehouse_id = w.id
        LEFT JOIN suppliers s ON i.supplier_id = s.id
        ORDER BY i.id
    """)
    conn.close()
    total_value = sum(i["unit_price"] * i["quantity"] for i in items)
    return render_template("inventory_report.html", items=items, total_value=total_value)
