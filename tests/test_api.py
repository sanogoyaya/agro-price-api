import pytest

from app.main import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    return app.test_client()


def test_home_page(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Agro-Price" in r.data


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}


def test_prices_known_product(client):
    r = client.get("/prices/maize")
    assert r.status_code == 200
    assert r.get_json()["average"] == 300


def test_prices_unknown_product(client):
    assert client.get("/prices/gold").status_code == 404


def test_calculate(client):
    r = client.post("/calculate", json={"product": "maize", "market": "Douala", "quantity_kg": 10})
    assert r.status_code == 200
    assert r.get_json()["total_fcfa"] == 3500


def test_calculate_bad_quantity(client):
    r = client.post("/calculate", json={"product": "maize", "market": "Douala", "quantity_kg": 0})
    assert r.status_code == 400


def test_calculate_returns_pod(client):
    r = client.post("/calculate", json={"product": "maize", "market": "Douala", "quantity_kg": 1})
    assert r.get_json()["pod"]


@pytest.mark.parametrize(
    "body",
    [
        {"product": "maize", "market": "Douala", "quantity_kg": "inf"},
        {"product": "maize", "market": "Douala", "quantity_kg": "nan"},
        {"product": "maize", "market": "Douala", "quantity_kg": None},
        {"product": "maize", "market": "Douala", "quantity_kg": True},
        {"product": "maize", "market": "Douala", "quantity_kg": [1]},
        {"product": "maize", "market": "Douala", "quantity_kg": "abc"},
        {"product": "maize", "market": "Douala", "quantity_kg": 1e300, "transport_cost": 0,
         "margin_percent": 1e300},
        {"product": "maize", "market": ["Douala"], "quantity_kg": 1},
        {"product": ["maize"], "market": "Douala", "quantity_kg": 1},
        [1, 2],
        "maize",
    ],
)
def test_calculate_bad_input_is_400_json(client, body):
    r = client.post("/calculate", json=body)
    assert r.status_code == 400
    assert "error" in r.get_json()


def test_calculate_json_overflow_number(client):
    # 1e309 is valid JSON but parses to float('inf') in Python
    r = client.post(
        "/calculate",
        data='{"product": "maize", "market": "Douala", "quantity_kg": 1e309}',
        content_type="application/json",
    )
    assert r.status_code == 400


def test_calculate_numeric_strings_still_accepted(client):
    r = client.post("/calculate", json={"product": "Maize", "market": "Douala", "quantity_kg": "10"})
    assert r.status_code == 200
    assert r.get_json()["total_fcfa"] == 3500


def test_errors_are_json(client):
    r = client.get("/nope")
    assert r.status_code == 404 and "error" in r.get_json()
    r = client.get("/calculate")
    assert r.status_code == 405 and "error" in r.get_json()
    assert "POST" in r.headers["Allow"]


def test_home_embeds_initial_data(client):
    import json
    import re

    html = client.get("/").get_data(as_text=True)
    match = re.search(r'<script id="initial-data" type="application/json">(.*?)</script>', html, re.S)
    data = json.loads(match.group(1))
    assert data["products"] == sorted(data["prices"])
    assert data["prices"]["maize"] == client.get("/prices/maize").get_json()


def test_versioned_static_files_are_cached_long(client):
    import re

    html = client.get("/").get_data(as_text=True)
    url = re.search(r'src="(/static/app\.js\?v=[0-9a-f]{12})"', html).group(1)
    r = client.get(url)
    assert r.status_code == 200
    assert "immutable" in r.headers["Cache-Control"]
    assert "max-age=31536000" in r.headers["Cache-Control"]
    r.close()
    # unversioned URLs keep the safe default (always revalidate)
    r = client.get("/static/app.js")
    assert "immutable" not in (r.headers.get("Cache-Control") or "")
    r.close()


def test_prices_case_insensitive(client):
    assert client.get("/prices/MAIZE").get_json()["product"] == "maize"
