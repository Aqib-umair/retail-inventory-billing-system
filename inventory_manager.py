"""
inventory_manager.py
--------------------
Data access and business logic layer for the Retail Inventory & Billing Management System.
Uses Python's built-in sqlite3 module with raw SQL queries (no ORM) and clean OOP design.
"""

import csv
import io
import sqlite3
from datetime import datetime


class Product:
    """Represents a single retail product in the inventory."""

    def __init__(self, name, category, price, stock_qty, product_id=None):
        """Initialize a Product instance with its core attributes."""
        self.product_id = product_id
        self.name = name
        self.category = category
        self.price = float(price)
        self.stock_qty = int(stock_qty)

    def to_dict(self):
        """Convert the Product object into a JSON-serializable dictionary."""
        return {
            "product_id": self.product_id,
            "name": self.name,
            "category": self.category,
            "price": round(self.price, 2),
            "stock_qty": self.stock_qty,
        }


class InventoryManager:
    """
    Encapsulates all SQLite database operations, input validation,
    billing transactions, analytics queries, and CSV export.
    """

    LOW_STOCK_THRESHOLD = 10

    def __init__(self, db_path="inventory.db"):
        """Store the SQLite database file path."""
        self.db_path = db_path

    def _get_connection(self):
        """
        Open a new SQLite connection with Row factory enabled (dict-like access)
        and foreign key constraints turned ON.
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_db(self):
        """
        Create the 'products' and 'sales' tables if they do not exist,
        and pre-seed sample data on the first run.
        """
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()

            # 1. Create products table with price and stock_qty CHECK constraints
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS products (
                    product_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    price REAL NOT NULL CHECK(price >= 0),
                    stock_qty INTEGER NOT NULL CHECK(stock_qty >= 0)
                );
                """
            )

            # 2. Create sales table with FOREIGN KEY referencing products
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS sales (
                    sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    qty_sold INTEGER NOT NULL CHECK(qty_sold > 0),
                    total_amount REAL NOT NULL,
                    sale_date TEXT NOT NULL,
                    FOREIGN KEY (product_id) REFERENCES products(product_id)
                );
                """
            )

            conn.commit()
            self._seed_sample_data(conn)
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            raise RuntimeError(f"Database initialization failed: {err}") from err
        finally:
            if conn:
                conn.close()

    def _seed_sample_data(self, conn):
        """
        Insert 8 realistic retail products (in INR) and 4 sample sales rows
        ONLY if the products table is currently empty.
        """
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) AS count FROM products;")
        product_count = cursor.fetchone()["count"]

        if product_count > 0:
            return

        # 8 sample products across Electronics, Personal Care, and Stationery
        # Includes items with stock_qty < 10 to trigger Low-Stock Alerts immediately
        sample_products = [
            ("Wireless Optical Mouse", "Electronics", 599.00, 25),
            ("USB-C Fast Charger 20W", "Electronics", 799.00, 6),      # Low stock
            ("Bluetooth Earbuds", "Electronics", 1499.00, 14),
            ("Herbal Neem Face Wash", "Personal Care", 249.00, 32),
            ("Aloe Vera Moisturizer", "Personal Care", 320.00, 4),     # Low stock
            ("Premium Gel Pen (Pack of 10)", "Stationery", 120.00, 45),
            ("A4 Spiral Notebook (200 Pages)", "Stationery", 180.00, 8), # Low stock
            ("Scientific Calculator", "Stationery", 850.00, 18),
        ]

        cursor.executemany(
            """
            INSERT INTO products (name, category, price, stock_qty)
            VALUES (?, ?, ?, ?);
            """,
            sample_products,
        )

        # Fetch inserted product IDs and prices to build accurate sample sales
        cursor.execute("SELECT product_id, price FROM products ORDER BY product_id ASC;")
        rows = cursor.fetchall()

        # 4 sample sales rows in YYYY-MM-DD HH:MM:SS format
        sample_sales = [
            (rows[0]["product_id"], 2, round(rows[0]["price"] * 2, 2), "2026-12-12 10:15:30"),
            (rows[1]["product_id"], 1, round(rows[1]["price"] * 1, 2), "2026-12-12 13:40:12"),
            (rows[3]["product_id"], 3, round(rows[3]["price"] * 3, 2), "2026-12-13 09:25:00"),
            (rows[5]["product_id"], 5, round(rows[5]["price"] * 5, 2), "2026-12-13 11:50:45"),
        ]

        cursor.executemany(
            """
            INSERT INTO sales (product_id, qty_sold, total_amount, sale_date)
            VALUES (?, ?, ?, ?);
            """,
            sample_sales,
        )

        conn.commit()

    def get_all_products(self, search="", category=""):
        """
        Return all products as a list of dictionaries, optionally filtered
        by product name (case-insensitive) and/or category.
        """
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()

            query = "SELECT product_id, name, category, price, stock_qty FROM products WHERE 1=1"
            params = []

            if search and search.strip():
                query += " AND LOWER(name) LIKE LOWER(?)"
                params.append(f"%{search.strip()}%")

            if category and category.strip():
                query += " AND category = ?"
                params.append(category.strip())

            query += " ORDER BY product_id ASC;"

            cursor.execute(query, params)
            rows = cursor.fetchall()

            products = [
                Product(
                    product_id=row["product_id"],
                    name=row["name"],
                    category=row["category"],
                    price=row["price"],
                    stock_qty=row["stock_qty"],
                ).to_dict()
                for row in rows
            ]
            return products
        finally:
            if conn:
                conn.close()

    def get_categories(self):
        """Return a sorted list of distinct product categories."""
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT category FROM products ORDER BY category ASC;")
            return [row["category"] for row in cursor.fetchall()]
        finally:
            if conn:
                conn.close()

    def add_product(self, name, category, price, stock_qty):
        """Validate inputs and insert a new product into the products table."""
        clean_name = str(name or "").strip()
        clean_category = str(category or "").strip()

        if not clean_name:
            raise ValueError("Product name is required.")
        if not clean_category:
            raise ValueError("Category is required.")

        try:
            parsed_price = float(price)
            parsed_stock = int(stock_qty)
        except (TypeError, ValueError) as err:
            raise ValueError("Price must be a valid number and stock quantity must be an integer.") from err

        if parsed_price < 0:
            raise ValueError("Price cannot be negative.")
        if parsed_stock < 0:
            raise ValueError("Stock quantity cannot be negative.")

        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO products (name, category, price, stock_qty)
                VALUES (?, ?, ?, ?);
                """,
                (clean_name, clean_category, round(parsed_price, 2), parsed_stock),
            )
            conn.commit()
            new_id = cursor.lastrowid
            return Product(
                product_id=new_id,
                name=clean_name,
                category=clean_category,
                price=parsed_price,
                stock_qty=parsed_stock,
            ).to_dict()
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            raise RuntimeError(f"Failed to add product: {err}") from err
        finally:
            if conn:
                conn.close()

    def update_product(self, product_id, price, stock_qty):
        """Update the price and stock quantity of an existing product."""
        try:
            parsed_id = int(product_id)
            parsed_price = float(price)
            parsed_stock = int(stock_qty)
        except (TypeError, ValueError) as err:
            raise ValueError("Invalid product ID, price, or stock quantity.") from err

        if parsed_price < 0:
            raise ValueError("Price cannot be negative.")
        if parsed_stock < 0:
            raise ValueError("Stock quantity cannot be negative.")

        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE products
                SET price = ?, stock_qty = ?
                WHERE product_id = ?;
                """,
                (round(parsed_price, 2), parsed_stock, parsed_id),
            )

            if cursor.rowcount == 0:
                raise ValueError(f"Product with ID {parsed_id} not found.")

            conn.commit()

            cursor.execute(
                "SELECT product_id, name, category, price, stock_qty FROM products WHERE product_id = ?;",
                (parsed_id,),
            )
            row = cursor.fetchone()
            return Product(
                product_id=row["product_id"],
                name=row["name"],
                category=row["category"],
                price=row["price"],
                stock_qty=row["stock_qty"],
            ).to_dict()
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            raise RuntimeError(f"Failed to update product: {err}") from err
        finally:
            if conn:
                conn.close()

    def delete_product(self, product_id):
        """
        Delete a product by ID. If the product has linked sales records,
        catch the SQLite foreign key error and raise a user-friendly ValueError.
        """
        try:
            parsed_id = int(product_id)
        except (TypeError, ValueError) as err:
            raise ValueError("Invalid product ID.") from err

        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM products WHERE product_id = ?;", (parsed_id,))

            if cursor.rowcount == 0:
                raise ValueError(f"Product with ID {parsed_id} not found.")

            conn.commit()
            return True
        except sqlite3.IntegrityError as err:
            if conn:
                conn.rollback()
            raise ValueError(
                "Cannot delete this product because it already has sales history. "
                "You can set its stock to 0 instead."
            ) from err
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            raise RuntimeError(f"Failed to delete product: {err}") from err
        finally:
            if conn:
                conn.close()

    def create_sale(self, product_id, qty_sold):
        """
        Validate stock and process a sale in a single atomic transaction:
        1. Verify product exists and qty_sold > 0 and qty_sold <= stock_qty.
        2. Insert row into 'sales'.
        3. Deduct qty_sold from 'products.stock_qty'.
        """
        try:
            parsed_id = int(product_id)
            parsed_qty = int(qty_sold)
        except (TypeError, ValueError) as err:
            raise ValueError("Product ID and quantity must be valid integers.") from err

        if parsed_qty <= 0:
            raise ValueError("Quantity sold must be greater than 0.")

        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()

            # Check current product price and available stock
            cursor.execute(
                "SELECT product_id, name, price, stock_qty FROM products WHERE product_id = ?;",
                (parsed_id,),
            )
            product = cursor.fetchone()

            if not product:
                raise ValueError("Selected product does not exist.")

            available_stock = product["stock_qty"]
            if parsed_qty > available_stock:
                raise ValueError(
                    f"Insufficient stock for '{product['name']}'. "
                    f"Requested: {parsed_qty}, Available: {available_stock}."
                )

            unit_price = float(product["price"])
            total_amount = round(unit_price * parsed_qty, 2)
            sale_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            # Step 1: Insert into sales
            cursor.execute(
                """
                INSERT INTO sales (product_id, qty_sold, total_amount, sale_date)
                VALUES (?, ?, ?, ?);
                """,
                (parsed_id, parsed_qty, total_amount, sale_date),
            )
            sale_id = cursor.lastrowid

            # Step 2: Deduct stock from products in the same transaction
            cursor.execute(
                """
                UPDATE products
                SET stock_qty = stock_qty - ?
                WHERE product_id = ?;
                """,
                (parsed_qty, parsed_id),
            )

            conn.commit()

            return {
                "sale_id": sale_id,
                "product_id": parsed_id,
                "product_name": product["name"],
                "qty_sold": parsed_qty,
                "unit_price": round(unit_price, 2),
                "total_amount": total_amount,
                "sale_date": sale_date,
            }
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            raise RuntimeError(f"Billing transaction failed: {err}") from err
        finally:
            if conn:
                conn.close()

    def get_low_stock_products(self):
        """Return all products with stock_qty < 10 ordered from lowest to highest."""
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT product_id, name, category, stock_qty
                FROM products
                WHERE stock_qty < ?
                ORDER BY stock_qty ASC;
                """,
                (self.LOW_STOCK_THRESHOLD,),
            )
            return [dict(row) for row in cursor.fetchall()]
        finally:
            if conn:
                conn.close()

    def get_sales_history(self):
        """Return full sales history joined with product details."""
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT
                    s.sale_id,
                    s.product_id,
                    p.name AS product_name,
                    p.category,
                    p.price AS unit_price,
                    s.qty_sold,
                    s.total_amount,
                    s.sale_date
                FROM sales s
                INNER JOIN products p ON s.product_id = p.product_id
                ORDER BY s.sale_id DESC;
                """
            )
            return [dict(row) for row in cursor.fetchall()]
        finally:
            if conn:
                conn.close()

    def get_product_revenue_breakdown(self):
        """Return total units sold and revenue per product using GROUP BY."""
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT
                    p.product_id,
                    p.name AS product_name,
                    p.category,
                    SUM(s.qty_sold) AS total_qty_sold,
                    ROUND(SUM(s.total_amount), 2) AS total_revenue
                FROM sales s
                INNER JOIN products p ON s.product_id = p.product_id
                GROUP BY p.product_id, p.name, p.category
                ORDER BY total_revenue DESC;
                """
            )
            return [dict(row) for row in cursor.fetchall()]
        finally:
            if conn:
                conn.close()

    def get_kpis(self):
        """Compute the 4 top KPI summary metrics directly from SQLite."""
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) AS total_products FROM products;")
            total_products = cursor.fetchone()["total_products"]

            cursor.execute(
                "SELECT COUNT(*) AS low_stock_count FROM products WHERE stock_qty < ?;",
                (self.LOW_STOCK_THRESHOLD,),
            )
            low_stock_count = cursor.fetchone()["low_stock_count"]

            cursor.execute(
                """
                SELECT
                    COALESCE(ROUND(SUM(total_amount), 2), 0) AS total_revenue,
                    COUNT(*) AS total_transactions
                FROM sales;
                """
            )
            sales_row = cursor.fetchone()

            return {
                "total_products": total_products,
                "low_stock_count": low_stock_count,
                "total_revenue": sales_row["total_revenue"],
                "total_transactions": sales_row["total_transactions"],
            }
        finally:
            if conn:
                conn.close()

    def export_sales_csv(self):
        """Generate a CSV string of all sales records using Python's csv module."""
        sales_rows = self.get_sales_history()
        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "Sale ID",
            "Product Name",
            "Category",
            "Unit Price (INR)",
            "Quantity Sold",
            "Total Amount (INR)",
            "Sale Date",
        ])

        for row in sales_rows:
            writer.writerow([
                row["sale_id"],
                row["product_name"],
                row["category"],
                f"{row['unit_price']:.2f}",
                row["qty_sold"],
                f"{row['total_amount']:.2f}",
                row["sale_date"],
            ])

        return output.getvalue()
