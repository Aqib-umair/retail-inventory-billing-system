"""
app.py
------
Minimal Flask web server and REST API for the Retail Inventory & Billing Management System.
Handles HTTP requests, delegates database/business logic to InventoryManager,
and returns clean JSON responses.
"""

import os
import tempfile
from flask import Flask, Response, jsonify, render_template, request
from inventory_manager import InventoryManager

# Initialize Flask app
app = Flask(__name__)

# Store SQLite database file in app directory locally, or /tmp on read-only serverless hosts (e.g. Vercel)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if os.environ.get("VERCEL") or not os.access(BASE_DIR, os.W_OK):
    DB_PATH = os.path.join(tempfile.gettempdir(), "inventory.db")
else:
    DB_PATH = os.path.join(BASE_DIR, "inventory.db")

# Create a single InventoryManager instance and initialize tables + sample data
manager = InventoryManager(DB_PATH)
manager.init_db()


@app.route("/", methods=["GET"])
def index():
    """Serve the single-page HTML5 dashboard."""
    return render_template("index.html")


@app.route("/api/dashboard", methods=["GET"])
def get_dashboard_data():
    """
    Return KPI summary cards, categories, low-stock alerts,
    sales history, and product-wise revenue breakdown in one response.
    """
    try:
        data = {
            "kpis": manager.get_kpis(),
            "categories": manager.get_categories(),
            "low_stock": manager.get_low_stock_products(),
            "sales_history": manager.get_sales_history(),
            "revenue_breakdown": manager.get_product_revenue_breakdown(),
        }
        return jsonify(data), 200
    except Exception as err:
        return jsonify({"error": f"Failed to load dashboard data: {err}"}), 500


@app.route("/api/products", methods=["GET"])
def list_products():
    """Fetch all products, with optional ?search= and ?category= query filters."""
    try:
        search = request.args.get("search", "")
        category = request.args.get("category", "")
        products = manager.get_all_products(search=search, category=category)
        return jsonify({"products": products}), 200
    except Exception as err:
        return jsonify({"error": f"Failed to fetch products: {err}"}), 500


@app.route("/api/products", methods=["POST"])
def create_product():
    """Add a new product to the inventory from JSON request body."""
    try:
        payload = request.get_json(silent=True) or {}
        new_product = manager.add_product(
            name=payload.get("name"),
            category=payload.get("category"),
            price=payload.get("price"),
            stock_qty=payload.get("stock_qty"),
        )
        return jsonify({
            "message": f"Product '{new_product['name']}' added successfully.",
            "product": new_product,
        }), 201
    except ValueError as err:
        return jsonify({"error": str(err)}), 400
    except Exception as err:
        return jsonify({"error": f"Unexpected server error: {err}"}), 500


@app.route("/api/products/<int:product_id>", methods=["PUT"])
def edit_product(product_id):
    """Update price and/or stock quantity for a specific product."""
    try:
        payload = request.get_json(silent=True) or {}
        updated = manager.update_product(
            product_id=product_id,
            price=payload.get("price"),
            stock_qty=payload.get("stock_qty"),
        )
        return jsonify({
            "message": f"Updated '{updated['name']}' successfully.",
            "product": updated,
        }), 200
    except ValueError as err:
        return jsonify({"error": str(err)}), 400
    except Exception as err:
        return jsonify({"error": f"Unexpected server error: {err}"}), 500


@app.route("/api/products/<int:product_id>", methods=["DELETE"])
def remove_product(product_id):
    """Delete a product if it has no linked sales records."""
    try:
        manager.delete_product(product_id)
        return jsonify({"message": "Product deleted successfully."}), 200
    except ValueError as err:
        return jsonify({"error": str(err)}), 400
    except Exception as err:
        return jsonify({"error": f"Unexpected server error: {err}"}), 500


@app.route("/api/sales", methods=["POST"])
def generate_bill():
    """Process a checkout/sale and return the generated bill receipt."""
    try:
        payload = request.get_json(silent=True) or {}
        receipt = manager.create_sale(
            product_id=payload.get("product_id"),
            qty_sold=payload.get("qty_sold"),
        )
        return jsonify({
            "message": f"Bill #{receipt['sale_id']} generated successfully.",
            "receipt": receipt,
        }), 201
    except ValueError as err:
        return jsonify({"error": str(err)}), 400
    except Exception as err:
        return jsonify({"error": f"Unexpected server error: {err}"}), 500


@app.route("/api/reports/export", methods=["GET"])
def export_sales_csv():
    """Download all sales records as a CSV file named daily_sales_report.csv."""
    try:
        csv_content = manager.export_sales_csv()
        return Response(
            csv_content,
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=daily_sales_report.csv"},
        )
    except Exception as err:
        return jsonify({"error": f"Failed to export CSV: {err}"}), 500


if __name__ == "__main__":
    # Start local development server on http://127.0.0.1:5000
    app.run(debug=True, host="127.0.0.1", port=5000)
