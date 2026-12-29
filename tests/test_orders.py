import pytest


def valid_body(**changes):
    body = {
        "customer_name": "Ana Souza",
        "pickup_time": "18:30",
        "items": [{"product_id": 1, "quantity": 2}],
    }
    return {**body, **changes}


def test_menu_has_products_and_pickup_times(client):
    data = client.get("/api/menu").get_json()
    assert len(data["products"]) == 8
    assert "18:30" in data["pickup_times"]


def test_total_uses_database_prices(client):
    body = valid_body(items=[{"product_id": 1, "quantity": 2, "price_cents": 1}])
    response = client.post("/api/orders", json=body)
    assert response.status_code == 201
    assert response.get_json()["total_cents"] == 1600


def test_order_can_be_read_after_creation(client, order):
    response = client.get(f"/api/orders/{order['id']}")
    assert response.status_code == 200
    assert response.get_json() == order


@pytest.mark.parametrize(
    "changes, field",
    [
        ({"customer_name": " "}, "customer_name"),
        ({"customer_name": 123}, "customer_name"),
        ({"pickup_time": "03:00"}, "pickup_time"),
        ({"pickup_time": ["18:30"]}, "pickup_time"),
        ({"items": []}, "items"),
        ({"items": ["x"]}, "items"),
        ({"items": [{"product_id": 1, "quantity": 0}]}, "items"),
        ({"items": [{"product_id": 1, "quantity": 11}]}, "items"),
        ({"items": [{"product_id": 1, "quantity": True}]}, "items"),
        ({"items": [{"product_id": 1, "quantity": 1}] * 2}, "items"),
        ({"items": [{"product_id": 999, "quantity": 1}]}, "items"),
    ],
)
def test_invalid_order_returns_422(client, changes, field):
    response = client.post("/api/orders", json=valid_body(**changes))
    assert response.status_code == 422
    assert field in response.get_json()["error"]["fields"]


def test_errors_are_always_json(client):
    headers = {"Content-Type": "application/json"}
    assert client.post("/api/orders", data="{", headers=headers).status_code == 400
    assert client.post("/api/orders", json=[1]).status_code == 400
    assert client.post("/api/orders", data="a=1").status_code == 415
    assert client.get("/api/orders").status_code == 405
    missing = client.get("/api/orders/nao-existe")
    assert missing.status_code == 404
    assert missing.get_json()["error"]["code"] == "not_found"


def test_spec_covers_every_api_route(app, client):
    spec_paths = set(client.get("/api/openapi.json").get_json()["paths"])
    routes = set()
    for rule in app.url_map.iter_rules():
        path = rule.rule.replace("<order_id>", "{order_id}")
        if not path.startswith("/api/") or path == "/api/openapi.json":
            continue
        if "<any" in path:
            base = path.split("<any")[0]
            routes |= {base + action for action in ("approve", "cancel", "refund")}
        else:
            routes.add(path)
    assert spec_paths == routes
