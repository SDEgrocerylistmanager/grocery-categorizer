from typing import Optional

from app.departments import BEVERAGES, HOUSEHOLD, OTHER
from app.keywords import food_department, generic_department, is_beverage, is_household
from app.llm_client import LlmUnavailable, OllamaClient
from app.usda_client import UsdaClient, UsdaUnavailable

MAX_CACHE = 5000


def _cached(cache: dict, text: str, lookup):
    """Answer of lookup(text), remembered. Exceptions pass through uncached."""
    if text not in cache:
        answer = lookup(text)
        if len(cache) >= MAX_CACHE:
            cache.clear()
        cache[text] = answer
        return answer
    return cache[text]


class Categorizer:
    def __init__(self, usda: Optional[UsdaClient] = None, llm: Optional[OllamaClient] = None):
        self.usda = usda
        self.llm = llm
        # name -> department (None = USDA had no match). Failures are not cached
        self._cache = {}
        self._llm_cache = {}

    def categorize(self, name: str):
        """Return (department, source) with source in keyword | usda | llm | default."""
        text = " ".join(name.lower().split())
        if is_household(text):
            return HOUSEHOLD, "keyword"
        if is_beverage(text):
            return BEVERAGES, "keyword"
        generic = generic_department(text)
        if generic:
            return generic, "keyword"
        if self.usda is not None:
            try:
                department = _cached(self._cache, text, self.usda.department_for)
                if department:
                    return department, "usda"
            except UsdaUnavailable:
                pass  # fall back to the local rules
        department = food_department(text)
        if department:
            return department, "keyword"
        if self.llm is not None:
            try:
                return _cached(self._llm_cache, text, self.llm.department_for), "llm"
            except LlmUnavailable:
                pass  # the model is optional
        return OTHER, "default"
