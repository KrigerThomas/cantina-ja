import pytest
import requests

from app import create_app
from app.gateways import GatewayError, JuntosSeFazGateway


def pay(client, order, action=""):
    url = f"/api/orders/{order['id']}/payment"
    return client.post(f"{url}/{action}" if action else url)


def test_payment_flow_until_refund(client, order):
    created = pay(client, order)
    assert created.status_code == 201
    assert created.get_json()["status"] == "pending"
    assert created.get_json()["amount_cents"] == order["total_cents"]

    assert pay(client, order, "approve").get_json()["status"] == "paid"
    assert pay(client, order, "refund").get_json()["status"] == "refunded"

    saved = client.get(f"/api/orders/{order['id']}").get_json()
    assert saved["payment"]["status"] == "refunded"


def test_second_click_does_not_create_another_payment(client, order):
    first = pay(client, order)
    second = pay(client, order)
    assert second.status_code == 200
    assert second.get_json()["id"] == first.get_json()["id"]


def test_invalid_transitions_return_409(client, order):
    assert pay(client, order, "approve").status_code == 409
    pay(client, order)
    assert pay(client, order, "refund").status_code == 409
    assert pay(client, order, "cancel").get_json()["status"] == "cancelled"
    assert pay(client, order, "approve").status_code == 409
    assert pay(client, order).status_code == 409


def test_payment_lookup(client, order):
    url = f"/api/orders/{order['id']}/payment"
    assert client.get(url).status_code == 404
    pay(client, order)
    assert client.get(url).get_json()["status"] == "pending"


def test_gateway_failure_keeps_order_open(app, client, order, monkeypatch):
    gateway = app.extensions["payment_gateway"]

    def fail(*args):
        raise GatewayError("fora do ar")

    monkeypatch.setattr(gateway, "create_payment", fail)
    response = pay(client, order)
    assert response.status_code == 502
    assert response.get_json()["error"]["code"] == "gateway_error"
    assert client.get(f"/api/orders/{order['id']}").get_json()["status"] == "awaiting_payment"

    monkeypatch.undo()
    assert pay(client, order).status_code == 201


def test_declined_payment_can_be_tried_again(app, client, order, monkeypatch):
    gateway = app.extensions["payment_gateway"]
    declined = {"id": "x", "status": "declined"}
    monkeypatch.setattr(gateway, "create_payment", lambda *args: declined)
    assert pay(client, order).get_json()["status"] == "declined"

    monkeypatch.undo()
    assert pay(client, order).get_json()["status"] == "pending"


# Gateway do Juntos Se Faz: as respostas abaixo seguem a documentação pública.


class FakeResponse:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self.data = data

    def json(self):
        if self.data is None:
            raise ValueError("não é JSON")
        return self.data


@pytest.fixture
def staging():
    return JuntosSeFazGateway("https://gateway.test/api/v1", "token-de-teste")


def test_staging_request_format(staging, monkeypatch):
    sent = {}

    def fake_post(url, **kwargs):
        sent.update(url=url, **kwargs)
        return FakeResponse(201, {"id": "payments_1", "status": "pending", "pix_code": "abc"})

    monkeypatch.setattr(requests, "post", fake_post)
    result = staging.create_payment(2050, "pedido-1")

    assert result["pix_code"] == "abc"
    assert sent["url"] == "https://gateway.test/api/v1/payments"
    assert sent["headers"]["Authorization"] == "Bearer token-de-teste"
    assert sent["json"] == {
        "amount": 20.5,
        "currency": "BRL",
        "method": "pix",
        "reference": "pedido-1",
    }


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(401, {"error": "token"}),
        FakeResponse(200, None),
        FakeResponse(200, []),
        FakeResponse(200, {"id": "1", "status": "inventado"}),
    ],
)
def test_staging_bad_responses_become_gateway_error(staging, monkeypatch, response):
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: response)
    with pytest.raises(GatewayError):
        staging.create_payment(100, "x")


def test_staging_timeout_becomes_gateway_error(staging, monkeypatch):
    def timeout(*args, **kwargs):
        raise requests.Timeout()

    monkeypatch.setattr(requests, "post", timeout)
    with pytest.raises(GatewayError):
        staging.create_payment(100, "x")


def test_staging_requires_token(tmp_path):
    with pytest.raises(RuntimeError):
        create_app(
            {
                "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/x.db",
                "PAYMENT_GATEWAY": "juntosefaz",
                "JUNTOSEFAZ_TOKEN": "",
            }
        )
