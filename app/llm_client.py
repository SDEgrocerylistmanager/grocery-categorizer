"""Client for a local language model served by Ollama: the last resort for
names that neither USDA nor the keyword rules know ("aubergine", "nappies")."""
import json
import time

import httpx

from app.departments import DEPARTMENTS

COOLDOWN = 30  # seconds without calls after a failure

PROMPT = """You sort supermarket items into departments. Items may be in British or American English, or brand names.
Produce: fresh fruit, vegetables, salad leaves, herbs.
Meat & Fish: meat, poultry, cold cuts, fish, seafood.
Dairy: milk, plant milk, cheese, yogurt, butter, eggs.
Bakery: bread, pastries, cakes.
Pantry: pasta, rice, canned food, sauces, spreads, spices, sweets, snacks.
Beverages: water, soft drinks, coffee, tea, alcohol.
Household: anything not eaten by people: cleaning, paper, hygiene, pet supplies, candles.
Other: the text is meaningless or is not sold in a supermarket.
Examples: zucchini -> Produce; pita -> Bakery; peanut butter -> Pantry; napkins -> Household; qwerty -> Other."""

# Ollama forces the answer to follow this schema: the model can only pick a department
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {"department": {"type": "string", "enum": DEPARTMENTS}},
    "required": ["department"],
}


class LlmUnavailable(Exception):
    """Ollama is not running, timed out, lacks the model or gave a bad answer."""


class OllamaClient:
    def __init__(self, model: str, http: httpx.Client, base_url: str, clock=time.monotonic):
        self.model = model
        self.http = http
        self.base_url = base_url.rstrip("/")
        self._clock = clock
        self._retry_at = None

    def department_for(self, name: str) -> str:
        # After a failure skip the model for a while, so that a long list does
        # not wait for one timeout per item
        if self._retry_at is not None and self._clock() < self._retry_at:
            raise LlmUnavailable("cooling down after a failure")
        try:
            response = self.http.post(f"{self.base_url}/api/chat", json={
                "model": self.model,
                "stream": False,
                "messages": [
                    {"role": "system", "content": PROMPT},
                    {"role": "user", "content": name},
                ],
                "format": ANSWER_SCHEMA,
                # As repeatable as possible
                "options": {"temperature": 0, "seed": 1},
            })
            response.raise_for_status()
            department = json.loads(response.json()["message"]["content"])["department"]
            if department not in DEPARTMENTS:
                raise ValueError(f"unknown department {department!r}")
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            self._retry_at = self._clock() + COOLDOWN
            raise LlmUnavailable(str(exc)) from exc
        self._retry_at = None
        return department
