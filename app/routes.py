from flask import Blueprint, current_app, jsonify, request

from . import services
from .models import Product
from .openapi import SPEC

api = Blueprint("api", __name__, url_prefix="/api")


def gateway():
    return current_app.extensions["payment_gateway"]


@api.get("/health")
def health():
    return jsonify(status="ok", gateway=gateway().name)


@api.get("/openapi.json")
def openapi():
    return jsonify(SPEC)


@api.get("/menu")
def menu():
    products = Product.query.order_by(Product.id).all()
    return jsonify(
        products=[product.to_dict() for product in products],
        pickup_times=services.PICKUP_TIMES,
        max_quantity=services.MAX_QUANTITY,
    )


@api.post("/orders")
def create_order():
    order = services.create_order(request.get_json())
    return jsonify(order.to_dict()), 201, {"Location": f"/api/orders/{order.id}"}


@api.get("/orders/<order_id>")
def get_order(order_id):
    return jsonify(services.get_order(order_id).to_dict())


@api.post("/orders/<order_id>/payment")
def create_payment(order_id):
    payment, created = services.start_payment(services.get_order(order_id), gateway())
    return jsonify(payment.to_dict()), 201 if created else 200


@api.get("/orders/<order_id>/payment")
def get_payment(order_id):
    order = services.get_order(order_id)
    if not order.payments:
        raise services.ApiError(404, "not_found", "Este pedido ainda não tem pagamento.")
    return jsonify(order.payments[-1].to_dict())


@api.post("/orders/<order_id>/payment/<any(approve, cancel, refund):action>")
def change_payment(order_id, action):
    order = services.get_order(order_id)
    services.change_payment(order, action, gateway())
    return jsonify(order.to_dict())
