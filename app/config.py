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
    # CPU threads for the model; None = Ollama's choice (all the cores it sees)
    ollama_num_thread: Optional[int] = None


def _positive_int(value: Optional[str]) -> Optional[int]:
    """A positive whole number, or None for an empty or invalid value."""
    try:
        number = int(value or "")
    except ValueError:
        return None
    return number if number > 0 else None


def load_settings() -> Settings:
    return Settings(
        usda_api_key=os.environ.get("USDA_API_KEY") or None,
        usda_base_url=os.environ.get("USDA_BASE_URL", "https://api.nal.usda.gov/fdc/v1"),
        usda_timeout=float(os.environ.get("USDA_TIMEOUT", "3")),
        ollama_url=os.environ.get("OLLAMA_URL") or None,
        ollama_model=os.environ.get("OLLAMA_MODEL") or "llama3.2:3b",
        ollama_timeout=float(os.environ.get("OLLAMA_TIMEOUT", "20")),
        ollama_num_thread=_positive_int(os.environ.get("OLLAMA_NUM_THREAD")),
    )
