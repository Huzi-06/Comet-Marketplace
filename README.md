# Comet Marketplace (CS 4347 Group 3)
Requires Python 3.9+ and MySQL 8.0.16+ (CHECK constraints).

    pip install -r requirements.txt
    export DB_USER=root DB_PASSWORD=yourpassword      # Windows: set DB_USER=root
    python setup_db.py      # drops/recreates DB + sample data (rerun anytime to reset)
    python app.py           # http://127.0.0.1:5000

Sample logins (password `password123`): alice@utdallas.edu, bob@utdallas.edu, admin@utdallas.edu

## SQL injection assignment demo (separate app)
    python3 sqli_demo/sqli_demo.py      # http://127.0.0.1:5001 (can run alongside app.py)
Normal search (works on both sides): title `Wireless Mouse`, seller `Bob Smith`, category `Electronics` -> 1 row.
Injection: put `' OR '1'='1' #` in the **Listing title** field and leave seller/category blank or wrong.
Left side returns every listing; right side returns 0 rows. (`#` starts a MySQL comment, so the seller and category checks are ignored.)
