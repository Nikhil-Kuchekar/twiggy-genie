import time
import uuid
import json
from pathlib import Path

# Quick in-memory stores (swap with SQLite/Postgres if needed for persistence)
USERS = {}          # token -> profile dict
RESTAURANTS = {}    # rest_id -> restaurant dict
DISHES = {}         # dish_id -> dish dict
CARTS = {}          # token -> list of {dish_id, qty, price, name}
CONFIRMATIONS = {}  # confirm_id -> {token, total, expires_at, items}
ORDERS = {}         # order_id -> order dict

LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def load_dataset(data_dir: str = "data"):
    """Load restaurants and dishes from the provided JSON files."""
    base = Path(data_dir)
    rest_file = base / "restaurants.json"
    dish_file = base / "dishes.json"

    if rest_file.exists():
        for r in json.loads(rest_file.read_text(encoding="utf-8")):
            RESTAURANTS[str(r["id"])] = r

    if dish_file.exists():
        for d in json.loads(dish_file.read_text(encoding="utf-8")):
            DISHES[str(d["id"])] = d


def create_user(profile: dict) -> str:
    token = f"tw_{uuid.uuid4().hex}"
    USERS[token] = {
        "diet": profile.get("diet", "veg").lower(),
        "allergens": [a.lower() for a in profile.get("allergens", [])],
        "city": profile.get("city", "Pune"),
        "budget": float(profile.get("budget", 500)),
        "address": profile.get("address", "Default Address"),
    }
    CARTS[token] = []
    return token


def get_order_status(order: dict) -> str:
    if order["cancelled"]:
        return "CANCELLED"
    # Advance one stage every 20 seconds for the simulator
    elapsed = time.time() - order["created_at"]
    step = min(int(elapsed // 20), len(LIFECYCLE) - 1)
    return LIFECYCLE[step]

