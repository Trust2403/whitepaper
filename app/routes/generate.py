from flask import Blueprint, request, jsonify
from app.services.section_generator import generate_section, create_cover_page, create_toc
from app.services.merge_pdfs import merge_pdfs
import uuid
import os
from datetime import datetime

generate_bp = Blueprint("generate", __name__)

SECTION_LIST = [
    "Executive Summary",
    "Introduction",
    "Session Insights",
    "Recommendations",
    "Conclusion",
    "Annexes",
    "References"
]

@generate_bp.route("", methods=["POST"])
def generate_whitepaper():
    try:
        data = request.get_json()
        organization_name = data.get("organization_name", "AI Conference Org")
        base_prompt = data.get(
            "base_prompt",
            "This whitepaper summarizes key insights and recommendations from a recent industry conference on artificial intelligence and digital transformation."
        )

        chat_id = str(uuid.uuid4())[:8]
        output_folder = "generated_pdfs"
        os.makedirs(output_folder, exist_ok=True)

        # Cover and TOC
        date_today = datetime.now().strftime("%B %d, %Y")
        cover_path = create_cover_page(chat_id, "Conference White Paper", organization_name, date_today)
        toc_path = create_toc(chat_id, SECTION_LIST)

        # Sections
        section_paths = []
        for i, section in enumerate(SECTION_LIST, 1):
            section_pdf = generate_section(i, section, base_prompt, chat_id)
            section_paths.append(section_pdf)

        all_paths = [cover_path, toc_path] + section_paths
        final_path = os.path.join(output_folder, f"{chat_id}_whitepaper.pdf")
        merge_pdfs(all_paths, final_path)

        return jsonify({
            "message": "Whitepaper generated successfully.",
            "pdf_url": f"http://{request.host}/generated_pdfs/{os.path.basename(final_path)}"
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
