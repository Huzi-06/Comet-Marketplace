# comet-marketplace

Comet Marketplace is a web application for students at the University of Texas at Dallas to buy and sell items within their campus community. Students can browse available listings, search by keyword, and filter results by category, condition, and price. Each listing shows the item's description, price, condition, and suggested meetup location.

Students with a `@utdallas.edu` email address can register to post and manage listings, make offers, and accept or reject offers on their own items. When a seller accepts an offer, the listing is marked as sold and both parties can view the transaction and leave feedback. Students can also report listings for review. Administrators can review reports, remove listings, manage categories, and suspend accounts.

The project was created as part of the CS 4337 class at the University of Texas at Dallas. It uses Flask for the web application and MySQL for storing users, listings, offers, transactions, feedback, and reports.

## Requirements

- Python 3.9+
- MySQL 8.0.16+

## Run locally

```bash
pip install -r requirements.txt
export DB_USER=root DB_PASSWORD=yourpassword
python setup_db.py
python app.py
```

Open http://127.0.0.1:5000 in your browser.

`setup_db.py` drops and recreates the database, so running it again resets local data.
