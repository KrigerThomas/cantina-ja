"""Comunicação com o gateway de pagamento.

O resto da aplicação só conhece create_payment e change_payment, então dá para
trocar de gateway sem mexer nas regras do pedido.
"""

import uuid

import requests

STATUSES = {"pending", "approved", "declined", "failed", "cancelled", "refunded"}
ACTION_STATUS = {"approve": "approved", "cancel": "cancelled", "refund": "refunded"}


class GatewayError(Exception):
    pass


class LocalGateway:
    """Simulador que responde no mesmo formato, sem internet e sem conta."""

    name = "local"

    def create_payment(self, amount_cents, reference):
        payment_id = "local_" + uuid.uuid4().hex[:16]
        return {
            "id": payment_id,
            "status": "pending",
            "pix_code": f"PIX-SIMULADO-{payment_id}-{amount_cents}",
        }

    def change_payment(self, payment_id, action):
        return {"id": payment_id, "status": ACTION_STATUS[action]}


class JuntosSeFazGateway:
    """Ambiente de staging do Juntos Se Faz. Nenhuma operação movimenta dinheiro."""

    name = "juntosefaz"

    def __init__(self, api_url, token):
        if not token:
            raise RuntimeError("Defina JUNTOSEFAZ_TOKEN para usar este gateway.")
        if not api_url.startswith("https://"):
            raise RuntimeError("JUNTOSEFAZ_API_URL precisa usar https.")
        self.api_url = api_url.rstrip("/")
        self.token = token

    def create_payment(self, amount_cents, reference):
        body = {
            "amount": amount_cents / 100,
            "currency": "BRL",
            "method": "pix",
            "reference": reference,
        }
        return self._post("/payments", body)

    def change_payment(self, payment_id, action):
        data = self._post(f"/payments/{payment_id}/{action}", {})
        if data["status"] != ACTION_STATUS[action]:
            raise GatewayError("O gateway não confirmou a operação.")
        return data

    def _post(self, path, body):
        try:
            response = requests.post(
                self.api_url + path,
                json=body,
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=10,
                allow_redirects=False,
            )
            data = response.json()
        except (requests.RequestException, ValueError) as error:
            raise GatewayError("Não foi possível falar com o gateway.") from error

        if response.status_code not in (200, 201):
            raise GatewayError(f"O gateway respondeu com HTTP {response.status_code}.")
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("id"), str)
            or data.get("status") not in STATUSES
        ):
            raise GatewayError("O gateway respondeu em um formato inesperado.")
        return data


def build_gateway(config):
    name = config["PAYMENT_GATEWAY"]
    if name == "local":
        return LocalGateway()
    if name == "juntosefaz":
        return JuntosSeFazGateway(config["JUNTOSEFAZ_API_URL"], config["JUNTOSEFAZ_TOKEN"])
    raise RuntimeError(f"PAYMENT_GATEWAY desconhecido: {name}")
