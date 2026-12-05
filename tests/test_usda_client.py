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


# The word is not the first one: USDA puts the general category first
# (responses as returned by USDA for these queries)

def test_word_later_in_the_description_is_used_as_last_resort():
    usda = client_with(lambda r: foods(
        ("Squash, zucchini, baby, raw", "Vegetables and Vegetable Products"),
        ("Squash, summer, zucchini, includes skin, raw", "Vegetables and Vegetable Products")))
    assert usda.department_for("zucchini") == "Produce"


def test_earliest_part_of_the_description_wins():
    usda = client_with(lambda r: foods(
        ("Beverages, Kiwi Strawberry Juice Drink", "Beverages"),
        ("Kiwifruit (kiwi), green, peeled, raw", "Fruits and Fruit Juices"),
        ("Babyfood, GERBER, 3rd Foods, apple, mango and kiwi", "Baby Foods"),
        ("Beverages, V8 SPLASH Juice Drinks, Strawberry Kiwi", "Beverages")))
    assert usda.department_for("kiwi") == "Produce"


def test_category_first_descriptions():
    usda = client_with(lambda r: foods(
        ("Cheese, ricotta, whole milk", "Dairy and Egg Products"),
        ("Cheese, ricotta, part skim milk", "Dairy and Egg Products")))
    assert usda.department_for("ricotta") == "Dairy"


def test_plural_query_matches_singular_description():
    usda = client_with(lambda r: foods(
        ("Mollusks, mussel, blue, raw", "Finfish and Shellfish Products")))
    assert usda.department_for("mussels") == "Meat & Fish"


def test_word_inside_another_word_does_not_match():
    usda = client_with(lambda r: foods(("Pineapple, raw", "Fruits and Fruit Juices")))
    assert usda.department_for("apple") is None


def test_precise_tiers_still_win_over_the_last_resort():
    usda = client_with(lambda r: foods(
        ("Nuts, almonds", "Nut and Seed Products"),
        ("Butter, salted", "Dairy and Egg Products"),
        ("Almond butter, creamy", "Nut and Seed Products"),
        ("Peanut butter, smooth", "Legumes and Legume Products")))
    assert usda.department_for("butter") == "Dairy"


def test_plural_query_prefers_the_plural_food_over_singular_compounds():
    usda = client_with(lambda r: foods(
        ("Almond milk, unsweetened, plain, refrigerated", "Beverages"),
        ("Almond milk, unsweetened, plain, shelf stable", "Beverages"),
        ("Almond butter, creamy", "Nut and Seed Products"),
        ("Nuts, almonds", "Nut and Seed Products")))
    assert usda.department_for("almonds") == "Pantry"


def test_word_alone_in_a_part_beats_the_word_in_a_dish():
    usda = client_with(lambda r: foods(
        *[(f"Soup, clam chowder, style {i}, canned", "Soups, Sauces, and Gravies") for i in range(8)],
        *[(f"Mollusks, clam, mixed species, way {i}", "Finfish and Shellfish Products") for i in range(5)]))
    assert usda.department_for("clams") == "Meat & Fish"


def test_word_describing_another_food_is_not_the_food():
    # USDA answer for "salad": the word is mostly in "Salad dressing" and
    # "salad oil", while "Potato salad" names an actual salad
    usda = client_with(lambda r: foods(
        ("Fish, tuna salad", "Finfish and Shellfish Products"),
        ("Oil, olive, salad or cooking", "Fats and Oils"),
        ("Potato salad, home-prepared", "Vegetables and Vegetable Products"),
        *[(f"Salad dressing, kind {i}", "Fats and Oils") for i in range(10)]))
    assert usda.department_for("salad") == "Produce"


def test_word_alone_first_beats_compounds_starting_with_it():
    usda = client_with(lambda r: foods(
        ("Tomato products, canned, sauce", "Vegetables and Vegetable Products"),
        ("Tomato juice, canned", "Beverages"),
        ("Tomato juice, low sodium", "Beverages"),
        ("Tomatoes, red, ripe, raw", "Vegetables and Vegetable Products")))
    assert usda.department_for("tomato") == "Produce"
