import os
import re
from functools import wraps

import mysql.connector
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")

DB = dict(host=os.environ.get("DB_HOST", "localhost"),
          user=os.environ.get("DB_USER", "root"),
          password=os.environ.get("DB_PASSWORD", ""),
          database="CometMarketplace")
CONDITIONS = ["New", "Like New", "Good", "Fair", "Poor"]


def query(sql, params=(), one=False, write=False):
    """Run a parameterized query. Returns rows (or lastrowid for writes)."""
    conn = mysql.connector.connect(**DB)
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        if write:
            conn.commit()
            return cur.lastrowid
        rows = cur.fetchall()
        return (rows[0] if rows else None) if one else rows
    finally:
        conn.close()


def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if "user_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return f(*a, **kw)
    return wrapper


def student_required(f):
    """Business rule from the design: only students post, offer, rate and report."""
    @wraps(f)
    def wrapper(*a, **kw):
        if session.get("role") != "student":
            flash("Only student accounts can do this.", "error")
            return redirect(url_for("index"))
        return f(*a, **kw)
    return wrapper


@app.template_filter("badge")
def badge(text):
    from markupsafe import Markup, escape
    slug = str(text).lower().replace(" ", "-")
    return Markup(f'<span class="badge b-{escape(slug)}">{escape(text)}</span>')


@app.context_processor
def inject_user():
    return dict(current_user=session.get("name"), is_admin=session.get("role") == "admin")


# ---------- Auth ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        phone = request.form.get("phone_number", "").strip() or None
        errors = []
        if not name or len(name) > 100:
            errors.append("Name is required (max 100 characters).")
        if not re.fullmatch(r"[^@\s]+@utdallas\.edu", email):
            errors.append("Use a valid @utdallas.edu email address.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if phone and not re.fullmatch(r"[0-9()+\- ]{7,20}", phone):
            errors.append("Phone number may only contain digits, spaces, +, -, ( ).")
        if not errors and query("SELECT 1 FROM USER WHERE email=%s", (email,), one=True):
            errors.append("An account with this email already exists.")
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("register.html", form=request.form)
        query("INSERT INTO USER (name,email,password_hash,phone_number) VALUES (%s,%s,%s,%s)",
              (name, email, generate_password_hash(password), phone), write=True)
        flash("Account created. Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = query("SELECT * FROM USER WHERE email=%s", (email,), one=True)
        if not user or not check_password_hash(user["password_hash"], request.form.get("password", "")):
            flash("Invalid email or password.", "error")
        elif user["account_status"] == "suspended":
            flash("This account has been suspended.", "error")
        else:
            session.clear()
            session.update(user_id=user["user_id"], name=user["name"], role=user["role"])
            flash(f"Welcome, {user['name']}!", "success")
            return redirect(url_for("index"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ---------- Listings: Read ----------
@app.route("/")
def index():
    search = request.args.get("search", "").strip()
    category_id = request.args.get("category_id", "").strip()
    condition = request.args.get("item_condition", "").strip()
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()

    sql = ("SELECT l.*, c.category_name FROM LISTING l JOIN CATEGORY c ON l.category_id=c.category_id "
           "WHERE l.status='Available'")
    params = []
    try:
        if search:
            sql += " AND (l.title LIKE %s OR l.description LIKE %s)"
            params += [f"%{search}%"] * 2
        if category_id:
            sql += " AND l.category_id=%s"
            params.append(int(category_id))
        if condition in CONDITIONS:
            sql += " AND l.item_condition=%s"
            params.append(condition)
        if min_price:
            sql += " AND l.price>=%s"
            params.append(float(min_price))
        if max_price:
            sql += " AND l.price<=%s"
            params.append(float(max_price))
    except ValueError:
        flash("Category and prices must be valid numbers.", "error")
        return redirect(url_for("index"))
    if min_price and max_price and float(min_price) > float(max_price):
        flash("Minimum price cannot be greater than maximum price.", "error")
        return redirect(url_for("index"))
    listings = query(sql + " ORDER BY l.date_posted DESC", params)
    categories = query("SELECT * FROM CATEGORY ORDER BY category_name")
    return render_template("index.html", listings=listings, categories=categories,
                           conditions=CONDITIONS, f=request.args)


@app.route("/listing/<int:listing_id>")
def listing_detail(listing_id):
    l = query("SELECT l.*, c.category_name, u.name AS seller_name, u.email AS seller_email, "
              "u.phone_number AS seller_phone FROM LISTING l JOIN CATEGORY c ON l.category_id=c.category_id "
              "JOIN USER u ON l.seller_id=u.user_id WHERE l.listing_id=%s", (listing_id,), one=True)
    if not l:
        abort(404)
    is_party = session.get("user_id") == l["seller_id"] or session.get("role") == "admin"
    if not is_party:
        l["seller_email"] = l["seller_phone"] = None
    stats = query("SELECT AVG(rating) AS avg_rating, COUNT(*) AS n FROM FEEDBACK WHERE reviewee_id=%s",
                  (l["seller_id"],), one=True)
    reviews = query("SELECT f.rating, f.comment, f.feedback_date, u.name AS reviewer_name FROM FEEDBACK f "
                    "JOIN USER u ON f.reviewer_id=u.user_id WHERE f.reviewee_id=%s "
                    "ORDER BY f.feedback_date DESC LIMIT 5", (l["seller_id"],))
    offers = []
    if session.get("user_id") == l["seller_id"]:
        offers = query("SELECT o.*, u.name AS buyer_name FROM OFFER o JOIN USER u ON o.buyer_id=u.user_id "
                       "WHERE o.listing_id=%s ORDER BY o.offer_date DESC", (listing_id,))
    return render_template("listing.html", l=l, offers=offers, stats=stats, reviews=reviews, is_party=is_party)


# ---------- Listings: Create / Update / Delete ----------
def validate_listing(form):
    errors, data = [], {}
    data["title"] = form.get("title", "").strip()
    data["description"] = form.get("description", "").strip() or None
    data["item_condition"] = form.get("item_condition", "")
    data["meetup_location"] = form.get("meetup_location", "").strip()
    if not data["title"] or len(data["title"]) > 100:
        errors.append("Title is required (max 100 characters).")
    if data["description"] and len(data["description"]) > 1000:
        errors.append("Description must be 1000 characters or fewer.")
    if data["item_condition"] not in CONDITIONS:
        errors.append("Choose a valid condition.")
    if not data["meetup_location"] or len(data["meetup_location"]) > 100:
        errors.append("Meetup location is required (max 100 characters).")
    try:
        data["price"] = round(float(form.get("price", "")), 2)
        if data["price"] < 0 or data["price"] > 99999999.99:
            errors.append("Price must be between 0 and 99,999,999.99.")
    except ValueError:
        errors.append("Price must be a number.")
    try:
        data["category_id"] = int(form.get("category_id", ""))
        if not query("SELECT 1 FROM CATEGORY WHERE category_id=%s", (data["category_id"],), one=True):
            errors.append("Selected category does not exist.")
    except ValueError:
        errors.append("Choose a category.")
    return errors, data


def get_owned_listing(listing_id):
    l = query("SELECT * FROM LISTING WHERE listing_id=%s", (listing_id,), one=True)
    if not l:
        abort(404)
    if l["seller_id"] != session["user_id"] and session.get("role") != "admin":
        abort(403)
    return l


@app.route("/listing/new", methods=["GET", "POST"])
@login_required
@student_required
def create_listing():
    categories = query("SELECT * FROM CATEGORY ORDER BY category_name")
    if request.method == "POST":
        errors, d = validate_listing(request.form)
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("listing_form.html", categories=categories, conditions=CONDITIONS,
                                   l=request.form, mode="create")
        new_id = query("INSERT INTO LISTING (seller_id,category_id,title,description,item_condition,price,"
                       "meetup_location) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                       (session["user_id"], d["category_id"], d["title"], d["description"],
                        d["item_condition"], d["price"], d["meetup_location"]), write=True)
        flash("Listing posted.", "success")
        return redirect(url_for("listing_detail", listing_id=new_id))
    return render_template("listing_form.html", categories=categories, conditions=CONDITIONS, l={}, mode="create")


@app.route("/listing/<int:listing_id>/edit", methods=["GET", "POST"])
@login_required
def edit_listing(listing_id):
    l = get_owned_listing(listing_id)
    categories = query("SELECT * FROM CATEGORY ORDER BY category_name")
    if request.method == "POST":
        errors, d = validate_listing(request.form)
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("listing_form.html", categories=categories, conditions=CONDITIONS,
                                   l=request.form, mode="edit", listing_id=listing_id)
        query("UPDATE LISTING SET category_id=%s,title=%s,description=%s,item_condition=%s,price=%s,"
              "meetup_location=%s WHERE listing_id=%s",
              (d["category_id"], d["title"], d["description"], d["item_condition"], d["price"],
               d["meetup_location"], listing_id), write=True)
        flash("Listing updated.", "success")
        return redirect(url_for("listing_detail", listing_id=listing_id))
    return render_template("listing_form.html", categories=categories, conditions=CONDITIONS, l=l,
                           mode="edit", listing_id=listing_id)


@app.route("/listing/<int:listing_id>/delete", methods=["POST"])
@login_required
def delete_listing(listing_id):
    get_owned_listing(listing_id)
    try:
        query("DELETE FROM LISTING WHERE listing_id=%s", (listing_id,), write=True)
        flash("Listing deleted.", "success")
    except mysql.connector.IntegrityError:
        flash("This listing has a transaction or report on record and cannot be deleted.", "error")
        return redirect(url_for("listing_detail", listing_id=listing_id))
    return redirect(url_for("my_listings"))


@app.route("/my-listings")
@login_required
def my_listings():
    rows = query("SELECT l.*, c.category_name FROM LISTING l JOIN CATEGORY c ON l.category_id=c.category_id "
                 "WHERE l.seller_id=%s ORDER BY l.date_posted DESC", (session["user_id"],))
    return render_template("my_listings.html", listings=rows)



# ---------- Offers ----------
@app.route("/listing/<int:listing_id>/offer", methods=["POST"])
@login_required
@student_required
def make_offer(listing_id):
    l = query("SELECT * FROM LISTING WHERE listing_id=%s", (listing_id,), one=True)
    if not l:
        abort(404)
    try:
        amount = round(float(request.form.get("offer_amount", "")), 2)
    except ValueError:
        flash("Offer amount must be a number.", "error")
        return redirect(url_for("listing_detail", listing_id=listing_id))
    if l["seller_id"] == session["user_id"]:
        flash("You cannot make an offer on your own listing.", "error")
    elif l["status"] != "Available":
        flash("This listing is no longer available.", "error")
    elif amount <= 0 or amount > 99999999.99:
        flash("Offer must be greater than $0.", "error")
    elif query("SELECT 1 FROM OFFER WHERE listing_id=%s AND buyer_id=%s AND offer_status='pending'",
               (listing_id, session["user_id"]), one=True):
        flash("You already have a pending offer on this listing.", "error")
    else:
        query("INSERT INTO OFFER (listing_id,buyer_id,offer_amount) VALUES (%s,%s,%s)",
              (listing_id, session["user_id"], amount), write=True)
        flash("Offer submitted.", "success")
    return redirect(url_for("listing_detail", listing_id=listing_id))


@app.route("/my-offers")
@login_required
def my_offers():
    rows = query("SELECT o.*, l.title, l.price FROM OFFER o JOIN LISTING l ON o.listing_id=l.listing_id "
                 "WHERE o.buyer_id=%s ORDER BY o.offer_date DESC", (session["user_id"],))
    return render_template("my_offers.html", offers=rows)


@app.route("/offer/<int:offer_id>/<action>", methods=["POST"])
@login_required
def respond_offer(offer_id, action):
    if action not in ("accept", "reject"):
        abort(404)
    o = query("SELECT o.*, l.seller_id, l.status AS listing_status FROM OFFER o "
              "JOIN LISTING l ON o.listing_id=l.listing_id WHERE o.offer_id=%s", (offer_id,), one=True)
    if not o:
        abort(404)
    if o["seller_id"] != session["user_id"]:
        abort(403)
    back = redirect(url_for("listing_detail", listing_id=o["listing_id"]))
    if o["offer_status"] != "pending":
        flash("This offer has already been answered.", "error")
        return back
    if action == "reject":
        query("UPDATE OFFER SET offer_status='rejected' WHERE offer_id=%s", (offer_id,), write=True)
        flash("Offer rejected.", "success")
        return back
    if o["listing_status"] != "Available":
        flash("This listing is no longer available.", "error")
        return back
    # Accept: all four changes succeed together or not at all
    conn = mysql.connector.connect(**DB)
    try:
        cur = conn.cursor()
        cur.execute("UPDATE OFFER SET offer_status='accepted' WHERE offer_id=%s", (offer_id,))
        cur.execute("UPDATE OFFER SET offer_status='rejected' WHERE listing_id=%s AND offer_id<>%s "
                    "AND offer_status='pending'", (o["listing_id"], offer_id))
        cur.execute("UPDATE LISTING SET status='Sold' WHERE listing_id=%s", (o["listing_id"],))
        cur.execute("INSERT INTO `TRANSACTION` (offer_id,listing_id,buyer_id) VALUES (%s,%s,%s)",
                    (offer_id, o["listing_id"], o["buyer_id"]))
        conn.commit()
        flash("Offer accepted. The listing is now Sold. The buyer's contact details are below.", "success")
    except mysql.connector.Error:
        conn.rollback()
        flash("Could not accept the offer. Nothing was changed.", "error")
    finally:
        conn.close()
    return redirect(url_for("transactions"))


# ---------- Transactions & feedback ----------
TX_SQL = ("SELECT t.*, l.title, l.seller_id, o.offer_amount, b.name AS buyer_name, s.name AS seller_name, b.email AS buyer_email, b.phone_number AS buyer_phone, "
          "s.email AS seller_email, s.phone_number AS seller_phone, "
          "(SELECT COUNT(*) FROM FEEDBACK f WHERE f.transaction_id=t.transaction_id AND f.reviewer_id=%s) AS reviewed "
          "FROM `TRANSACTION` t JOIN LISTING l ON t.listing_id=l.listing_id JOIN OFFER o ON t.offer_id=o.offer_id "
          "JOIN USER b ON t.buyer_id=b.user_id JOIN USER s ON l.seller_id=s.user_id ")


@app.route("/transactions")
@login_required
def transactions():
    uid = session["user_id"]
    rows = query(TX_SQL + "WHERE t.buyer_id=%s OR l.seller_id=%s ORDER BY t.transaction_date DESC", (uid, uid, uid))
    return render_template("transactions.html", rows=rows, uid=uid)


@app.route("/transaction/<int:tx_id>/feedback", methods=["GET", "POST"])
@login_required
@student_required
def leave_feedback(tx_id):
    uid = session["user_id"]
    t = query(TX_SQL + "WHERE t.transaction_id=%s", (uid, tx_id), one=True)
    if not t:
        abort(404)
    if uid not in (t["buyer_id"], t["seller_id"]):
        abort(403)
    reviewee_id = t["seller_id"] if uid == t["buyer_id"] else t["buyer_id"]
    reviewee = t["seller_name"] if uid == t["buyer_id"] else t["buyer_name"]
    if t["reviewed"]:
        flash("You have already left feedback for this transaction.", "error")
        return redirect(url_for("transactions"))
    if request.method == "POST":
        comment = request.form.get("comment", "").strip() or None
        try:
            rating = int(request.form.get("rating", ""))
        except ValueError:
            rating = 0
        if rating not in range(1, 6):
            flash("Choose a rating from 1 to 5.", "error")
        elif comment and len(comment) > 500:
            flash("Comment must be 500 characters or fewer.", "error")
        else:
            query("INSERT INTO FEEDBACK (transaction_id,reviewer_id,reviewee_id,rating,comment) "
                  "VALUES (%s,%s,%s,%s,%s)", (tx_id, uid, reviewee_id, rating, comment), write=True)
            flash("Feedback submitted.", "success")
            return redirect(url_for("transactions"))
    return render_template("feedback.html", t=t, reviewee=reviewee)



# ---------- Reports ----------
REASONS = ["Prohibited item", "Scam", "Inappropriate content", "Other"]


@app.route("/listing/<int:listing_id>/report", methods=["GET", "POST"])
@login_required
@student_required
def report_listing(listing_id):
    l = query("SELECT listing_id, title, seller_id FROM LISTING WHERE listing_id=%s", (listing_id,), one=True)
    if not l:
        abort(404)
    if l["seller_id"] == session["user_id"]:
        flash("You cannot report your own listing.", "error")
        return redirect(url_for("listing_detail", listing_id=listing_id))
    if request.method == "POST":
        reason = request.form.get("reason", "")
        desc = request.form.get("description", "").strip() or None
        if reason not in REASONS:
            flash("Choose a reason for the report.", "error")
        elif desc and len(desc) > 500:
            flash("Description must be 500 characters or fewer.", "error")
        elif query("SELECT 1 FROM REPORT WHERE listing_id=%s AND reporter_id=%s AND report_status='pending'",
                   (listing_id, session["user_id"]), one=True):
            flash("You already have a pending report on this listing.", "error")
            return redirect(url_for("listing_detail", listing_id=listing_id))
        else:
            query("INSERT INTO REPORT (listing_id,reporter_id,reason,description) VALUES (%s,%s,%s,%s)",
                  (listing_id, session["user_id"], reason, desc), write=True)
            flash("Report submitted. An administrator will review it.", "success")
            return redirect(url_for("listing_detail", listing_id=listing_id))
    return render_template("report_form.html", l=l, reasons=REASONS)


# ---------- Admin ----------
def admin_required(f):
    @wraps(f)
    @login_required
    def wrapper(*a, **kw):
        if session.get("role") != "admin":
            abort(403)
        return f(*a, **kw)
    return wrapper


@app.route("/admin")
@admin_required
def admin():
    reports = query("SELECT r.*, l.title, u.name AS reporter_name FROM REPORT r "
                    "JOIN LISTING l ON r.listing_id=l.listing_id JOIN USER u ON r.reporter_id=u.user_id "
                    "ORDER BY r.report_status='pending' DESC, r.report_date DESC")
    listings = query("SELECT l.listing_id, l.title, l.status, u.name AS seller_name FROM LISTING l "
                     "JOIN USER u ON l.seller_id=u.user_id ORDER BY l.date_posted DESC")
    categories = query("SELECT * FROM CATEGORY ORDER BY category_name")
    users = query("SELECT user_id, name, email, role, account_status FROM USER ORDER BY name")
    return render_template("admin.html", reports=reports, listings=listings, categories=categories, users=users)


@app.route("/admin/report/<int:report_id>/<action>", methods=["POST"])
@admin_required
def admin_report(report_id, action):
    r = query("SELECT * FROM REPORT WHERE report_id=%s", (report_id,), one=True)
    if not r:
        abort(404)
    if action not in ("remove_and_resolve", "dismiss"):
        abort(404)
    if r["report_status"] != "pending":
        flash("This report has already been handled.", "error")
        return redirect(url_for("admin"))
    status = "dismissed" if action == "dismiss" else "resolved"
    conn = mysql.connector.connect(**DB)
    try:
        cur = conn.cursor()
        if action == "remove_and_resolve":
            cur.execute("UPDATE LISTING SET status='Removed' WHERE listing_id=%s", (r["listing_id"],))
        cur.execute("UPDATE REPORT SET report_status=%s, reviewed_by=%s, resolved_date=NOW() WHERE report_id=%s",
                    (status, session["user_id"], report_id))
        conn.commit()
        flash("Listing removed and report resolved." if status == "resolved" else "Report dismissed.", "success")
    except mysql.connector.Error:
        conn.rollback()
        flash("Could not update the report. Nothing was changed.", "error")
    finally:
        conn.close()
    return redirect(url_for("admin"))


@app.route("/admin/listing/<int:listing_id>/remove", methods=["POST"])
@admin_required
def admin_remove_listing(listing_id):
    query("UPDATE LISTING SET status='Removed' WHERE listing_id=%s", (listing_id,), write=True)
    flash("Listing removed.", "success")
    return redirect(url_for("admin"))


@app.route("/admin/category", methods=["POST"])
@admin_required
def admin_category():
    action = request.form.get("action")
    name = request.form.get("category_name", "").strip()
    cid = request.form.get("category_id", "")
    if action in ("add_category", "rename_category") and (not name or len(name) > 50):
        flash("Category name is required (max 50 characters).", "error")
    elif action in ("add_category", "rename_category") and query(
            "SELECT 1 FROM CATEGORY WHERE category_name=%s AND category_id<>%s", (name, cid or 0), one=True):
        flash("A category with that name already exists.", "error")
    elif action == "add_category":
        query("INSERT INTO CATEGORY (category_name) VALUES (%s)", (name,), write=True)
        flash("Category added.", "success")
    elif action == "rename_category":
        query("UPDATE CATEGORY SET category_name=%s WHERE category_id=%s", (name, cid), write=True)
        flash("Category renamed.", "success")
    elif action == "delete_category":
        try:
            query("DELETE FROM CATEGORY WHERE category_id=%s", (cid,), write=True)
            flash("Category deleted.", "success")
        except mysql.connector.IntegrityError:
            flash("Cannot delete a category that still has listings.", "error")
    return redirect(url_for("admin"))


@app.route("/admin/user/<int:user_id>/status", methods=["POST"])
@admin_required
def admin_user_status(user_id):
    status = request.form.get("account_status")
    if status not in ("active", "suspended"):
        abort(400)
    if user_id == session["user_id"]:
        flash("You cannot change your own account status.", "error")
    else:
        query("UPDATE USER SET account_status=%s WHERE user_id=%s", (status, user_id), write=True)
        flash(f"Account set to {status}.", "success")
    return redirect(url_for("admin"))


@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", msg="You don't have permission to do that."), 403


@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", msg="Page not found."), 404


if __name__ == "__main__":
    app.run(debug=True)
