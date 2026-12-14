"""Drops and recreates CometMarketplace, then loads sample data. Run: python setup_db.py"""
import os
import mysql.connector
from werkzeug.security import generate_password_hash

conn = mysql.connector.connect(host=os.environ.get("DB_HOST", "localhost"),
                               user=os.environ.get("DB_USER", "root"),
                               password=os.environ.get("DB_PASSWORD", ""))
cur = conn.cursor()
cur.execute("DROP DATABASE IF EXISTS CometMarketplace")
script = open(os.path.join(os.path.dirname(__file__), "sql", "create.sql")).read()
for stmt in script.split(";"):
    if stmt.strip():
        cur.execute(stmt)
cur.execute("USE CometMarketplace")
views = open(os.path.join(os.path.dirname(__file__), "sql", "views.sql")).read()
for stmt in views.split(";"):
    if stmt.strip() and not stmt.strip().upper().startswith("USE"):
        cur.execute(stmt)

pw = generate_password_hash("password123")
users = [("Admin User", "admin@utdallas.edu", "admin", None),
         ("Alice Johnson", "alice@utdallas.edu", "student", "972-555-0101"),
         ("Bob Smith", "bob@utdallas.edu", "student", "972-555-0102")]
for n, e, r, p in users:
    cur.execute("INSERT INTO USER (name,email,password_hash,phone_number,role) VALUES (%s,%s,%s,%s,%s)", (n, e, pw, p, r))
for c in ["Textbooks", "Electronics", "Furniture", "Clothing", "Other"]:
    cur.execute("INSERT INTO CATEGORY (category_name) VALUES (%s)", (c,))
listings = [(2, 1, "Calculus Early Transcendentals", "8th edition, light highlighting", "Good", 45.00, "McDermott Library"),
            (2, 2, "TI-84 Plus Calculator", "Works perfectly", "Like New", 60.00, "Student Union"),
            (2, 3, "Desk Lamp", None, "Fair", 8.50, "Residence Hall North"),
            (3, 1, "Database Systems Textbook", "Elmasri & Navathe", "Good", 70.00, "ECSW Lobby"),
            (3, 2, "Wireless Mouse", "Logitech, barely used", "Like New", 15.00, "Student Union"),
            (3, 4, "UTD Hoodie (M)", "Worn twice", "Like New", 25.00, "Activity Center"),
            (3, 3, "Mini Fridge", "Works great, 3.2 cu ft", "Good", 80.00, "Waterview Apartments"),
            (2, 5, "Backpack", "Black, 25L", "Good", 20.00, "McDermott Library")]
cur.executemany("INSERT INTO LISTING (seller_id,category_id,title,description,item_condition,price,meetup_location) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s)", listings)
cur.execute("INSERT INTO LISTING (seller_id,category_id,title,description,item_condition,price,meetup_location,status) "
            "VALUES (2,2,'Scientific Calculator','Casio fx-115ES','Good',12.00,'Student Union','Sold')")
cur.execute("INSERT INTO OFFER (listing_id,buyer_id,offer_amount,offer_status) VALUES (9,3,10.00,'accepted')")
cur.execute("INSERT INTO `TRANSACTION` (offer_id,listing_id,buyer_id) VALUES (1,9,3)")
cur.execute("INSERT INTO FEEDBACK (transaction_id,reviewer_id,reviewee_id,rating,comment) VALUES "
            "(1,3,2,5,'Smooth handoff, item as described.'),(1,2,3,5,'Quick to respond and on time.')")
conn.commit()
print("Database ready. Logins: alice@utdallas.edu / bob@utdallas.edu / admin@utdallas.edu, password: password123")
