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


def _singular_forms(word: str) -> set:
    # Some descriptions are singular ("Mollusks, mussel, blue, raw"). Used only
    # when the word as written matches nothing: "Almond milk" must not count
    # for "almonds", which USDA has as "Nuts, almonds".
    if word.endswith("ies"):
        return {word[:-3] + "y"}
    if word.endswith("es"):
        return {word[:-1], word[:-2]}
    if word.endswith("s") and not word.endswith("ss"):
        return {word[:-1]}
    return set()


def _first_word(description: str) -> str:
    return re.split(r"[ ,]", description.lower())[0]


def _part_words(part: str) -> list:
    return [w for w in re.split(r"[ ()]+", part.strip().lower()) if w]


def _first_part_is(description: str, forms: set) -> bool:
    """The first comma-separated part is the word alone: "Apples, raw", not
    "Salad dressing, ranch" (there "salad" only describes the dressing)."""
    words = _part_words(description.split(",")[0])
    return len(words) == 1 and words[0] in forms


def _match_rank(description: str, forms: set) -> Optional[tuple]:
    """How prominently the description names the word, or None if it does
    not have it as a whole word. Lower ranks are better.

    USDA descriptions go from general to specific ("Squash, summer, zucchini,
    raw"), so the food named in an earlier comma-separated part is usually the
    main one: "Kiwifruit (kiwi), green, raw" (part 0) beats "Beverages, Kiwi
    Strawberry Juice Drink" (part 1). In the same part, the word alone beats
    the word as the last one, the head of an English compound ("Potato
    salad"), which beats the word that only describes another food ("Salad
    dressing", "Soup, clam chowder")."""
    for index, part in enumerate(description.lower().split(",")):
        part_words = _part_words(part)
        if set(part_words) & forms:
            if len(part_words) == 1:
                return (index, 0)
            return (index, 1 if part_words[-1] in forms else 2)
    return None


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
        # starts with the first word (for a single word: its first part is the
        # word alone, see _first_part_is)
        tiers = [
            [f for f in foods if len(words) > 1
             and f["description"].lower().startswith(phrase)],
            [f for f in foods if len(words) > 1
             and all(tokens(f) & _forms(w) for w in words)],
            [f for f in foods if len(words) > 1
             and _first_word(f["description"]) in _forms(words[0])],
            [f for f in foods if len(words) == 1
             and _first_part_is(f["description"], _forms(words[0]))],
        ]
        for candidates in tiers:
            department = UsdaClient._majority(candidates)
            if department:
                return department

        # Last tier, single words only: the word anywhere in the description,
        # as in "Squash, summer, zucchini, raw" or "Nuts, almonds". Only the
        # foods that name it most prominently vote (see _match_rank).
        if len(words) == 1:
            word = words[0]
            for forms in (_forms(word), _forms(word) | _singular_forms(word)):
                ranked = []
                for food in foods:
                    rank = _match_rank(food["description"], forms)
                    if rank is not None and UsdaClient._department(food) != OTHER:
                        ranked.append((rank, food))
                if ranked:
                    best = min(rank for rank, _ in ranked)
                    return UsdaClient._majority([f for r, f in ranked if r == best])
        return None

    @staticmethod
    def _department(food) -> str:
        return USDA_TO_DEPARTMENT.get(food.get("foodCategory"), OTHER)

    @staticmethod
    def _majority(candidates: list) -> Optional[str]:
        """Most frequent mapped department among the foods, or None."""
        votes = Counter()
        for food in candidates:
            department = UsdaClient._department(food)
            if department != OTHER:
                votes[department] += 1
        return votes.most_common(1)[0][0] if votes else None
