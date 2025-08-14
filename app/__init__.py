import os
from flask import Flask, send_from_directory
from flask_cors import CORS
from .config import Config
from .routes import register_blueprints

def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    app.config.from_pyfile('config.py', silent=True)

    app.url_map.strict_slashes = False
    # Serve generated_pdfs as a static folder
    app.static_folder = None  # disable default static
    app.add_url_rule(
        '/generated_pdfs/<path:filename>',
        endpoint='static_whitepapers',
        view_func=send_from_directory,
        defaults={'directory': os.getenv("OUTPUT_FOLDER", "generated_pdfs")}
    )

    # ✅ CORS: Apply to all routes
    CORS(
        app,
        origins=[
            "https://preview--insight-genesis-frontend.lovable.app",
            "https://preview--creative-web-designs-craft.lovable.app",
            "https://preview--creative-web-designs-craft.lovable.app",
            "https://preview--whitepaper-wisper.lovable.app",
            "http://localhost:5173"
        ],
        methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
        supports_credentials=True  # optional for auth
    )

    register_blueprints(app)
    return app
