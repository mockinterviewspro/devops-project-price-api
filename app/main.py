"""price-api: a tiny, stateless web service used to practise a full delivery pipeline.

GET /api/price?amount=200&coupon=SAVE10
    -> {"amount": 200.0, "coupon": "SAVE10", "discount": 20.0, "total": 180.0}
GET /healthz   liveness: the process is up
GET /readyz    readiness: the app can serve traffic
GET /version   which build is running (the Git commit SHA baked into the image)
"""
import os

from flask import Flask, jsonify, request

# Coupon code -> percent off. Kept in code on purpose: the app stays stateless,
# so any replica can answer any request.
COUPONS = {"SAVE10": 10, "SAVE25": 25}
MAX_AMOUNT = 1_000_000


def final_price(amount: float, coupon: str | None = None) -> dict:
    """Apply a coupon to an amount. Raises ValueError for bad input."""
    if amount <= 0 or amount > MAX_AMOUNT:
        raise ValueError("amount out of range")
    code = (coupon or "").strip().upper()
    if code and code not in COUPONS:
        raise ValueError("unknown coupon")
    discount = round(amount * COUPONS.get(code, 0) / 100, 2)
    return {"amount": amount, "coupon": code or None, "discount": discount,
            "total": round(amount - discount, 2)}


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/api/price")
    def price():
        try:
            amount = float(request.args.get("amount", ""))
        except ValueError:
            return jsonify(error="amount must be a number"), 400
        try:
            return jsonify(final_price(amount, request.args.get("coupon")))
        except ValueError as err:
            return jsonify(error=str(err)), 400

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok")

    @app.get("/readyz")
    def readyz():
        return jsonify(status="ready")

    @app.get("/version")
    def version():
        return jsonify(version=os.environ.get("APP_VERSION", "dev"))

    return app


app = create_app()

if __name__ == "__main__":  # local run without gunicorn: python -m app.main
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
