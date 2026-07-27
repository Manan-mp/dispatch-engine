"""
API-level tests for main.py, using FastAPI's TestClient.
Run: pytest test_api.py -v
"""
from fastapi.testclient import TestClient

from main import app, engine

client = TestClient(app)


def setup_function():
    # each test gets a clean engine so orders/riders don't leak across tests
    engine._riders.clear()
    engine._orders.clear()


def test_register_and_list_rider():
    r = client.post("/riders", json={"lat": 28.45, "lon": 77.02})
    assert r.status_code == 200
    rider_id = r.json()["rider_id"]

    r = client.get("/riders")
    assert r.status_code == 200
    ids = [rider["id"] for rider in r.json()]
    assert rider_id in ids


def test_order_assigned_to_nearest_rider():
    near = client.post("/riders", json={"lat": 28.45, "lon": 77.02}).json()["rider_id"]
    client.post("/riders", json={"lat": 29.00, "lon": 78.00})  # far rider

    r = client.post("/orders", json={"pickup_lat": 28.451, "pickup_lon": 77.021})
    assert r.status_code == 200
    assert r.json()["assigned_rider"] == near


def test_order_with_no_riders_returns_503():
    r = client.post("/orders", json={"pickup_lat": 28.45, "pickup_lon": 77.02})
    assert r.status_code == 503


def test_complete_order_frees_rider():
    rider_id = client.post("/riders", json={"lat": 28.45, "lon": 77.02}).json()["rider_id"]
    order = client.post("/orders", json={"pickup_lat": 28.45, "pickup_lon": 77.02}).json()

    r = client.post(f"/orders/{order['id']}/complete")
    assert r.status_code == 200
    assert r.json()["status"] == "completed"

    riders = client.get("/riders").json()
    rider = next(r for r in riders if r["id"] == rider_id)
    assert rider["available"] is True


def test_invalid_latitude_returns_422():
    r = client.post("/riders", json={"lat": 999, "lon": 77.02})
    assert r.status_code == 422
