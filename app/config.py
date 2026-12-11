import os
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Settings:
    # Without a key the service still works, using only the local keyword rules
    usda_api_key: Optional[str] = None
    usda_base_url: str = "https://api.nal.usda.gov/fdc/v1"
    usda_timeout: float = 3.0
    # Optional local model (Ollama): without a URL it is never called
    ollama_url: Optional[str] = None
    ollama_model: str = "llama3.2:3b"
    # Long enough to load the model: if we give up, Ollama cancels the loading
    ollama_timeout: float = 20.0


def load_settings() -> Settings:
    return Settings(
        usda_api_key=os.environ.get("USDA_API_KEY") or None,
        usda_base_url=os.environ.get("USDA_BASE_URL", "https://api.nal.usda.gov/fdc/v1"),
        usda_timeout=float(os.environ.get("USDA_TIMEOUT", "3")),
        ollama_url=os.environ.get("OLLAMA_URL") or None,
        ollama_model=os.environ.get("OLLAMA_MODEL") or "llama3.2:3b",
        ollama_timeout=float(os.environ.get("OLLAMA_TIMEOUT", "20")),
    )
