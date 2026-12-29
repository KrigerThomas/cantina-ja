"""Regras de negócio dos pedidos e dos pagamentos."""

from .models import Order, OrderItem, Payment, Product, db

PICKUP_TIMES = ["09:30", "12:00", "15:30", "18:30", "20:30"]
MAX_QUANTITY = 10

# Para cada ação: o status que o pagamento precisa ter e como o pedido fica depois.
TRANSITIONS = {
    "approve": ("pending", "paid"),
    "cancel": ("pending", "cancelled"),
    "refund": ("approved", "refunded"),
}


class ApiError(Exception):
    def __init__(self, status, code, message, fields=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.fields = fields or {}


def _is_int(value):
    # Em Python, True também é int. Aqui isso não pode valer como quantidade 1.
    return isinstance(value, int) and not isinstance(value, bool)


def validate_order(data):
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "Envie um objeto JSON.")

    errors = {}

    name = data.get("customer_name")
    name = name.strip() if isinstance(name, str) else ""
    if not 2 <= len(name) <= 80:
        errors["customer_name"] = "Informe um nome com 2 a 80 caracteres."

    pickup_time = data.get("pickup_time")
    if pickup_time not in PICKUP_TIMES:
        errors["pickup_time"] = "Escolha um dos horários disponíveis."

    items = data.get("items")
    quantities = {}
    if not isinstance(items, list) or not 1 <= len(items) <= 20:
        errors["items"] = "O pedido precisa ter de 1 a 20 itens."
    else:
        for item in items:
            product_id = item.get("product_id") if isinstance(item, dict) else None
            quantity = item.get("quantity") if isinstance(item, dict) else None
            if (
                not _is_int(product_id)
                or not _is_int(quantity)
                or not 1 <= quantity <= MAX_QUANTITY
                or product_id in quantities
            ):
                errors["items"] = (
                    f"Cada produto aparece uma vez, com quantidade de 1 a {MAX_QUANTITY}."
                )
                break
            quantities[product_id] = quantity

    if errors:
        raise ApiError(422, "validation_error", "Confira os dados do pedido.", errors)
    return name, pickup_time, quantities


def create_order(data):
    name, pickup_time, quantities = validate_order(data)

    products = Product.query.filter(Product.id.in_(quantities)).all()
    if len(products) != len(quantities):
        raise ApiError(
            422,
            "validation_error",
            "Confira os dados do pedido.",
            {"items": "Um dos produtos não existe mais no cardápio."},
        )

    # O total sai do preço do banco. O preço que o navegador mostra não é usado.
    order = Order(
        customer_name=name,
        pickup_time=pickup_time,
        total_cents=sum(p.price_cents * quantities[p.id] for p in products),
        items=[
            OrderItem(
                product_id=p.id,
                product_name=p.name,
                unit_price_cents=p.price_cents,
                quantity=quantities[p.id],
            )
            for p in products
        ],
    )
    db.session.add(order)
    db.session.commit()
    return order


def get_order(order_id):
    order = db.session.get(Order, order_id)
    if order is None:
        raise ApiError(404, "not_found", "Pedido não encontrado.")
    return order


def start_payment(order, gateway):
    """Cria o pagamento. Devolve (pagamento, criado_agora)."""
    if order.status != "awaiting_payment":
        raise ApiError(409, "invalid_state", "Este pedido não está aguardando pagamento.")

    # Se a pessoa clicar de novo, devolve o Pix que já existe em vez de gerar outro.
    current = order.payments[-1] if order.payments else None
    if current and current.status == "pending":
        return current, False

    result = gateway.create_payment(order.total_cents, order.id)
    payment = Payment(
        order_id=order.id,
        gateway=gateway.name,
        gateway_payment_id=result["id"],
        amount_cents=order.total_cents,
        status=result["status"],
        pix_code=result.get("pix_code"),
    )
    if payment.status == "approved":
        order.status = "paid"
    db.session.add(payment)
    db.session.commit()
    return payment, True


def change_payment(order, action, gateway):
    required_status, order_status = TRANSITIONS[action]
    payment = order.payments[-1] if order.payments else None

    # O staging não guarda estado e aceita qualquer ação, por isso a regra fica aqui.
    if payment is None or payment.status != required_status:
        raise ApiError(409, "invalid_state", "O pagamento não permite esta operação agora.")
    if payment.gateway != gateway.name:
        raise ApiError(409, "gateway_changed", "Este pagamento foi criado em outro gateway.")

    result = gateway.change_payment(payment.gateway_payment_id, action)
    payment.status = result["status"]
    order.status = order_status
    db.session.commit()
    return payment
