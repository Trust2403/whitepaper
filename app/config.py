import os
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

class Config:
    # Flask core settings
    SECRET_KEY = os.getenv("SECRET_KEY", "default-secret-key")
    DEBUG = os.getenv("DEBUG", "False").lower() == "true"

    # OpenAI settings
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY","")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4-turbo")

    # File upload settings
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "uploads/")
    ALLOWED_EXTENSIONS = {"pdf", "docx"}

    # Vector DB settings (optional, for Pinecone/Qdrant/etc.)
    VECTOR_DB_TYPE = os.getenv("VECTOR_DB_TYPE", "faiss")
    VECTOR_DB_PATH = os.getenv("VECTOR_DB_PATH", "vector_store/")

    # PDF output settings
    OUTPUT_FOLDER = os.getenv("OUTPUT_FOLDER", "generated_pdfs/")

    # Add more as needed (e.g., email, Stripe, logging level, etc.)
