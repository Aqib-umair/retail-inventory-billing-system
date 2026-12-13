# Retail Inventory & Billing Management System

A clean, full-stack retail store management web application built for tracking inventory, processing customer bills with automatic stock deduction, monitoring low-stock items, and exporting daily sales reports.

---

## Tech Stack

- **Backend:** Python 3 (OOP design with `Product` and `InventoryManager`), Flask REST API
- **Database:** SQLite3 using raw SQL queries (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `INNER JOIN`, `GROUP BY`, `WHERE`) with `PRAGMA foreign_keys = ON`
- **Frontend:** Semantic HTML5, Plain CSS3 (Flexbox, CSS Grid, Media Queries), Vanilla JavaScript (`fetch()`, DOM manipulation)

---

## Key Features

- **KPI Summary Bar:** Live cards for Total Products, Low-Stock Alerts (`< 10`), Total Revenue (₹), and Sales Transactions.
- **Inventory Management (CRUD):** Add products, live search by name, filter by category, inline edit price/stock, and delete products (with foreign-key protection if sales exist).
- **Billing & Checkout (Auto-Stock Deduction):** Select an in-stock item, preview live total (`price × qty`), validate stock on the backend, and atomically record the sale while deducting `stock_qty` in one database transaction.
- **Low-Stock Alerts:** Automatically surfaces products with `stock_qty < 10` using red/amber status badges.
- **Sales & Revenue Reports + CSV Export:** Sales History (`INNER JOIN`), Product-Wise Revenue (`GROUP BY`), and one-click `daily_sales_report.csv` download via Python's `csv` module.

---

## How to Run Locally

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Start the Flask server:**
   ```bash
   python app.py
   ```
3. **Open in your browser:**
   Visit `http://127.0.0.1:5000` (the SQLite database `inventory.db` is auto-created and pre-seeded with 8 sample products and 4 sample sales on first run).

---

## Project Structure

```text
retail-inventory-billing/
├── app.py                  # Flask server & REST API routes (GET/POST/PUT/DELETE)
├── inventory_manager.py    # OOP classes (Product, InventoryManager) & raw SQL queries
├── requirements.txt        # Python dependency (flask)
├── templates/
│   └── index.html          # Semantic HTML5 single-page dashboard
├── static/
│   ├── style.css           # Plain CSS3 layout & responsive media queries
│   └── script.js           # Vanilla JS (fetch API, validation, DOM updates)
└── README.md
```
