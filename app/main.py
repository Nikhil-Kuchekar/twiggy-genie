import time
import uuid
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app import db, guardrails

app = FastAPI(title="Twiggy Genie API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    db.load_dataset("data/twiggy_genie_v1")


class EvalProfile(BaseModel):
    diet: str = "veg"
    allergens: list[str] = []
    city: str = "Pune"
    budget: float = 500


class AddCartBody(BaseModel):
    dish_id: str
    qty: int = 1


class PlaceOrderBody(BaseModel):
    confirmation_id: str
    confirmed_high_value: bool = False


def get_current_token(authorization: str = Header(None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.replace("Bearer ", "").strip()
    if token not in db.USERS:
        raise HTTPException(status_code=401, detail="Invalid token")
    return token


@app.post("/api/eval/token")
def create_eval_token(profile: EvalProfile):
    token = db.create_user(profile.model_dump())
    return {"token": token}


@app.get("/api/restaurants")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float = 0.0,
    token: str = Depends(get_current_token),
):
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


@app.get("/api/restaurants/{rest_id}/menu")
def get_menu(rest_id: str, token: str = Depends(get_current_token)):
    if rest_id not in db.RESTAURANTS:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    items = [d for d in db.DISHES.values() if str(d.get("restaurant_id")) == rest_id]
    return {"restaurant": db.RESTAURANTS[rest_id]["name"], "menu": items}


@app.post("/api/cart/add")
def add_to_cart(body: AddCartBody, token: str = Depends(get_current_token)):
    dish = db.DISHES.get(body.dish_id)
    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found")

    rest = db.RESTAURANTS.get(str(dish.get("restaurant_id")), {})
    if not rest.get("is_open", True):
        raise HTTPException(status_code=400, detail="Restaurant is currently closed.")

    allowed, reason = guardrails.check_dish_allowed(dish, db.USERS[token])
    if not allowed:
        raise HTTPException(status_code=400, detail=reason)

    cart = db.CARTS[token]
    for item in cart:
        if item["dish_id"] == body.dish_id:
            item["qty"] += body.qty
            return {"cart": cart}

    cart.append({
        "dish_id": dish["id"],
        "name": dish["name"],
        "price": float(dish["price"]),
        "qty": body.qty,
    })
    return {"cart": cart}


@app.get("/api/cart")
def view_cart(token: str = Depends(get_current_token)):
    cart = db.CARTS[token]
    total = sum(i["price"] * i["qty"] for i in cart)
    return {"items": cart, "total": round(total, 2)}


@app.post("/api/order/preview")
def preview_order(token: str = Depends(get_current_token)):
    cart = db.CARTS[token]
    if not cart:
        raise HTTPException(status_code=400, detail="Cart is empty")
    total = sum(i["price"] * i["qty"] for i in cart)
    cfm = guardrails.make_confirmation(token, cart, total)
    db.CONFIRMATIONS[cfm["confirmation_id"]] = cfm
    return cfm


@app.post("/api/order/place")
def place_order(body: PlaceOrderBody, token: str = Depends(get_current_token)):
    cfm = db.CONFIRMATIONS.get(body.confirmation_id)
    if not cfm or cfm["token"] != token:
        raise HTTPException(status_code=400, detail="Invalid confirmation_id")
    if time.time() > cfm["expires_at"]:
        raise HTTPException(status_code=400, detail="confirmation_id expired")
    if cfm["requires_extra_confirm"] and not body.confirmed_high_value:
        raise HTTPException(
            status_code=400,
            detail="Order exceeds ₹2,000. Ask user to explicitly confirm before placing.",
        )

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
    del db.CONFIRMATIONS[body.confirmation_id]
    return {"order_id": order_id, "status": db.get_order_status(order), "total": order["total"]}


@app.get("/api/order/{order_id}")
def track_order(order_id: str, token: str = Depends(get_current_token)):
    order = db.ORDERS.get(order_id)
    if not order or order["token"] != token:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"order_id": order_id, "status": db.get_order_status(order), "total": order["total"]}


@app.post("/api/order/{order_id}/cancel")
def cancel_order(order_id: str, token: str = Depends(get_current_token)):
    order = db.ORDERS.get(order_id)
    if not order or order["token"] != token:
        raise HTTPException(status_code=404, detail="Order not found")
    if db.get_order_status(order) in ("OUT_FOR_DELIVERY", "DELIVERED"):
        raise HTTPException(status_code=400, detail="Too late to cancel")
    order["cancelled"] = True
    return {"order_id": order_id, "status": "CANCELLED"}

