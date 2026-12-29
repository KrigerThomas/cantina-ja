import pytest

from app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/test.db",
            "PAYMENT_GATEWAY": "local",
        }
    )


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def order(client):
    body = {
        "customer_name": "Ana Souza",
        "pickup_time": "18:30",
        "items": [{"product_id": 1, "quantity": 2}, {"product_id": 6, "quantity": 1}],
    }
    return client.post("/api/orders", json=body).get_json()
