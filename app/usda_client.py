"""Client for the USDA FoodData Central search API."""
import re
from collections import Counter
from typing import Optional

import httpx

from app.departments import OTHER, USDA_TO_DEPARTMENT


class UsdaUnavailable(Exception):
    """The API failed, timed out or the rate limit was reached."""


def _forms(word: str) -> set:
    # Foundation/SR Legacy descriptions are plural: "Apples, raw"
    forms = {word, word + "s", word + "es"}
    if word.endswith("y"):
        forms.add(word[:-1] + "ies")
    if word.endswith("f"):
        forms.add(word[:-1] + "ves")
    return forms


def _first_word(description: str) -> str:
    return re.split(r"[ ,]", description.lower())[0]


class UsdaClient:
    def __init__(self, api_key: str, http: httpx.Client, base_url: str):
        self.api_key = api_key
        self.http = http
        self.base_url = base_url.rstrip("/")

    def department_for(self, name: str) -> Optional[str]:
        """Department for a food name, or None if USDA has no usable match."""
        params = {
            "api_key": self.api_key,
            "query": name,
            "pageSize": 50,
            # Generic foods only: branded products are too noisy
            "dataType": "Foundation,SR Legacy",
        }
        for attempt in range(2):
            try:
                response = self.http.get(f"{self.base_url}/foods/search", params=params)
                response.raise_for_status()
                foods = response.json().get("foods", [])
                return self._vote(name, foods)
            except httpx.TransportError as exc:
                # Network error or timeout: retry once, then give up
                if attempt == 1:
                    raise UsdaUnavailable(str(exc)) from exc
            except (httpx.HTTPError, ValueError) as exc:
                raise UsdaUnavailable(str(exc)) from exc

    @staticmethod
    def _vote(name: str, foods: list) -> Optional[str]:
        words = name.lower().split()
        if not words:
            return None
        phrase = " ".join(words)

        def tokens(food):
            return set(re.split(r"[ ,()]+", food["description"].lower()))

        # Tiers, from the most to the least precise: description starts with the
        # phrase; description has every word of the phrase (any order); description
        # starts with the first word
        tiers = [
            [f for f in foods if len(words) > 1
             and f["description"].lower().startswith(phrase)],
            [f for f in foods if len(words) > 1
             and all(tokens(f) & _forms(w) for w in words)],
            [f for f in foods if _first_word(f["description"]) in _forms(words[0])],
        ]
        for candidates in tiers:
            votes = Counter()
            for food in candidates:
                department = USDA_TO_DEPARTMENT.get(food.get("foodCategory"), OTHER)
                if department != OTHER:
                    votes[department] += 1
            if votes:
                return votes.most_common(1)[0][0]
        return None
