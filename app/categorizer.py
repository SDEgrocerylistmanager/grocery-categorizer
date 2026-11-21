from typing import Optional

from app.departments import BEVERAGES, HOUSEHOLD, OTHER
from app.keywords import food_department, generic_department, is_beverage, is_household
from app.usda_client import UsdaClient, UsdaUnavailable

MAX_CACHE = 5000


class Categorizer:
    def __init__(self, usda: Optional[UsdaClient] = None):
        self.usda = usda
        # name -> department (None = USDA had no match). Failures are not cached
        self._cache = {}

    def categorize(self, name: str):
        """Return (department, source) with source in keyword | usda | default."""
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
                if text not in self._cache:
                    if len(self._cache) >= MAX_CACHE:
                        self._cache.clear()
                    self._cache[text] = self.usda.department_for(text)
                if self._cache[text]:
                    return self._cache[text], "usda"
            except UsdaUnavailable:
                pass  # fall back to the local rules
        department = food_department(text)
        if department:
            return department, "keyword"
        return OTHER, "default"
