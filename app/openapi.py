"""Contrato da API, mostrado no Swagger UI em /docs."""

ORDER_ID = "3f0c6c1e-6d6b-4d0c-9a57-0d7a4a0d6f11"

PAYMENT_EXAMPLE = {
    "id": "8b7f0c52-1f0e-4a43-8f0e-6f3b7a1f7c22",
    "gateway": "local",
    "gateway_payment_id": "local_0123456789abcdef",
    "amount_cents": 2050,
    "status": "pending",
    "pix_code": "PIX-SIMULADO-local_0123456789abcdef-2050",
    "created_at": "2026-12-29T18:00:00Z",
    "updated_at": "2026-12-29T18:00:00Z",
}

ORDER_EXAMPLE = {
    "id": ORDER_ID,
    "customer_name": "Ana Souza",
    "pickup_time": "18:30",
    "status": "awaiting_payment",
    "total_cents": 2050,
    "created_at": "2026-12-29T18:00:00Z",
    "items": [
        {"product_id": 1, "product_name": "Pão de queijo", "unit_price_cents": 800, "quantity": 2},
        {"product_id": 6, "product_name": "Café coado", "unit_price_cents": 450, "quantity": 1},
    ],
    "payment": None,
}


def ref(name):
    return {"$ref": f"#/components/schemas/{name}"}


def reply(description, schema, example=None):
    content = {"schema": ref(schema)}
    if example is not None:
        content["example"] = example
    return {"description": description, "content": {"application/json": content}}


def error(description, code, message, fields=None):
    body = {"error": {"code": code, "message": message, "fields": fields or {}}}
    return reply(description, "Error", body)


NOT_FOUND = error("Pedido não encontrado", "not_found", "Pedido não encontrado.")
INVALID_STATE = error(
    "O estado atual não permite a operação",
    "invalid_state",
    "O pagamento não permite esta operação agora.",
)
GATEWAY_DOWN = error(
    "Falha no gateway",
    "gateway_error",
    "O pagamento está indisponível agora. Tente de novo.",
)
ORDER_PARAM = {
    "name": "order_id",
    "in": "path",
    "required": True,
    "schema": {"type": "string"},
    "example": ORDER_ID,
}


def payment_action(summary, order_status, payment_status):
    example = {
        **ORDER_EXAMPLE,
        "status": order_status,
        "payment": {**PAYMENT_EXAMPLE, "status": payment_status},
    }
    return {
        "post": {
            "tags": ["Pagamentos"],
            "summary": summary,
            "parameters": [ORDER_PARAM],
            "responses": {
                "200": reply("Pedido atualizado", "Order", example),
                "404": NOT_FOUND,
                "409": INVALID_STATE,
                "502": GATEWAY_DOWN,
            },
        }
    }


def obj(properties, optional=()):
    return {
        "type": "object",
        "required": [name for name in properties if name not in optional],
        "properties": properties,
    }


STRING = {"type": "string"}
INTEGER = {"type": "integer"}
DATE = {"type": "string", "format": "date-time"}

SPEC = {
    "openapi": "3.0.3",
    "info": {
        "title": "Cantina Já API",
        "version": "1.0.0",
        "description": (
            "Pedidos antecipados em uma cantina, com pagamento por Pix em ambiente de testes. "
            "Os valores são em centavos e nenhum pagamento é real."
        ),
    },
    "paths": {
        "/api/health": {
            "get": {
                "tags": ["Sistema"],
                "summary": "Verifica se a API está no ar",
                "responses": {
                    "200": reply("API no ar", "Health", {"status": "ok", "gateway": "local"})
                },
            }
        },
        "/api/menu": {
            "get": {
                "tags": ["Cardápio"],
                "summary": "Lista os produtos e os horários de retirada",
                "responses": {"200": reply("Cardápio", "Menu")},
            }
        },
        "/api/orders": {
            "post": {
                "tags": ["Pedidos"],
                "summary": "Cria um pedido",
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": ref("NewOrder"),
                            "example": {
                                "customer_name": "Ana Souza",
                                "pickup_time": "18:30",
                                "items": [
                                    {"product_id": 1, "quantity": 2},
                                    {"product_id": 6, "quantity": 1},
                                ],
                            },
                        }
                    },
                },
                "responses": {
                    "201": reply("Pedido criado", "Order", ORDER_EXAMPLE),
                    "400": error(
                        "JSON inválido",
                        "bad_request",
                        "O corpo da requisição não é um JSON válido.",
                    ),
                    "415": error(
                        "Content-Type diferente de application/json",
                        "unsupported_media_type",
                        "Envie os dados como application/json.",
                    ),
                    "422": error(
                        "Dados inválidos",
                        "validation_error",
                        "Confira os dados do pedido.",
                        {"customer_name": "Informe um nome com 2 a 80 caracteres."},
                    ),
                },
            }
        },
        "/api/orders/{order_id}": {
            "get": {
                "tags": ["Pedidos"],
                "summary": "Consulta um pedido",
                "parameters": [ORDER_PARAM],
                "responses": {"200": reply("Pedido", "Order", ORDER_EXAMPLE), "404": NOT_FOUND},
            }
        },
        "/api/orders/{order_id}/payment": {
            "post": {
                "tags": ["Pagamentos"],
                "summary": "Gera o Pix do pedido",
                "parameters": [ORDER_PARAM],
                "responses": {
                    "200": reply("Já havia um Pix pendente", "Payment", PAYMENT_EXAMPLE),
                    "201": reply("Pix criado", "Payment", PAYMENT_EXAMPLE),
                    "404": NOT_FOUND,
                    "409": INVALID_STATE,
                    "502": GATEWAY_DOWN,
                },
            },
            "get": {
                "tags": ["Pagamentos"],
                "summary": "Consulta o pagamento mais recente do pedido",
                "parameters": [ORDER_PARAM],
                "responses": {
                    "200": reply("Pagamento", "Payment", PAYMENT_EXAMPLE),
                    "404": NOT_FOUND,
                },
            },
        },
        "/api/orders/{order_id}/payment/approve": payment_action(
            "Simula a aprovação do Pix", "paid", "approved"
        ),
        "/api/orders/{order_id}/payment/cancel": payment_action(
            "Cancela um pagamento pendente e o pedido", "cancelled", "cancelled"
        ),
        "/api/orders/{order_id}/payment/refund": payment_action(
            "Estorna um pagamento aprovado", "refunded", "refunded"
        ),
    },
    "components": {
        "schemas": {
            "Health": obj({"status": STRING, "gateway": STRING}),
            "Product": obj(
                {
                    "id": INTEGER,
                    "name": STRING,
                    "description": STRING,
                    "category": STRING,
                    "price_cents": INTEGER,
                }
            ),
            "Menu": obj(
                {
                    "products": {"type": "array", "items": ref("Product")},
                    "pickup_times": {"type": "array", "items": STRING},
                    "max_quantity": INTEGER,
                }
            ),
            "NewOrder": obj(
                {
                    "customer_name": {"type": "string", "minLength": 2, "maxLength": 80},
                    "pickup_time": STRING,
                    "items": {
                        "type": "array",
                        "minItems": 1,
                        "maxItems": 20,
                        "items": obj(
                            {
                                "product_id": INTEGER,
                                "quantity": {"type": "integer", "minimum": 1, "maximum": 10},
                            }
                        ),
                    },
                }
            ),
            "OrderItem": obj(
                {
                    "product_id": INTEGER,
                    "product_name": STRING,
                    "unit_price_cents": INTEGER,
                    "quantity": INTEGER,
                }
            ),
            "Payment": obj(
                {
                    "id": STRING,
                    "gateway": STRING,
                    "gateway_payment_id": STRING,
                    "amount_cents": INTEGER,
                    "status": {
                        "type": "string",
                        "enum": [
                            "pending",
                            "approved",
                            "declined",
                            "failed",
                            "cancelled",
                            "refunded",
                        ],
                    },
                    "pix_code": {"type": "string", "nullable": True},
                    "created_at": DATE,
                    "updated_at": DATE,
                }
            ),
            "Order": obj(
                {
                    "id": STRING,
                    "customer_name": STRING,
                    "pickup_time": STRING,
                    "status": {
                        "type": "string",
                        "enum": ["awaiting_payment", "paid", "cancelled", "refunded"],
                    },
                    "total_cents": INTEGER,
                    "created_at": DATE,
                    "items": {"type": "array", "items": ref("OrderItem")},
                    "payment": {"nullable": True, "allOf": [ref("Payment")]},
                }
            ),
            "Error": obj(
                {
                    "error": obj(
                        {
                            "code": STRING,
                            "message": STRING,
                            "fields": {"type": "object", "additionalProperties": STRING},
                        }
                    )
                }
            ),
        }
    },
}
