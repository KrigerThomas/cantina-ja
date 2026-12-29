import logging
import os

from dotenv import load_dotenv
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from .gateways import GatewayError, build_gateway
from .models import db, seed_menu
from .routes import api
from .services import ApiError


def error_response(status, code, message, fields=None):
    return jsonify(error={"code": code, "message": message, "fields": fields or {}}), status


def create_app(config=None):
    load_dotenv()
    app = Flask(__name__, static_url_path="/static")
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///cantina.db"),
        PAYMENT_GATEWAY=os.getenv("PAYMENT_GATEWAY", "local"),
        JUNTOSEFAZ_API_URL=os.getenv(
            "JUNTOSEFAZ_API_URL", "https://www.juntosefaz.com.br/gateway/api/v1"
        ),
        JUNTOSEFAZ_TOKEN=os.getenv("JUNTOSEFAZ_TOKEN", ""),
        MAX_CONTENT_LENGTH=32 * 1024,
    )
    app.config.update(config or {})
    app.json.ensure_ascii = False
    app.logger.setLevel(logging.INFO)

    app.extensions["payment_gateway"] = build_gateway(app.config)
    db.init_app(app)
    app.register_blueprint(api)

    with app.app_context():
        db.create_all()
        seed_menu()

    @app.get("/")
    def index():
        return app.send_static_file("index.html")

    @app.get("/docs")
    def docs():
        return app.send_static_file("docs.html")

    @app.errorhandler(ApiError)
    def handle_api_error(error):
        return error_response(error.status, error.code, error.message, error.fields)

    @app.errorhandler(GatewayError)
    def handle_gateway_error(error):
        db.session.rollback()
        app.logger.warning("Falha no gateway: %s", error)
        return error_response(
            502, "gateway_error", "O pagamento está indisponível agora. Tente de novo."
        )

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        messages = {
            400: "O corpo da requisição não é um JSON válido.",
            404: "Endereço não encontrado.",
            405: "Método não permitido neste endereço.",
            413: "A requisição é grande demais.",
            415: "Envie os dados como application/json.",
        }
        message = messages.get(error.code, "Não foi possível atender a requisição.")
        return error_response(error.code, error.name.lower().replace(" ", "_"), message)

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; "
            "script-src 'self' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net"
        )
        return response

    return app
