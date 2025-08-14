from flask import Blueprint
from .download import static_bp
from .upload import upload_bp
from .generate import generate_bp
from .chat import chat_bp
def register_blueprints(app):
    """
    Register all route blueprints with the main Flask app.
    """
    app.register_blueprint(upload_bp, url_prefix="/api/upload")
    app.register_blueprint(generate_bp, url_prefix="/api/generate")
    app.register_blueprint(chat_bp, url_prefix="/api/chat")
    app.register_blueprint(static_bp)
