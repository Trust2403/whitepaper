from flask import Blueprint, send_from_directory, abort
import os
from werkzeug.utils import secure_filename

static_bp = Blueprint("static_files", __name__)

@static_bp.route("/generated_pdfs/<filename>", methods=["GET"])
def serve_generated_pdf(filename):
    """
    Serve PDF files from the correct absolute path.
    """
    safe_filename = secure_filename(filename)

    # Use the absolute path to the generated_pdfs directory
    project_root = os.path.dirname(os.path.abspath(__file__))  # points to /app/routes/
    base_dir = os.path.abspath(os.path.join(project_root, "../../generated_pdfs"))

    try:
        return send_from_directory(directory=base_dir, path=safe_filename)
    except FileNotFoundError:
        print("404 - Not found:", os.path.join(base_dir, safe_filename))
        abort(404, description="File not found")
