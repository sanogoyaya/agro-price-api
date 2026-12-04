import json
import math
import os
import socket

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from app.data import PRODUCTS
from app.pricing import average_price, final_price

app = Flask(__name__)
POD = socket.gethostname()


class BadInput(ValueError):
    """Client sent a value we cannot use; the message is safe to show to users."""


def _number(body, field, default=0.0):
    """Read a numeric field from the JSON body.

    Accepts JSON numbers and numeric strings; rejects booleans (True would
    silently become 1.0), null, NaN and infinity with a readable message.
    """
    raw = body.get(field, default)
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise BadInput(f"{field} must be a number")
    try:
        value = float(raw)
    except ValueError:
        raise BadInput(f"{field} must be a number") from None
    if not math.isfinite(value):
        raise BadInput(f"{field} must be a finite number")
    return value


@app.errorhandler(HTTPException)
def http_error(exc):
    # API clients (and the web page's fetch calls) always get JSON, never an HTML error page
    response = exc.get_response()  # keeps status and headers such as Allow on 405
    response.data = json.dumps({"error": exc.description})
    response.content_type = "application/json"
    return response


@app.errorhandler(Exception)
def unexpected_error(exc):
    app.logger.exception("Unhandled error on %s %s", request.method, request.path)
    return jsonify(error="Internal server error"), 500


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
    return jsonify(version=os.getenv("APP_VERSION", "dev"), pod=POD)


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
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="Request body must be a JSON object"), 400

    product = body.get("product")
    market = body.get("market")
    if not isinstance(product, str) or not isinstance(market, str):
        return jsonify(error="product and market must be strings"), 400
    product = product.lower()
    if product not in PRODUCTS or market not in PRODUCTS[product]:
        return jsonify(error="Unknown product or market"), 404

    try:
        total = final_price(
            PRODUCTS[product][market],
            _number(body, "quantity_kg"),
            _number(body, "transport_cost"),
            _number(body, "margin_percent"),
        )
    except ValueError as exc:  # BadInput or a business-rule violation from pricing
        return jsonify(error=str(exc)), 400
    # pod: the replica that actually did this calculation (not a separate /info call)
    return jsonify(product=product, market=market, total_fcfa=total, pod=POD)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=os.getenv("FLASK_DEBUG") == "1")
