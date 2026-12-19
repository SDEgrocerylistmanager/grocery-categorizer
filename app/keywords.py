"""Local keyword rules: used for non-food items and when the USDA API gives nothing."""
import re

from app.departments import (
    BAKERY, BEVERAGES, DAIRY, HOUSEHOLD, MEAT_FISH, PANTRY, PRODUCE,
)

# Non-food items are checked before calling USDA (its data only covers food)
HOUSEHOLD_KEYWORDS = [
    "soap", "shampoo", "conditioner", "detergent", "bleach", "sponge", "toilet paper",
    "paper towel", "tissues", "trash bag", "garbage bag", "toothpaste", "toothbrush",
    "diapers", "dish soap", "laundry", "cleaner", "deodorant", "razor", "batteries",
    "light bulb", "aluminum foil", "cling film",
]

FOOD_KEYWORDS = {
    PRODUCE: ["fruit", "vegetable", "salad", "herbs", "mushroom", "berries", "banana",
              "apple", "orange", "lemon", "tomato", "potato", "onion", "carrot", "lettuce"],
    MEAT_FISH: ["meat", "steak", "burger", "shrimp", "seafood", "salami", "prosciutto",
                "sausage", "chicken", "beef", "pork", "ham", "bacon", "turkey", "lamb",
                "salmon", "tuna", "cod", "fish"],
    DAIRY: ["milk", "cheese", "yogurt", "yoghurt", "butter", "cream", "eggs", "mozzarella"],
    BAKERY: ["bread", "bagel", "croissant", "baguette", "bun", "cake", "cookies"],
    # juice, soda, beer, wine, cola: already decided by is_beverage(), before USDA
    BEVERAGES: ["coffee", "tea", "water"],
    PANTRY: ["rice", "pasta", "flour", "sugar", "salt", "oil", "tofu", "chocolate",
             "cereal", "beans", "lentils", "sauce", "honey", "jam", "nuts", "spaghetti"],
}


def _contains(text: str, keyword: str) -> bool:
    # Whole-word match, with an optional plural "s"/"es"
    return re.search(rf"\b{re.escape(keyword)}(s|es)?\b", text) is not None


# Whole names that are themselves a department word: USDA matches them poorly
GENERIC = {
    "meat": MEAT_FISH, "fish": MEAT_FISH, "seafood": MEAT_FISH, "poultry": MEAT_FISH,
    "fruit": PRODUCE, "fruits": PRODUCE, "vegetables": PRODUCE, "veggies": PRODUCE,
    "dairy": DAIRY, "snacks": PANTRY, "drinks": BEVERAGES,
}


def generic_department(text: str):
    return GENERIC.get(text)


# Drinks are decided locally: USDA files juices under fruit
BEVERAGE_KEYWORDS = ["juice", "soda", "beer", "wine", "cola", "lemonade", "smoothie"]


def is_beverage(text: str) -> bool:
    return any(_contains(text, k) for k in BEVERAGE_KEYWORDS)


def is_household(text: str) -> bool:
    return any(_contains(text, k) for k in HOUSEHOLD_KEYWORDS)


def food_department(text: str):
    for department, words in FOOD_KEYWORDS.items():
        if any(_contains(text, w) for w in words):
            return department
    return None
