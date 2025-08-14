from flask import Blueprint, request, jsonify
from app.services.rag_service import get_relevant_chunks, ask_question_with_context

chat_bp = Blueprint("chat", __name__)

@chat_bp.route("/", methods=["POST"])
def chat_with_whitepaper():
    """
    Answer a user question based on the uploaded whitepaper using RAG (Retrieval-Augmented Generation).
    """
    data = request.get_json()

    question = data.get("question")
    doc_path = data.get("doc_path")  # Path to uploaded or parsed whitepaper

    if not question or not doc_path:
        return jsonify({"error": "Missing 'question' or 'doc_path'"}), 400

    try:
        # Step 1: Retrieve relevant chunks from the whitepaper
        context_chunks = get_relevant_chunks(doc_path, question)

        # Step 2: Ask the LLM with context
        answer = ask_question_with_context(question, context_chunks)

        return jsonify({
            "question": question,
            "answer": answer,
            "context_used": context_chunks
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500
