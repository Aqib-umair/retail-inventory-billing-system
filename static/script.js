/**
 * script.js
 * ---------
 * Vanilla JavaScript controller for the Retail Inventory & Billing dashboard.
 * Handles DOM manipulation, form validation, live billing calculations,
 * and REST API communication via fetch().
 */

// Global state for currently loaded products and editing row ID
let allProducts = [];
let editingProductId = null;
let toastTimer = null;

// Wait for the HTML document to finish loading before attaching listeners
document.addEventListener("DOMContentLoaded", () => {
    attachEventListeners();
    refreshAllData();
});

/**
 * Attach all static DOM event listeners.
 */
function attachEventListeners() {
    const addForm = document.getElementById("add-product-form");
    const searchInput = document.getElementById("search-input");
    const categoryFilter = document.getElementById("category-filter");
    const billingForm = document.getElementById("billing-form");
    const billProductSelect = document.getElementById("bill-product");
    const billQtyInput = document.getElementById("bill-qty");

    addForm.addEventListener("submit", handleAddProduct);
    searchInput.addEventListener("input", fetchFilteredProducts);
    categoryFilter.addEventListener("change", fetchFilteredProducts);
    billingForm.addEventListener("submit", handleGenerateBill);
    billProductSelect.addEventListener("change", updateLiveBillTotal);
    billQtyInput.addEventListener("input", updateLiveBillTotal);
}

/**
 * Fetch both dashboard summary data and the full product list.
 */
async function refreshAllData() {
    await Promise.all([fetchDashboardData(), fetchFilteredProducts(), fetchAllProductsForBilling()]);
}

/**
 * Format a number as Indian Rupees (INR).
 */
function formatINR(value) {
    const num = Number(value) || 0;
    return `\u20B9${num.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

/**
 * Escape special HTML characters to prevent XSS when building table rows.
 */
function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = String(text ?? "");
    return div.innerHTML;
}

/**
 * Show a temporary success or error banner notification.
 */
function showToast(message, type = "success") {
    const toast = document.getElementById("toast-banner");
    toast.textContent = message;
    toast.className = `toast ${type}`;

    if (toastTimer) {
        clearTimeout(toastTimer);
    }
    toastTimer = setTimeout(() => {
        toast.classList.add("hidden");
    }, 4500);
}

/**
 * Load KPIs, categories, low-stock alerts, sales history, and revenue breakdown.
 */
async function fetchDashboardData() {
    try {
        const response = await fetch("/api/dashboard");
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Failed to load dashboard.");
        }

        renderKPIs(data.kpis);
        renderCategoryFilter(data.categories);
        renderLowStockAlerts(data.low_stock);
        renderSalesHistory(data.sales_history);
        renderRevenueBreakdown(data.revenue_breakdown);
    } catch (err) {
        showToast(err.message, "error");
    }
}

/**
 * Fetch unfiltered products so the Billing dropdown always shows all in-stock items.
 */
async function fetchAllProductsForBilling() {
    try {
        const response = await fetch("/api/products");
        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || "Failed to load products for billing.");
        }
        allProducts = data.products || [];
        renderBillingDropdown(allProducts);
        updateLiveBillTotal();
    } catch (err) {
        showToast(err.message, "error");
    }
}

/**
 * Fetch products matching the current search text and category filter.
 */
async function fetchFilteredProducts() {
    const search = document.getElementById("search-input").value.trim();
    const category = document.getElementById("category-filter").value;

    const params = new URLSearchParams();
    if (search) params.append("search", search);
    if (category) params.append("category", category);

    try {
        const response = await fetch(`/api/products?${params.toString()}`);
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Failed to load inventory.");
        }

        renderInventoryTable(data.products || []);
    } catch (err) {
        showToast(err.message, "error");
    }
}

/**
 * Render the 4 KPI summary cards.
 */
function renderKPIs(kpis) {
    document.getElementById("kpi-total-products").textContent = kpis.total_products ?? 0;
    document.getElementById("kpi-low-stock").textContent = kpis.low_stock_count ?? 0;
    document.getElementById("kpi-total-revenue").textContent = formatINR(kpis.total_revenue);
    document.getElementById("kpi-total-transactions").textContent = kpis.total_transactions ?? 0;
}

/**
 * Populate the category filter dropdown while preserving the user's selection.
 */
function renderCategoryFilter(categories) {
    const select = document.getElementById("category-filter");
    const currentValue = select.value;

    select.innerHTML = '<option value="">All Categories</option>';
    (categories || []).forEach((cat) => {
        const option = document.createElement("option");
        option.value = cat;
        option.textContent = cat;
        select.appendChild(option);
    });

    if (categories.includes(currentValue)) {
        select.value = currentValue;
    }
}

/**
 * Render the Inventory table, supporting inline edit mode for one row at a time.
 */
function renderInventoryTable(products) {
    const tbody = document.getElementById("inventory-tbody");

    if (!products.length) {
        tbody.innerHTML = '<tr><td colspan="6" class="empty-state">No matching products found.</td></tr>';
        return;
    }

    tbody.innerHTML = products
        .map((product) => {
            const isEditing = editingProductId === product.product_id;

            let stockBadge = `<span class="badge badge-success">${product.stock_qty}</span>`;
            if (product.stock_qty === 0) {
                stockBadge = `<span class="badge badge-danger">Out (0)</span>`;
            } else if (product.stock_qty < 10) {
                stockBadge = `<span class="badge badge-warning">Low (${product.stock_qty})</span>`;
            }

            if (isEditing) {
                return `
                    <tr>
                        <td>#${product.product_id}</td>
                        <td>${escapeHtml(product.name)}</td>
                        <td>${escapeHtml(product.category)}</td>
                        <td>
                            <input type="number" class="inline-input" id="edit-price-${product.product_id}"
                                   value="${product.price}" min="0" step="0.01" aria-label="Edit price">
                        </td>
                        <td>
                            <input type="number" class="inline-input" id="edit-stock-${product.product_id}"
                                   value="${product.stock_qty}" min="0" step="1" aria-label="Edit stock">
                        </td>
                        <td>
                            <div class="action-buttons">
                                <button type="button" class="btn btn-sm btn-save" onclick="saveInlineEdit(${product.product_id})">Save</button>
                                <button type="button" class="btn btn-sm btn-cancel" onclick="cancelInlineEdit()">Cancel</button>
                            </div>
                        </td>
                    </tr>
                `;
            }

            return `
                <tr>
                    <td>#${product.product_id}</td>
                    <td><strong>${escapeHtml(product.name)}</strong></td>
                    <td>${escapeHtml(product.category)}</td>
                    <td>${formatINR(product.price)}</td>
                    <td>${stockBadge}</td>
                    <td>
                        <div class="action-buttons">
                            <button type="button" class="btn btn-sm btn-edit" onclick="startInlineEdit(${product.product_id})">Edit</button>
                            <button type="button" class="btn btn-sm btn-delete" onclick="handleDeleteProduct(${product.product_id}, '${escapeHtml(product.name).replace(/'/g, "\\'")}')">Delete</button>
                        </div>
                    </td>
                </tr>
            `;
        })
        .join("");
}

/**
 * Switch a product row into inline edit mode.
 */
function startInlineEdit(productId) {
    editingProductId = productId;
    fetchFilteredProducts();
}

/**
 * Exit inline edit mode without saving.
 */
function cancelInlineEdit() {
    editingProductId = null;
    fetchFilteredProducts();
}

/**
 * Validate and send PUT /api/products/<id> for inline edits.
 */
async function saveInlineEdit(productId) {
    const priceInput = document.getElementById(`edit-price-${productId}`);
    const stockInput = document.getElementById(`edit-stock-${productId}`);

    const price = parseFloat(priceInput.value);
    const stockQty = parseInt(stockInput.value, 10);

    if (Number.isNaN(price) || price < 0) {
        showToast("Please enter a valid non-negative price.", "error");
        return;
    }
    if (Number.isNaN(stockQty) || stockQty < 0) {
        showToast("Please enter a valid non-negative integer for stock.", "error");
        return;
    }

    try {
        const response = await fetch(`/api/products/${productId}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ price, stock_qty: stockQty }),
        });
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Failed to update product.");
        }

        editingProductId = null;
        showToast(data.message, "success");
        await refreshAllData();
    } catch (err) {
        showToast(err.message, "error");
    }
}

/**
 * Handle Add Product form submission (POST /api/products).
 */
async function handleAddProduct(event) {
    event.preventDefault();

    const name = document.getElementById("prod-name").value.trim();
    const category = document.getElementById("prod-category").value.trim();
    const priceRaw = document.getElementById("prod-price").value;
    const stockRaw = document.getElementById("prod-stock").value;

    const price = parseFloat(priceRaw);
    const stockQty = parseInt(stockRaw, 10);

    if (!name || !category) {
        showToast("Product name and category are required.", "error");
        return;
    }
    if (Number.isNaN(price) || price < 0) {
        showToast("Price must be 0 or greater.", "error");
        return;
    }
    if (Number.isNaN(stockQty) || stockQty < 0) {
        showToast("Stock quantity must be 0 or greater.", "error");
        return;
    }

    try {
        const response = await fetch("/api/products", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name, category, price, stock_qty: stockQty }),
        });
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Failed to add product.");
        }

        event.target.reset();
        showToast(data.message, "success");
        await refreshAllData();
    } catch (err) {
        showToast(err.message, "error");
    }
}

/**
 * Delete a product by ID (DELETE /api/products/<id>).
 */
async function handleDeleteProduct(productId, productName) {
    const confirmed = window.confirm(`Are you sure you want to delete "${productName}"?`);
    if (!confirmed) return;

    try {
        const response = await fetch(`/api/products/${productId}`, {
            method: "DELETE",
        });
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Failed to delete product.");
        }

        showToast(data.message, "success");
        await refreshAllData();
    } catch (err) {
        showToast(err.message, "error");
    }
}

/**
 * Populate the Billing dropdown with products that have stock_qty > 0.
 */
function renderBillingDropdown(products) {
    const select = document.getElementById("bill-product");
    const previousValue = select.value;

    select.innerHTML = '<option value="">-- Choose an in-stock product --</option>';

    const inStockProducts = products.filter((p) => p.stock_qty > 0);
    inStockProducts.forEach((product) => {
        const option = document.createElement("option");
        option.value = product.product_id;
        option.dataset.price = product.price;
        option.dataset.stock = product.stock_qty;
        option.textContent = `${product.name} (${formatINR(product.price)} | Stock: ${product.stock_qty})`;
        select.appendChild(option);
    });

    if (inStockProducts.some((p) => String(p.product_id) === previousValue)) {
        select.value = previousValue;
    }
}

/**
 * Live-calculate Total = price * qty in the Billing panel.
 */
function updateLiveBillTotal() {
    const select = document.getElementById("bill-product");
    const qtyInput = document.getElementById("bill-qty");
    const totalDisplay = document.getElementById("bill-live-total");

    const selectedOption = select.options[select.selectedIndex];
    const price = selectedOption && selectedOption.dataset.price ? parseFloat(selectedOption.dataset.price) : 0;
    const qty = parseInt(qtyInput.value, 10);

    if (!price || Number.isNaN(qty) || qty <= 0) {
        totalDisplay.textContent = formatINR(0);
        return;
    }

    totalDisplay.textContent = formatINR(price * qty);
}

/**
 * Handle Billing form submission (POST /api/sales) and render receipt.
 */
async function handleGenerateBill(event) {
    event.preventDefault();

    const productId = document.getElementById("bill-product").value;
    const qtySold = parseInt(document.getElementById("bill-qty").value, 10);

    if (!productId) {
        showToast("Please select a product to bill.", "error");
        return;
    }
    if (Number.isNaN(qtySold) || qtySold <= 0) {
        showToast("Quantity must be at least 1.", "error");
        return;
    }

    try {
        const response = await fetch("/api/sales", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ product_id: Number(productId), qty_sold: qtySold }),
        });
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Failed to generate bill.");
        }

        renderReceipt(data.receipt);
        showToast(data.message, "success");
        document.getElementById("bill-qty").value = 1;
        await refreshAllData();
    } catch (err) {
        showToast(err.message, "error");
    }
}

/**
 * Display the on-screen Bill Receipt summary card.
 */
function renderReceipt(receipt) {
    const card = document.getElementById("receipt-card");
    document.getElementById("receipt-id").textContent = `Bill #${receipt.sale_id}`;
    document.getElementById("receipt-product").textContent = receipt.product_name;
    document.getElementById("receipt-qty").textContent = receipt.qty_sold;
    document.getElementById("receipt-unit-price").textContent = formatINR(receipt.unit_price);
    document.getElementById("receipt-date").textContent = receipt.sale_date;
    document.getElementById("receipt-total").textContent = formatINR(receipt.total_amount);
    card.classList.remove("hidden");
}

/**
 * Render the Low-Stock Alert panel with red/amber badges.
 */
function renderLowStockAlerts(lowStockItems) {
    const list = document.getElementById("low-stock-list");

    if (!lowStockItems || !lowStockItems.length) {
        list.innerHTML = '<li class="empty-state">All products are sufficiently stocked (10+ units).</li>';
        return;
    }

    list.innerHTML = lowStockItems
        .map((item) => {
            const isCritical = item.stock_qty <= 3;
            const badgeClass = isCritical ? "badge-danger" : "badge-warning";
            const badgeLabel = item.stock_qty === 0 ? "Out of Stock" : `${item.stock_qty} left`;

            return `
                <li class="alert-item ${isCritical ? "critical" : ""}">
                    <div class="alert-item-info">
                        <strong>${escapeHtml(item.name)}</strong>
                        <span>${escapeHtml(item.category)} &middot; ID #${item.product_id}</span>
                    </div>
                    <span class="badge ${badgeClass}">${badgeLabel}</span>
                </li>
            `;
        })
        .join("");
}

/**
 * Render the Sales History table (INNER JOIN data).
 */
function renderSalesHistory(sales) {
    const tbody = document.getElementById("sales-tbody");

    if (!sales || !sales.length) {
        tbody.innerHTML = '<tr><td colspan="6" class="empty-state">No sales recorded yet.</td></tr>';
        return;
    }

    tbody.innerHTML = sales
        .map(
            (sale) => `
            <tr>
                <td>#${sale.sale_id}</td>
                <td><strong>${escapeHtml(sale.product_name)}</strong></td>
                <td>${escapeHtml(sale.category)}</td>
                <td>${sale.qty_sold}</td>
                <td>${formatINR(sale.total_amount)}</td>
                <td>${escapeHtml(sale.sale_date)}</td>
            </tr>
        `
        )
        .join("");
}

/**
 * Render the Product-Wise Revenue Breakdown table (GROUP BY data).
 */
function renderRevenueBreakdown(rows) {
    const tbody = document.getElementById("revenue-tbody");

    if (!rows || !rows.length) {
        tbody.innerHTML = '<tr><td colspan="4" class="empty-state">No revenue data available yet.</td></tr>';
        return;
    }

    tbody.innerHTML = rows
        .map(
            (row) => `
            <tr>
                <td><strong>${escapeHtml(row.product_name)}</strong></td>
                <td>${escapeHtml(row.category)}</td>
                <td>${row.total_qty_sold}</td>
                <td><strong>${formatINR(row.total_revenue)}</strong></td>
            </tr>
        `
        )
        .join("");
}
