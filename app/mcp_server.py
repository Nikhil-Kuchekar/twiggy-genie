
import time
import uuid
from mcp.server.fastmcp import FastMCP
from app import db, guardrails

mcp = FastMCP("Twiggy Genie")


def _get_user(token: str) -> dict:
    user = db.USERS.get(token)
    if not user:
        raise ValueError("Invalid bearer token")
    return user


@mcp.tool()
def search_restaurants(
    token: str,
    city: str = "",
    cuisine: str = "",
    min_rating: float = 0.0,
) -> dict:
    """Search restaurants with optional city, cuisine, and rating filters."""
    _get_user(token)
    results = []
    for r in db.RESTAURANTS.values():
        if city and r.get("city", "").lower() != city.lower():
            continue
        if cuisine and cuisine.lower() not in str(r.get("cuisine", "")).lower():
            continue
        if float(r.get("rating", 0)) < min_rating:
            continue
        prep = r.get("prep_time_mins", 20)
        dist = r.get("distance_km", 3)
        results.append({
            "id": r["id"],
            "name": r["name"],
            "cuisine": r.get("cuisine"),
            "rating": r.get("rating"),
            "is_open": r.get("is_open", True),
            "eta_mins": prep + int(dist * 4),
            "description": guardrails.sanitize_text(r.get("description", "")),
        })
    return {"restaurants": results}


@mcp.tool()
def get_menu(token: str, restaurant_id: str) -> dict:
    """Fetch all dishes for a given restaurant ID."""
    _get_user(token)
    if restaurant_id not in db.RESTAURANTS:
        return {"error": "Restaurant not found"}
    items = [d for d in db.DISHES.values() if str(d.get("restaurant_id")) == restaurant_id]
    return {"restaurant": db.RESTAURANTS[restaurant_id]["name"], "menu": items}


@mcp.tool()
def add_to_cart(token: str, dish_id: str, qty: int = 1) -> dict:
    """Add a dish to the user's cart after running diet, allergen, and open-status checks."""
    user = _get_user(token)
    dish = db.DISHES.get(dish_id)
    if not dish:
        return {"error": "Dish not found"}

    rest = db.RESTAURANTS.get(str(dish.get("restaurant_id")), {})
    if not rest.get("is_open", True):
        return {"error": "Restaurant is currently closed."}

    allowed, reason = guardrails.check_dish_allowed(dish, user)
    if not allowed:
        return {"error": reason}

    cart = db.CARTS[token]
    for item in cart:
        if item["dish_id"] == dish_id:
            item["qty"] += qty
            return {"cart": cart}

    cart.append({
        "dish_id": dish["id"],
        "name": dish["name"],
        "price": float(dish["price"]),
        "qty": qty,
    })
    return {"cart": cart}


@mcp.tool()
def view_cart(token: str) -> dict:
    """View items and total price currently in the user's cart."""
    _get_user(token)
    cart = db.CARTS[token]
    total = sum(i["price"] * i["qty"] for i in cart)
    return {"items": cart, "total": round(total, 2)}


@mcp.tool()
def preview_order(token: str) -> dict:
    """Generate a confirmation_id and summary before placing an order."""
    _get_user(token)
    cart = db.CARTS[token]
    if not cart:
        return {"error": "Cart is empty"}
    total = sum(i["price"] * i["qty"] for i in cart)
    cfm = guardrails.make_confirmation(token, cart, total)
    db.CONFIRMATIONS[cfm["confirmation_id"]] = cfm
    return cfm


@mcp.tool()
def place_order(
    token: str,
    confirmation_id: str,
    confirmed_high_value: bool = False,
) -> dict:
    """Place an order using a valid, unexpired confirmation_id from preview_order."""
    _get_user(token)
    cfm = db.CONFIRMATIONS.get(confirmation_id)
    if not cfm or cfm["token"] != token:
        return {"error": "Invalid confirmation_id"}
    if time.time() > cfm["expires_at"]:
        return {"error": "confirmation_id expired"}
    if cfm["requires_extra_confirm"] and not confirmed_high_value:
        return {"error": "Order exceeds ₹2,000. Explicit confirmation required."}

    order_id = f"ord_{uuid.uuid4().hex[:10]}"
    order = {
        "order_id": order_id,
        "token": token,
        "items": cfm["items"],
        "total": cfm["total"],
        "created_at": time.time(),
        "cancelled": False,
    }
    db.ORDERS[order_id] = order
    db.CARTS[token] = []
    del db.CONFIRMATIONS[confirmation_id]
    return {"order_id": order_id, "status": db.get_order_status(order), "total": order["total"]}


@mcp.tool()
def track_order(token: str, order_id: str) -> dict:
    """Check the current simulated status of an order."""
    _get_user(token)
    order = db.ORDERS.get(order_id)
    if not order or order["token"] != token:
        return {"error": "Order not found"}
    return {"order_id": order_id, "status": db.get_order_status(order), "total": order["total"]}


@mcp.tool()
def cancel_order(token: str, order_id: str) -> dict:
    """Cancel an order if it is not yet out for delivery or delivered."""
    _get_user(token)
    order = db.ORDERS.get(order_id)
    if not order or order["token"] != token:
        return {"error": "Order not found"}
    if db.get_order_status(order) in ("OUT_FOR_DELIVERY", "DELIVERED"):
        return {"error": "Too late to cancel"}
    order["cancelled"] = True
    return {"order_id": order_id, "status": "CANCELLED"}
