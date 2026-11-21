import os
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Settings:
    # Without a key the service still works, using only the local keyword rules
    usda_api_key: Optional[str] = None
    usda_base_url: str = "https://api.nal.usda.gov/fdc/v1"
    usda_timeout: float = 5.0


def load_settings() -> Settings:
    return Settings(
        usda_api_key=os.environ.get("USDA_API_KEY") or None,
        usda_base_url=os.environ.get("USDA_BASE_URL", "https://api.nal.usda.gov/fdc/v1"),
        usda_timeout=float(os.environ.get("USDA_TIMEOUT", "5")),
    )
