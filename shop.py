"""What Patitas can buy. frontend/src/data/shop.js holds the names and the art for each id."""

SHOP_ITEMS = [
    {"id": "shop-ginger", "tipo": "avatar", "precio": 20},
    {"id": "shop-midnight", "tipo": "avatar", "precio": 40},
    {"id": "shop-shepherd", "tipo": "avatar", "precio": 80},
    {"id": "shop-ghost", "tipo": "avatar", "precio": 200},
    {"id": "frame-leaf", "tipo": "marco", "precio": 15},
    {"id": "frame-neon", "tipo": "marco", "precio": 50},
    {"id": "frame-gold", "tipo": "marco", "precio": 120},
    {"id": "frame-galaxy", "tipo": "marco", "precio": 300},
]
SHOP_ITEMS_BY_ID = {item["id"]: item for item in SHOP_ITEMS}
