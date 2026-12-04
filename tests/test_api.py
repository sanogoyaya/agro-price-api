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
