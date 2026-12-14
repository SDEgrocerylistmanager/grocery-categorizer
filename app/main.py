import threading
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional

import httpx
from fastapi import FastAPI

from app.categorizer import Categorizer
from app.config import Settings, load_settings
from app.departments import DEPARTMENTS, OTHER
from app.llm_client import OllamaClient
from app.schemas import (
    CategorizedItem, CategorizeRequest, CategorizeResponse, DepartmentGroup,
    GroupItem, SummaryResponse,
)
from app.usda_client import UsdaClient


def _fmt(quantity: float) -> str:
    return str(int(quantity)) if quantity == int(quantity) else f"{quantity:g}"


def _build_text(groups) -> str:
    # One block per department, introduced by a dashed title
    lines = ["Your grocery list", ""]
    for group in groups:
        lines.append(f"---- {group.department} ----")
        lines += [f"- {i.name} x{_fmt(i.quantity)}" for i in group.items]
        lines.append("")
    return "\n".join(lines).strip()


def create_app(
    settings: Optional[Settings] = None,
    categorizer: Optional[Categorizer] = None,
) -> FastAPI:
    # Dependencies can be injected, which keeps the tests independent from USDA
    if categorizer is None:
        settings = settings or load_settings()
        usda = None
        if settings.usda_api_key:
            client = httpx.Client(timeout=settings.usda_timeout)
            usda = UsdaClient(settings.usda_api_key, client, settings.usda_base_url)
        llm = None
        if settings.ollama_url:
            # Short connect timeout: Ollama may simply not be installed
            timeout = httpx.Timeout(settings.ollama_timeout, connect=2)
            llm = OllamaClient(
                settings.ollama_model, httpx.Client(timeout=timeout), settings.ollama_url,
                num_thread=settings.ollama_num_thread)
            # Load the model now, in the background: the service is ready at once
            threading.Thread(target=llm.warm_up_until_loaded, name="ollama-warm-up",
                             daemon=True).start()
        categorizer = Categorizer(usda, llm)

    app = FastAPI(
        title="Grocery Categorizer",
        version="1.0.0",
        description="Stateless business logic service that assigns grocery items "
        "to supermarket departments and builds a summary per department. "
        "It uses the USDA FoodData Central API, with local keyword rules "
        "and an optional local language model (Ollama) as fallbacks.",
    )

    @app.get("/health", tags=["system"], summary="Liveness probe")
    def health():
        return {"status": "ok"}

    @app.get("/departments", response_model=List[str], tags=["categorizer"],
             summary="Departments an item can be assigned to (for dropdown menus)")
    def departments():
        return DEPARTMENTS

    def _categorize(items):
        def decide(item):
            if item.category:
                return item.category, "provided"
            return categorizer.categorize(item.name)

        # USDA calls are slow (about 1s each): run them in parallel
        with ThreadPoolExecutor(max_workers=8) as pool:
            answers = list(pool.map(decide, items))
        return [
            CategorizedItem(name=i.name, quantity=i.quantity, department=d, source=s)
            for i, (d, s) in zip(items, answers)
        ]

    @app.post("/categorize", response_model=CategorizeResponse, tags=["categorizer"],
              summary="Assign a department to each item")
    def categorize(body: CategorizeRequest):
        return CategorizeResponse(items=_categorize(body.items))

    @app.post("/summary", response_model=SummaryResponse, tags=["categorizer"],
              summary="Group items by their saved category (no categorization)")
    def summary(body: CategorizeRequest):
        # Pure formatting: items without a category go under "Other"
        by_department = {d: [] for d in DEPARTMENTS}
        for item in body.items:
            by_department[item.category or OTHER].append(
                GroupItem(name=item.name, quantity=item.quantity))
        groups = [
            DepartmentGroup(
                department=d, items=items, item_count=len(items),
                total_quantity=sum(i.quantity for i in items))
            for d, items in by_department.items() if items
        ]
        return SummaryResponse(
            departments=groups, total_items=len(body.items), text=_build_text(groups))

    return app
