import os
import socket

from flask import Flask, jsonify, render_template, request

from app.data import PRODUCTS
from app.pricing import average_price, final_price

app = Flask(__name__)


@app.get("/")
def home():
    # Web interface: the page calls the JSON endpoints below from the browser
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify(status="ok"), 200


@app.get("/info")
def info():
    # APP_VERSION is set by the Docker build (Member B); pod = which replica answered
    return jsonify(version=os.getenv("APP_VERSION", "dev"), pod=socket.gethostname())


@app.get("/products")
def list_products():
    return jsonify(products=sorted(PRODUCTS))


@app.get("/prices/<product>")
def get_prices(product):
    markets = PRODUCTS.get(product.lower())
    if markets is None:
        return jsonify(error=f"Unknown product: {product}"), 404
    return jsonify(
        product=product.lower(),
        unit="FCFA/kg",
        markets=markets,
        average=average_price(list(markets.values())),
    )


@app.post("/calculate")
def calculate():
    body = request.get_json(silent=True) or {}
    product = str(body.get("product", "")).lower()
    market = body.get("market")
    if product not in PRODUCTS or market not in PRODUCTS[product]:
        return jsonify(error="Unknown product or market"), 404
    try:
        total = final_price(
            PRODUCTS[product][market],
            float(body.get("quantity_kg", 0)),
            float(body.get("transport_cost", 0)),
            float(body.get("margin_percent", 0)),
        )
    except (TypeError, ValueError) as exc:
        return jsonify(error=str(exc)), 400
    return jsonify(product=product, market=market, total_fcfa=total)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
