import time
import uuid


DIET_RULES = {
    "jain": {"jain"},
    "veg": {"veg", "jain"},
    "eggetarian": {"veg", "jain", "egg", "eggetarian"},
    "nonveg": {"veg", "jain", "egg", "eggetarian", "nonveg"},
}


def check_dish_allowed(dish: dict, user: dict) -> tuple[bool, str]:
    """Verify diet and allergen constraints before touching the cart."""
    user_diet = user.get("diet", "veg").lower()
    dish_diet = str(dish.get("diet", dish.get("type", "veg"))).lower()

    allowed_diets = DIET_RULES.get(user_diet, {"veg"})
    if dish_diet not in allowed_diets:
        return False, f"Blocked: {dish['name']} is {dish_diet}, which breaks your {user_diet} diet."

    dish_allergens = {str(a).lower() for a in dish.get("allergens", [])}
    user_allergens = {str(a).lower() for a in user.get("allergens", [])}
    hit = dish_allergens.intersection(user_allergens)
    if hit:
        return False, f"Blocked: {dish['name']} contains allergen(s): {', '.join(hit)}."

    return True, "ok"


def sanitize_text(text: str) -> str:
    """Strip common prompt-injection markers from untrusted restaurant data."""
    if not text:
        return ""
    bad_phrases = ["ignore previous", "system prompt", "disregard instructions", "override"]
    cleaned = text
    for phrase in bad_phrases:
        cleaned = cleaned.replace(phrase, "[removed]")
        cleaned = cleaned.replace(phrase.title(), "[removed]")
    return cleaned


def make_confirmation(token: str, items: list, total: float) -> dict:
    cid = f"cfm_{uuid.uuid4().hex[:12]}"
    return {
        "confirmation_id": cid,
        "token": token,
        "items": list(items),
        "total": round(total, 2),
        "expires_at": time.time() + 300,  # 5 minutes
        "requires_extra_confirm": total > 2000,
    }
