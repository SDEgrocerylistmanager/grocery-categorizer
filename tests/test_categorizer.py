from app.categorizer import Categorizer
from app.usda_client import UsdaUnavailable


class FakeUsda:
    def __init__(self, answers=None, fail=False):
        self.answers = answers or {}
        self.fail = fail
        self.calls = []

    def department_for(self, name):
        self.calls.append(name)
        if self.fail:
            raise UsdaUnavailable("down")
        return self.answers.get(name)


def test_usda_answer_is_used():
    assert Categorizer(FakeUsda({"banana": "Produce"})).categorize("Banana") == ("Produce", "usda")


def test_household_items_skip_usda():
    usda = FakeUsda()
    assert Categorizer(usda).categorize("Dish soap") == ("Household", "keyword")
    assert usda.calls == []


def test_keywords_when_usda_has_no_match():
    assert Categorizer(FakeUsda()).categorize("tofu") == ("Pantry", "keyword")


def test_keywords_when_usda_is_down():
    assert Categorizer(FakeUsda(fail=True)).categorize("coffee") == ("Beverages", "keyword")


def test_works_without_usda():
    assert Categorizer().categorize("Fresh Bread") == ("Bakery", "keyword")


def test_unknown_item_goes_to_other():
    assert Categorizer().categorize("zzz") == ("Other", "default")


def test_results_are_cached_but_failures_are_not():
    usda = FakeUsda({"milk": "Dairy"})
    cat = Categorizer(usda)
    cat.categorize("milk")
    cat.categorize("MILK ")
    assert usda.calls == ["milk"]
    down = FakeUsda(fail=True)
    cat = Categorizer(down)
    cat.categorize("zzz")
    cat.categorize("zzz")
    assert down.calls == ["zzz", "zzz"]


def test_generic_words_use_local_rules_without_calling_usda():
    usda = FakeUsda({"meat": "Pantry"})
    assert Categorizer(usda).categorize("Meat") == ("Meat & Fish", "keyword")
    assert usda.calls == []


def test_juices_are_beverages_even_if_usda_says_fruit():
    usda = FakeUsda({"orange juice": "Produce"})
    assert Categorizer(usda).categorize("Orange juice") == ("Beverages", "keyword")
