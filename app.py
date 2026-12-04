"""Gen-C: a small churro ordering web app (CS50 final project style).

CRUD in action:
    Create  - register an account, add items to cart, place an order
    Read    - browse the menu, view the cart, view placed orders
    Update  - change an item's quantity in the cart
    Delete  - remove an item from the cart (and clear it after checkout)
"""

import os
from functools import wraps

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash

# ---------------------------------------------------------------------------
# App configuration
# ---------------------------------------------------------------------------

app = Flask(__name__)

# Store sessions on the filesystem (instead of signed cookies), like CS50 Finance
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "genc.db")
MAX_QTY = 20  # max quantity of a single item per order

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------

# CS50's SQL() needs the file to exist first
if not os.path.exists(DB_FILE):
    open(DB_FILE, "w").close()

db = SQL(f"sqlite:///{DB_FILE}")

db.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        email TEXT,
        hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime'))
    )
""")
# Older databases were made before the email column existed: add it if missing
if not db.execute("SELECT name FROM pragma_table_info('users') WHERE name = 'email'"):
    db.execute("ALTER TABLE users ADD COLUMN email TEXT")
db.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_email ON users (email)")
db.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        description TEXT NOT NULL,
        price NUMERIC NOT NULL,
        image TEXT NOT NULL
    )
""")
db.execute("""
    CREATE TABLE IF NOT EXISTS cart (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        UNIQUE (user_id, product_id),
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
""")
db.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        total NUMERIC NOT NULL,
        status TEXT NOT NULL DEFAULT 'Preparing',
        created_at TIMESTAMP DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
""")
db.execute("""
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        price NUMERIC NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
""")

# Seed the menu once (prices are in Philippine pesos)
CATEGORIES = ["Regular", "ChuBalls", "Special"]
MENU = [
    ("Original", "Regular", "The classic: golden, crispy churros rolled in cinnamon sugar.", 89, "menu/Regular/churro_Reg.jpg"),
    ("Chocolate", "Regular", "Our classic churros with a rich chocolate coating.", 99, "menu/Regular/churro_Choco.jpg"),
    ("Red Velvet", "Regular", "Crispy churros with a sweet red velvet twist and cream cheese drizzle.", 99, "menu/Regular/churro_RV.jpg"),
    ("Original ChuBalls", "ChuBalls", "Bite-sized churro balls tossed in cinnamon sugar. Perfect for sharing.", 79, "menu/Balls/chuball_orig.jpg"),
    ("Chocolate ChuBalls", "ChuBalls", "Bite-sized churro balls coated in chocolate.", 89, "menu/Balls/chuball_choco.jpg"),
    ("Red Velvet ChuBalls", "ChuBalls", "Bite-sized red velvet churro balls, soft inside and crisp outside.", 89, "menu/Balls/chuball_RV.jpg"),
    ("Chuco Butternut", "Special", "Churros dusted with choco butternut crumbs, inspired by everyone's favorite donut.", 129, "menu/Special/ChucoButternut.png"),
    ("ChuPremacy", "Special", "Warm churros served on top of a scoop of creamy vanilla ice cream.", 149, "menu/Special/chupremacy.png"),
    ("ChuMores", "Special", "Churros filled with gooey marshmallow and finished with chocolate fudge.", 139, "menu/Special/chumores.jpg"),
]
if db.execute("SELECT COUNT(*) AS n FROM products")[0]["n"] == 0:
    for name, category, description, price, image in MENU:
        db.execute(
            "INSERT INTO products (name, category, description, price, image) VALUES (?, ?, ?, ?, ?)",
            name, category, description, price, image,
        )

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def login_required(f):
    """Redirect to the login page if no one is logged in."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("user_id") is None:
            flash("Please log in first.", "info")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def peso(value):
    """Format a number as Philippine pesos."""
    return f"₱{value:,.2f}"


def parse_quantity(raw):
    """Return the quantity as an int between 1 and MAX_QTY, or None if invalid."""
    try:
        qty = int(raw)
    except (TypeError, ValueError):
        return None
    return qty if 1 <= qty <= MAX_QTY else None


def get_product(product_id):
    rows = db.execute("SELECT * FROM products WHERE id = ?", product_id)
    return rows[0] if rows else None


def create_order(user_id, items):
    """Insert an order and its items. items = [{product_id, quantity, price}, ...]"""
    total = sum(item["price"] * item["quantity"] for item in items)
    order_id = db.execute("INSERT INTO orders (user_id, total) VALUES (?, ?)", user_id, total)
    for item in items:
        db.execute(
            "INSERT INTO order_items (order_id, product_id, quantity, price) VALUES (?, ?, ?, ?)",
            order_id, item["product_id"], item["quantity"], item["price"],
        )
    return order_id


app.jinja_env.filters["peso"] = peso


@app.context_processor
def inject_cart_count():
    """Make the cart badge count available on every page."""
    count = 0
    if session.get("user_id"):
        count = db.execute(
            "SELECT COALESCE(SUM(quantity), 0) AS n FROM cart WHERE user_id = ?", session["user_id"]
        )[0]["n"]
    return {"cart_count": count, "username": session.get("username")}


@app.after_request
def after_request(response):
    """Make sure responses aren't cached (so the cart is always fresh)."""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response

# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    specials = db.execute("SELECT * FROM products WHERE category = 'Special'")
    return render_template("index.html", specials=specials)


@app.route("/register", methods=["GET", "POST"])
def register():
    # Already logged in: no need to see the sign up page
    if session.get("user_id"):
        return redirect(url_for("menu"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirmation = request.form.get("confirmation", "")

        if not email or not username or not password:
            flash("Email, username and password are required.", "error")
        elif "@" not in email or "." not in email.split("@")[-1]:
            flash("Please enter a valid email address.", "error")
        elif "@" in username:
            flash("Username can't contain '@'.", "error")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
        elif password != confirmation:
            flash("Passwords do not match.", "error")
        elif db.execute("SELECT id FROM users WHERE email = ?", email):
            flash("An account with that email already exists.", "error")
        elif db.execute("SELECT id FROM users WHERE username = ?", username):
            flash("That username is already taken.", "error")
        else:
            user_id = db.execute(
                "INSERT INTO users (username, email, hash) VALUES (?, ?, ?)",
                username, email, generate_password_hash(password),
            )
            session.clear()
            session["user_id"] = user_id
            session["username"] = username
            flash(f"Welcome to Gen-C, {username}!", "success")
            return redirect(url_for("menu"))
        return render_template("register.html", username=username, email=email), 400

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    # Already logged in: no need to see the log in page
    if session.get("user_id"):
        return redirect(url_for("menu"))

    if request.method == "POST":
        # Users can log in with either their username or their email
        login_id = request.form.get("login_id", "").strip()
        password = request.form.get("password", "")
        rows = db.execute(
            "SELECT * FROM users WHERE username = ? OR email = ?", login_id, login_id.lower()
        )

        if len(rows) != 1 or not check_password_hash(rows[0]["hash"], password):
            flash("Invalid username/email or password.", "error")
            return render_template("login.html", login_id=login_id), 403

        session.clear()
        session["user_id"] = rows[0]["id"]
        session["username"] = rows[0]["username"]
        flash(f"Welcome back, {rows[0]['username']}!", "success")
        return redirect(url_for("menu"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    """Log out (POST only, so it happens only after the confirmation pop-up)."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/menu")
def menu():
    products = db.execute("SELECT * FROM products ORDER BY id")
    grouped = {c: [p for p in products if p["category"] == c] for c in CATEGORIES}
    return render_template("menu.html", grouped=grouped, max_qty=MAX_QTY)


# --- Cart (Create / Read / Update / Delete) --------------------------------

@app.route("/cart")
@login_required
def cart():
    items = db.execute("""
        SELECT cart.id, cart.quantity, products.name, products.category,
               products.price, products.image, products.price * cart.quantity AS subtotal
        FROM cart JOIN products ON cart.product_id = products.id
        WHERE cart.user_id = ?
        ORDER BY cart.id
    """, session["user_id"])
    total = sum(item["subtotal"] for item in items)
    return render_template("cart.html", items=items, total=total, max_qty=MAX_QTY)


@app.route("/cart/add", methods=["POST"])
@login_required
def cart_add():
    product = get_product(request.form.get("product_id"))
    qty = parse_quantity(request.form.get("quantity", 1))
    if not product or not qty:
        flash("Invalid item or quantity.", "error")
        return redirect(url_for("menu"))

    existing = db.execute(
        "SELECT id, quantity FROM cart WHERE user_id = ? AND product_id = ?",
        session["user_id"], product["id"],
    )
    if existing:
        new_qty = min(existing[0]["quantity"] + qty, MAX_QTY)
        db.execute("UPDATE cart SET quantity = ? WHERE id = ?", new_qty, existing[0]["id"])
    else:
        db.execute(
            "INSERT INTO cart (user_id, product_id, quantity) VALUES (?, ?, ?)",
            session["user_id"], product["id"], qty,
        )
    flash(f"Added {qty} × {product['name']} to your cart.", "success")
    return redirect(url_for("menu") + f"#{product['category']}")


@app.route("/cart/update", methods=["POST"])
@login_required
def cart_update():
    qty = parse_quantity(request.form.get("quantity"))
    if not qty:
        flash(f"Quantity must be between 1 and {MAX_QTY}.", "error")
    else:
        db.execute(
            "UPDATE cart SET quantity = ? WHERE id = ? AND user_id = ?",
            qty, request.form.get("cart_id"), session["user_id"],
        )
        flash("Cart updated.", "success")
    return redirect(url_for("cart"))


@app.route("/cart/remove", methods=["POST"])
@login_required
def cart_remove():
    db.execute(
        "DELETE FROM cart WHERE id = ? AND user_id = ?",
        request.form.get("cart_id"), session["user_id"],
    )
    flash("Item removed from cart.", "info")
    return redirect(url_for("cart"))


# --- Ordering ---------------------------------------------------------------

@app.route("/checkout", methods=["POST"])
@login_required
def checkout():
    """Place an order for everything in the cart, then empty the cart."""
    items = db.execute("""
        SELECT cart.product_id, cart.quantity, products.price
        FROM cart JOIN products ON cart.product_id = products.id
        WHERE cart.user_id = ?
    """, session["user_id"])
    if not items:
        flash("Your cart is empty.", "error")
        return redirect(url_for("cart"))

    order_id = create_order(session["user_id"], items)
    db.execute("DELETE FROM cart WHERE user_id = ?", session["user_id"])
    flash(f"Order #{order_id} placed! Thank you for ordering.", "success")
    return redirect(url_for("orders"))


@app.route("/buy", methods=["POST"])
@login_required
def buy_now():
    """Skip the cart and order a single product right away."""
    product = get_product(request.form.get("product_id"))
    qty = parse_quantity(request.form.get("quantity", 1))
    if not product or not qty:
        flash("Invalid item or quantity.", "error")
        return redirect(url_for("menu"))

    order_id = create_order(
        session["user_id"],
        [{"product_id": product["id"], "quantity": qty, "price": product["price"]}],
    )
    flash(f"Order #{order_id} placed! Thank you for ordering.", "success")
    return redirect(url_for("orders"))


@app.route("/orders")
@login_required
def orders():
    rows = db.execute("""
        SELECT orders.id, orders.total, orders.status, orders.created_at,
               products.name, order_items.quantity, order_items.price
        FROM orders
        JOIN order_items ON order_items.order_id = orders.id
        JOIN products ON order_items.product_id = products.id
        WHERE orders.user_id = ?
        ORDER BY orders.id DESC, order_items.id
    """, session["user_id"])

    # Group the item rows under their order
    placed = {}
    for row in rows:
        order = placed.setdefault(row["id"], {
            "id": row["id"], "total": row["total"], "status": row["status"],
            "created_at": row["created_at"], "items": [],
        })
        order["items"].append({"name": row["name"], "quantity": row["quantity"], "price": row["price"]})

    return render_template("orders.html", orders=list(placed.values()))


if __name__ == "__main__":
    app.run(debug=True)
