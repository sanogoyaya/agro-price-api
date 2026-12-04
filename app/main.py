import hashlib
import json
import math
import os
import socket
from functools import lru_cache

from flask import Flask, jsonify, render_template, request, url_for
from werkzeug.exceptions import HTTPException

from app.data import PRODUCTS
from app.pricing import average_price, final_price

app = Flask(__name__)

# Computed once per process: the values never change while the app runs.
POD = socket.gethostname()
VERSION = os.getenv("APP_VERSION", "dev")
PRODUCT_NAMES = sorted(PRODUCTS)
# Prices are static demo data, so build each /prices payload (including the
# average) once at startup instead of on every request.
PRICE_PAYLOADS = {
    name: {
        "product": name,
        "unit": "FCFA/kg",
        "markets": markets,
        "average": average_price(list(markets.values())),
    }
    for name, markets in PRODUCTS.items()
}
STATIC_MAX_AGE = 60 * 60 * 24 * 365  # one year; safe because URLs change with content


@lru_cache(maxsize=None)
def _static_hash(filename):
    path = os.path.join(app.static_folder, filename)
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:12]


@app.template_global()
def static_url(filename):
    """URL of a static file with a content hash, e.g. /static/app.js?v=3f2a9c1b04de.

    The browser may keep the file for a year; a new deploy changes the hash and
    therefore the URL, so users never run stale JavaScript or CSS.
    """
    if app.debug:  # files change while developing: skip the hash cache
        return url_for("static", filename=filename)
    return url_for("static", filename=filename, v=_static_hash(filename))


@app.after_request
def cache_versioned_static(response):
    if request.path.startswith("/static/") and "v" in request.args and response.status_code == 200:
        response.cache_control.public = True
        response.cache_control.max_age = STATIC_MAX_AGE
        response.cache_control.immutable = True
        response.cache_control.no_cache = None
    return response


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
    # The page ships with all the data it needs to draw the board, so the browser
    # does not wait for /info, /products and /prices round trips before showing prices.
    initial = {"version": VERSION, "pod": POD, "products": PRODUCT_NAMES, "prices": PRICE_PAYLOADS}
    return render_template("index.html", initial=initial)


@app.get("/health")
def health():
    return jsonify(status="ok"), 200


@app.get("/info")
def info():
    # APP_VERSION is set by the Docker build (Member B); pod = which replica answered
    return jsonify(version=VERSION, pod=POD)


@app.get("/products")
def list_products():
    return jsonify(products=PRODUCT_NAMES)


@app.get("/prices/<product>")
def get_prices(product):
    payload = PRICE_PAYLOADS.get(product.lower())
    if payload is None:
        return jsonify(error=f"Unknown product: {product}"), 404
    return jsonify(payload)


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
