# app/returns.py
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required
from app.db import get_db

bp = Blueprint("returns", __name__, url_prefix="/returns")

@bp.route("/")
@login_required
def list_returns():
    db = get_db()
    returns = db.execute("""
        SELECT returns.id, products.name AS product_name, returns.quantity, returns.date, returns.reason
        FROM returns
        JOIN products ON returns.product_id = products.id
        ORDER BY returns.date DESC
    """).fetchall()
    return render_template("returns.html", returns=returns)

@bp.route("/add", methods=["GET", "POST"])
@login_required
def add_return():
    db = get_db()
    if request.method == "POST":
        product_id = request.form["product_id"]
        quantity = int(request.form["quantity"])
        reason = request.form.get("reason", "")

        # 1. Insert return record
        db.execute("""
            INSERT INTO returns (product_id, quantity, reason)
            VALUES (?, ?, ?)
        """, (product_id, quantity, reason))

        # 2. Update stock (increase)
        db.execute("""
            UPDATE products SET stock = stock + ? WHERE id = ?
        """, (quantity, product_id))

        db.commit()
        flash("Return added and stock updated ✅", "success")
        return redirect(url_for("returns.list_returns"))

    products = db.execute("SELECT id, name FROM products ORDER BY name").fetchall()
    return render_template("add_return.html", products=products)
