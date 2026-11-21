"""Supermarket departments and the mapping from USDA food categories."""

PRODUCE = "Produce"
MEAT_FISH = "Meat & Fish"
DAIRY = "Dairy"
BAKERY = "Bakery"
PANTRY = "Pantry"
BEVERAGES = "Beverages"
HOUSEHOLD = "Household"
OTHER = "Other"

# Display order of the departments
DEPARTMENTS = [PRODUCE, MEAT_FISH, DAIRY, BAKERY, PANTRY, BEVERAGES, HOUSEHOLD, OTHER]

# USDA foodCategory -> department. Unlisted or noisy categories map to OTHER
USDA_TO_DEPARTMENT = {
    "Fruits and Fruit Juices": PRODUCE,
    "Vegetables and Vegetable Products": PRODUCE,
    "Poultry Products": MEAT_FISH,
    "Pork Products": MEAT_FISH,
    "Beef Products": MEAT_FISH,
    "Lamb, Veal, and Game Products": MEAT_FISH,
    "Sausages and Luncheon Meats": MEAT_FISH,
    "Finfish and Shellfish Products": MEAT_FISH,
    "Dairy and Egg Products": DAIRY,
    "Baked Products": BAKERY,
    "Cereal Grains and Pasta": PANTRY,
    "Legumes and Legume Products": PANTRY,
    "Nut and Seed Products": PANTRY,
    "Fats and Oils": PANTRY,
    "Spices and Herbs": PANTRY,
    "Soups, Sauces, and Gravies": PANTRY,
    "Breakfast Cereals": PANTRY,
    "Sweets": PANTRY,
    "Beverages": BEVERAGES,
}
