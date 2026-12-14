"""BukuKeu Flask application factory.

ponytail: no slow-client timeout (old http.server Handler.timeout=30 dropped
with the stdlib server). Upgrade: gunicorn/CTV-style timeout if ever served
beyond local Termux dev use.
"""
from flask import Flask, jsonify

from .config import MAX_BYTES
from .routes import bp


def create_app():
    app = Flask(__name__)
    # Bound request size up front (413 JSON below); route still enforces MAX_BYTES on the PDF itself.
    app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES + 1024 * 1024
    app.register_blueprint(bp)

    @app.errorhandler(404)
    def not_found(_e):
        return jsonify(error="not found"), 404

    @app.errorhandler(413)
    def too_large(_e):
        return jsonify(error="File too large. Max 25MB"), 413

    return app
