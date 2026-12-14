# comet-marketplace

Comet Marketplace was created as part of the CS 4337 class at the University of Texas at Dallas.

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
