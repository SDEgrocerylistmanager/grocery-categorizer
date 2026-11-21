import pytest
from fastapi.testclient import TestClient

from app.categorizer import Categorizer
from app.main import create_app
from tests.test_categorizer import FakeUsda

ANSWERS = {"bananas": "Produce", "apples": "Produce", "pork": "Meat & Fish",
           "sausages": "Meat & Fish", "milk": "Dairy"}


@pytest.fixture
def client():
    return TestClient(create_app(categorizer=Categorizer(FakeUsda(ANSWERS))))


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_categorize(client):
    body = {"items": [{"name": "bananas", "quantity": 2}, {"name": "shampoo"}]}
    items = client.post("/categorize", json=body).json()["items"]
    assert [(i["name"], i["quantity"], i["department"], i["source"]) for i in items] == [
        ("bananas", 2, "Produce", "usda"), ("shampoo", 1, "Household", "keyword")]


def test_summary_groups_by_saved_category_with_totals(client):
    body = {"items": [
        {"name": "bananas", "quantity": 2, "category": "Produce"},
        {"name": "apples", "quantity": 3, "category": "Produce"},
        {"name": "sausages", "category": "Meat & Fish"},
        {"name": "milk", "category": "Dairy"}]}
    data = client.post("/summary", json=body).json()
    assert data["total_items"] == 4
    groups = {g["department"]: g for g in data["departments"]}
    assert [g["department"] for g in data["departments"]] == ["Produce", "Meat & Fish", "Dairy"]
    assert groups["Produce"]["item_count"] == 2 and groups["Produce"]["total_quantity"] == 5


def test_summary_puts_uncategorized_items_under_other_without_guessing():
    usda = FakeUsda({"bananas": "Produce"})
    client = TestClient(create_app(categorizer=Categorizer(usda)))
    body = {"items": [{"name": "bananas"}, {"name": "zzz", "category": "Other"}]}
    groups = client.post("/summary", json=body).json()["departments"]
    assert [(g["department"], g["item_count"]) for g in groups] == [("Other", 2)]
    assert usda.calls == []


def test_empty_list(client):
    data = client.post("/summary", json={"items": []}).json()
    assert data["departments"] == [] and data["total_items"] == 0


@pytest.mark.parametrize("body", [
    {}, {"items": [{"name": ""}]}, {"items": [{"name": "milk", "quantity": -1}]}])
def test_invalid_requests_are_rejected(client, body):
    assert client.post("/categorize", json=body).status_code == 422


def test_provided_category_is_kept_and_not_guessed(client):
    body = {"items": [{"name": "milk", "category": "Pantry"}, {"name": "bananas"}]}
    items = client.post("/categorize", json=body).json()["items"]
    assert [(i["department"], i["source"]) for i in items] == [
        ("Pantry", "provided"), ("Produce", "usda")]


def test_unknown_category_is_rejected(client):
    body = {"items": [{"name": "milk", "category": "Candy"}]}
    assert client.post("/categorize", json=body).status_code == 422


def test_telegram_text_has_dashed_blocks_per_department(client):
    body = {"items": [
        {"name": "bananas", "quantity": 6, "category": "Produce"},
        {"name": "sausages", "category": "Meat & Fish"},
        {"name": "milk", "category": "Dairy"},
        {"name": "mystery"}]}
    text = client.post("/summary", json=body).json()["text"]
    assert text == ("Your grocery list\n\n---- Produce ----\n- bananas x6\n\n"
                    "---- Meat & Fish ----\n- sausages x1\n\n---- Dairy ----\n- milk x1\n\n"
                    "---- Other ----\n- mystery x1")


def test_departments_lists_every_allowed_category(client):
    assert client.get("/departments").json() == [
        "Produce", "Meat & Fish", "Dairy", "Bakery", "Pantry", "Beverages",
        "Household", "Other"]
