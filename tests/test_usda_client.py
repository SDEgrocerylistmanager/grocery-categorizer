import httpx
import pytest

from app.usda_client import UsdaClient, UsdaUnavailable


def client_with(handler):
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return UsdaClient("key", http, "https://usda.test/fdc/v1")


def foods(*pairs):
    return httpx.Response(200, json={"foods": [
        {"description": d, "foodCategory": c} for d, c in pairs]})


def test_votes_among_descriptions_starting_with_the_word():
    usda = client_with(lambda r: foods(
        ("Croissants, apple", "Baked Products"),
        ("Apples, fuji, raw", "Fruits and Fruit Juices"),
        ("Apples, gala, raw", "Fruits and Fruit Juices")))
    assert usda.department_for("apple") == "Produce"


def test_whole_phrase_is_preferred_over_first_word():
    usda = client_with(lambda r: foods(
        ("Olives, ripe, canned", "Fruits and Fruit Juices"),
        ("Oil, olive, salad or cooking", "Fats and Oils")))
    assert usda.department_for("oil olive") == "Pantry"


def test_unmapped_categories_are_ignored():
    usda = client_with(lambda r: foods(("Bananas, raw", "Restaurant Foods")))
    assert usda.department_for("banana") is None


def test_no_results_returns_none():
    assert client_with(lambda r: foods()).department_for("shampoo") is None


def test_request_uses_generic_datasets():
    seen = {}

    def handler(request):
        seen.update(request.url.params)
        return foods()

    client_with(handler).department_for("milk")
    assert seen["dataType"] == "Foundation,SR Legacy"
    assert seen["query"] == "milk"


@pytest.mark.parametrize("status", [429, 500, 503])
def test_http_errors_raise_unavailable(status):
    with pytest.raises(UsdaUnavailable):
        client_with(lambda r: httpx.Response(status)).department_for("milk")


def test_timeout_raises_unavailable():
    def handler(request):
        raise httpx.ConnectTimeout("timeout")

    with pytest.raises(UsdaUnavailable):
        client_with(handler).department_for("milk")


def test_word_order_does_not_matter_for_phrases():
    usda = client_with(lambda r: foods(
        ("Olive loaf, pork", "Sausages and Luncheon Meats"),
        ("Oil, olive, extra virgin", "Fats and Oils")))
    assert usda.department_for("olive oil") == "Pantry"


def test_majority_over_all_candidates_not_only_the_first_five():
    usda = client_with(lambda r: foods(
        ("Fish broth", "Soups, Sauces, and Gravies"),
        ("Fish oil, herring", "Fats and Oils"),
        ("Fish oil, salmon", "Fats and Oils"),
        ("Fish oil, sardine", "Fats and Oils"),
        ("Fish oil, cod", "Fats and Oils"),
        *[(f"Fish, species {i}, raw", "Finfish and Shellfish Products") for i in range(10)]))
    assert usda.department_for("fish") == "Meat & Fish"


def test_single_word_ignores_flavored_products():
    usda = client_with(lambda r: foods(
        ("Strawberry-flavor beverage mix, powder", "Beverages"),
        ("Strawberries, raw", "Fruits and Fruit Juices")))
    assert usda.department_for("strawberry") == "Produce"


def test_network_error_is_retried_once():
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            raise httpx.ConnectError("boom")
        return foods(("Sausage, pork", "Sausages and Luncheon Meats"))

    assert client_with(handler).department_for("sausage") == "Meat & Fish"
    assert len(calls) == 2


def test_http_errors_are_not_retried():
    calls = []

    def handler(request):
        calls.append(1)
        return httpx.Response(429)

    with pytest.raises(UsdaUnavailable):
        client_with(handler).department_for("milk")
    assert len(calls) == 1
