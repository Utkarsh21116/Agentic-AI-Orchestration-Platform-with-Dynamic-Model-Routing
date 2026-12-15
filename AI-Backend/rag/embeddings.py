from langchain_google_genai import GoogleGenerativeAIEmbeddings

from model_routing.model_config import EMBEDDING_MODEL
from model_routing.model_manager import resolve_api_key


def get_embedding_model():
    """Return the Gemini API embedding model used for RAG."""
    return GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL,
        google_api_key=resolve_api_key(),
        output_dimensionality=768,
    )

