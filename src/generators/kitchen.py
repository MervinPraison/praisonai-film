"""generator: kitchen. A kitchen room from library/recipes/kitchen.yaml: set: {gen: kitchen, seed: 4, size: small}."""
from _room import build_room

NAME = "kitchen"
DOC = "a kitchen room from its recipe: units, cooker and fridge on the back wall, a table for two, a lamp"
PARAMS = {"seed": 1, "size": "medium"}
CHOICES = {"size": ["small", "medium", "large"]}


def generate(params, rng, recipe):
    return build_room(recipe, params, rng)
