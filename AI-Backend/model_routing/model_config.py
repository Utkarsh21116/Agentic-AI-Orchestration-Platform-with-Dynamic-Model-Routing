# Gemini API models (free-tier compatible via Google AI Studio).
# Paid/Pro tier options: "gemini-4-hydrogen", "gemini-4-carbon"
MODEL_CONFIG = {
    "general_model": "gemini-3.5-flash-lite",
    "coding_model": "gemini-3.8-flash",
    "reasoning_model": "gemini-3.8-flash",
    "vision_model": "gemini-3.8-flash",
}

# Automatic fallback model if a primary model returns transient 503/rate-limit errors.
FALLBACK_MODELS = {
    "gemini-3.8-flash": "gemini-3.5-flash-lite",
    "gemini-3.5-flash-lite": "gemini-3.8-flash",
}

EMBEDDING_MODEL = "gemini-embedding-001"