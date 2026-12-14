"""SQL Injection assignment demo (CS 4347). INTENTIONALLY VULNERABLE on the left side.
Run separately from the main app:  python3 sqli_demo/sqli_demo.py   ->  http://127.0.0.1:5001
Never deploy this. Never merge it into app.py."""
import os

import mysql.connector
from flask import Flask, render_template_string, request

app = Flask(__name__)
DB = dict(host=os.environ.get("DB_HOST", "localhost"), user=os.environ.get("DB_USER", "root"),
          password=os.environ.get("DB_PASSWORD", ""), database="CometMarketplace")

SELECT = ("SELECT l.listing_id, l.title, c.category_name, u.name AS seller, l.item_condition, l.price, l.status "
          "FROM LISTING l JOIN CATEGORY c ON l.category_id=c.category_id JOIN USER u ON l.seller_id=u.user_id ")


def run_query(sql, params=None, prepared=False):
    conn = mysql.connector.connect(**DB)
    try:
        if prepared:
            # Real server-side prepared statement: the SQL template is sent to MySQL first,
            # then the values are bound and sent separately (code and data on different channels).
            cur = conn.cursor(prepared=True)
            cur.execute(sql, params)
            return [dict(zip(cur.column_names, row)) for row in cur.fetchall()]
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        conn.close()


def vulnerable(title, seller, category):
    # (a) BAD: user text is pasted straight into the SQL string
    sql = (SELECT + f"WHERE l.title = '{title}' AND u.name = '{seller}' AND c.category_name = '{category}'")
    return sql, run_query(sql)


def prepared(title, seller, category):
    # (b) GOOD: SQL and data are sent separately; input can never become SQL
    sql = SELECT + "WHERE l.title = %s AND u.name = %s AND c.category_name = %s"
    return sql, run_query(sql, (title, seller, category), prepared=True)


PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SQL Injection Demo</title><style>
body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f4f6f3;color:#17211c}
header{background:#154734;color:#fff;padding:16px 24px}header h1{margin:0;font-size:1.4rem}header p{margin:4px 0 0;color:#c4d8cd}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:20px;padding:20px 24px}
.panel{background:#fff;border:2px solid #dbe3dd;border-radius:12px;padding:18px}
.bad{border-color:#b3261e}.good{border-color:#1b6b34}
h2{margin:0 0 4px;font-size:1.15rem}.bad h2{color:#b3261e}.good h2{color:#1b6b34}
label{display:block;font-weight:700;margin:10px 0 3px}input{width:100%;padding:8px;border:1px solid #cdd6d0;border-radius:6px;font:inherit}
button{margin-top:14px;background:#e87500;color:#fff;border:0;padding:9px 18px;border-radius:6px;font:inherit;font-weight:700;cursor:pointer}
pre{background:#17211c;color:#d6e4dc;padding:10px;border-radius:8px;white-space:pre-wrap;word-break:break-word;font-size:.85rem}
table{border-collapse:collapse;width:100%;margin-top:8px;font-size:.88rem}th,td{border:1px solid #dbe3dd;padding:5px 7px;text-align:left}th{background:#eaf0ec}
.err{background:#fdecea;color:#b3261e;padding:8px;border-radius:6px;margin-top:8px}
@media(max-width:860px){.cols{grid-template-columns:1fr}}
</style></head><body>
<header><h1>SQL Injection Demo: Comet Marketplace</h1><p>Search listings by exact title, seller and category. Left: vulnerable. Right: prepared statements.</p></header>
<div class="cols">
{% for side in sides %}
<div class="panel {{ side.css }}"><h2>{{ side.heading }}</h2><p>{{ side.blurb }}</p>
<form method="post"><input type="hidden" name="mode" value="{{ side.mode }}">
<label>Listing title</label><input name="title" value="{{ side.vals.title }}" autocomplete="off">
<label>Seller name</label><input name="seller" value="{{ side.vals.seller }}" autocomplete="off">
<label>Category</label><input name="category" value="{{ side.vals.category }}" autocomplete="off">
<button>Search</button></form>
{% if side.ran %}
<h3>Query sent to MySQL</h3><pre>{{ side.sql }}</pre>
{% if side.params %}<p>Parameters (sent separately as data): <code>{{ side.params }}</code></p>{% endif %}
{% if side.error %}<div class="err">MySQL error: {{ side.error }}</div>
{% else %}<h3>{{ side.rows|length }} row(s) returned</h3>
{% if side.rows %}<table><tr><th>ID</th><th>Title</th><th>Category</th><th>Seller</th><th>Condition</th><th>Price</th><th>Status</th></tr>
{% for r in side.rows %}<tr><td>{{ r.listing_id }}</td><td>{{ r.title }}</td><td>{{ r.category_name }}</td><td>{{ r.seller }}</td><td>{{ r.item_condition }}</td><td>{{ r.price }}</td><td>{{ r.status }}</td></tr>{% endfor %}</table>{% endif %}
{% endif %}{% endif %}</div>
{% endfor %}</div></body></html>"""


def blank():
    return dict(title="", seller="", category="")


@app.route("/", methods=["GET", "POST"])
def home():
    sides = [dict(mode="vuln", css="bad", heading="(a) Vulnerable version",
                  blurb="Input is concatenated into the SQL string.", vals=blank(), ran=False, params=None),
             dict(mode="safe", css="good", heading="(b) Prepared statement version",
                  blurb="Input is passed as parameters.", vals=blank(), ran=False, params=None)]
    if request.method == "POST":
        mode = request.form.get("mode")
        vals = {k: request.form.get(k, "") for k in ("title", "seller", "category")}
        side = sides[0] if mode == "vuln" else sides[1]
        side["vals"], side["ran"], side["error"], side["rows"] = vals, True, None, []
        fn = vulnerable if mode == "vuln" else prepared
        if mode == "safe":
            side["params"] = tuple(vals.values())
        try:
            side["sql"], side["rows"] = fn(**vals)
        except mysql.connector.Error as e:
            side["sql"] = (SELECT + f"WHERE l.title = '{vals['title']}' AND u.name = '{vals['seller']}' "
                           f"AND c.category_name = '{vals['category']}'") if mode == "vuln" else SELECT
            side["error"] = str(e)
    return render_template_string(PAGE, sides=sides)


if __name__ == "__main__":
    app.run(port=5001, debug=False)
