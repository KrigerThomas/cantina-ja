import uuid
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def new_id():
    return str(uuid.uuid4())


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True)
    description = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(40), nullable=False)
    # Dinheiro sempre em centavos, para não ter erro de arredondamento.
    price_cents = db.Column(db.Integer, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "price_cents": self.price_cents,
        }


class Order(db.Model):
    __tablename__ = "orders"

    # UUID em vez de número sequencial: ninguém acha o pedido de outra pessoa
    # trocando o número na URL.
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    customer_name = db.Column(db.String(80), nullable=False)
    pickup_time = db.Column(db.String(5), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="awaiting_payment")
    total_cents = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now)

    items = db.relationship("OrderItem", cascade="all, delete-orphan")
    payments = db.relationship("Payment", order_by="Payment.created_at")

    def to_dict(self):
        payment = self.payments[-1] if self.payments else None
        return {
            "id": self.id,
            "customer_name": self.customer_name,
            "pickup_time": self.pickup_time,
            "status": self.status,
            "total_cents": self.total_cents,
            "created_at": self.created_at.isoformat() + "Z",
            "items": [item.to_dict() for item in self.items],
            "payment": payment.to_dict() if payment else None,
        }


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.ForeignKey("orders.id"), nullable=False, index=True)
    product_id = db.Column(db.ForeignKey("product.id"), nullable=False)
    # Nome e preço são copiados: se o cardápio mudar, o pedido antigo não muda.
    product_name = db.Column(db.String(80), nullable=False)
    unit_price_cents = db.Column(db.Integer, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)

    def to_dict(self):
        return {
            "product_id": self.product_id,
            "product_name": self.product_name,
            "unit_price_cents": self.unit_price_cents,
            "quantity": self.quantity,
        }


class Payment(db.Model):
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    order_id = db.Column(db.ForeignKey("orders.id"), nullable=False, index=True)
    gateway = db.Column(db.String(20), nullable=False)
    gateway_payment_id = db.Column(db.String(100), nullable=False)
    amount_cents = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False)
    pix_code = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=now)
    updated_at = db.Column(db.DateTime, nullable=False, default=now, onupdate=now)

    def to_dict(self):
        return {
            "id": self.id,
            "gateway": self.gateway,
            "gateway_payment_id": self.gateway_payment_id,
            "amount_cents": self.amount_cents,
            "status": self.status,
            "pix_code": self.pix_code,
            "created_at": self.created_at.isoformat() + "Z",
            "updated_at": self.updated_at.isoformat() + "Z",
        }


MENU = [
    ("Pão de queijo", "Porção com 5 unidades", "Salgados", 800),
    ("Coxinha de frango", "Frango com requeijão", "Salgados", 750),
    ("Misto quente", "Pão de forma, queijo e presunto", "Salgados", 900),
    ("Açaí 300 ml", "Com banana e granola", "Doces", 1450),
    ("Bolo de cenoura", "Fatia com cobertura de chocolate", "Doces", 700),
    ("Café coado", "Copo de 200 ml", "Bebidas", 450),
    ("Suco de laranja", "Copo de 300 ml, feito na hora", "Bebidas", 850),
    ("Água", "Garrafa de 500 ml", "Bebidas", 350),
]


def seed_menu():
    if Product.query.first() is None:
        for name, description, category, price in MENU:
            db.session.add(
                Product(name=name, description=description, category=category, price_cents=price)
            )
        db.session.commit()
