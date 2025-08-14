import os
import faiss
import pickle
from app.services.llm_service import get_embedding, generate_chat_completion
from app.utils.parser import extract_text_from_file
from app.utils.chunker import chunk_text
import numpy as np
# Path to store FAISS index and metadata
VECTOR_DB_PATH = os.getenv("VECTOR_DB_PATH", "vector_store/")
INDEX_FILE = os.path.join(VECTOR_DB_PATH, "faiss.index")
METADATA_FILE = os.path.join(VECTOR_DB_PATH, "metadata.pkl")

# Ensure storage directory exists
os.makedirs(VECTOR_DB_PATH, exist_ok=True)

def index_document(doc_path):
    """
    Parse a document, chunk it, embed the chunks, and store in FAISS.
    """
    text = extract_text_from_file(doc_path)
    chunks = chunk_text(text)

    embeddings = [get_embedding(chunk) for chunk in chunks]

    dimension = len(embeddings[0])
    index = faiss.IndexFlatL2(dimension)
    index.add(np.array(embeddings).astype("float32"))

    # Save FAISS index
    faiss.write_index(index, INDEX_FILE)

    # Save corresponding text chunks
    with open(METADATA_FILE, "wb") as f:
        pickle.dump(chunks, f)

    return len(chunks)

def get_relevant_chunks(doc_path, query, k=5):
    """
    Load FAISS index, search for top-k relevant chunks to the query.
    """
    if not os.path.exists(INDEX_FILE) or not os.path.exists(METADATA_FILE):
        # Auto-index if not already done
        index_document(doc_path)

    index = faiss.read_index(INDEX_FILE)
    with open(METADATA_FILE, "rb") as f:
        chunks = pickle.load(f)

    query_vector = get_embedding(query)
    D, I = index.search(np.array([query_vector]).astype("float32"), k)

    results = [chunks[i] for i in I[0]]
    return results

def ask_question_with_context(question, context_chunks):
    """
    Feed the retrieved chunks and the user's question to GPT.
    """
    combined_context = "\n\n".join(context_chunks)
    system_instruction = (
        "You are an AI assistant helping users understand complex whitepapers. "
        "Answer based only on the provided context. If the answer is not in the context, say so clearly."
    )

    return generate_chat_completion(
        prompt=question,
        context=combined_context,
        system_instruction=system_instruction
    )
