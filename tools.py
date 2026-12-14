"""הכלים של הסוכן וההגדרות שלהם - משותף לשתי הגרסאות."""
import json
from pathlib import Path

CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))
BY_ID = {p["id"]: p for p in CATALOG}


def search_products(max_price_ils=None, min_ram_gb=None, use_case=None,
                    max_weight_kg=None, min_battery_hours=None):
    results = [
        {k: p[k] for k in ("id", "brand", "model", "price_ils")}
        for p in CATALOG
        if (max_price_ils is None or p["price_ils"] <= max_price_ils)
        and (min_ram_gb is None or p["ram_gb"] >= min_ram_gb)
        and (use_case is None or use_case in p["use_cases"])
        and (max_weight_kg is None or p["weight_kg"] <= max_weight_kg)
        and (min_battery_hours is None or p["battery_hours"] >= min_battery_hours)
    ]
    return {"count": len(results), "products": results}


def get_specs(product_id):
    return BY_ID.get(product_id) or {"error": f"Unknown product_id: {product_id}"}


def compare_products(product_ids):
    if not isinstance(product_ids, list) or not 2 <= len(product_ids) <= 4:
        return {"error": "Provide between 2 and 4 product ids."}
    missing = [i for i in product_ids if i not in BY_ID]
    if missing:
        return {"error": f"Unknown product ids: {missing}"}
    fields = [k for k in CATALOG[0] if k != "id"]
    # השוואה צד לצד: לכל שדה, הערך של כל מוצר
    return {f: {i: BY_ID[i][f] for i in product_ids} for f in fields}


TOOLS = {
    "search_products": search_products,
    "get_specs": get_specs,
    "compare_products": compare_products,
}


def run_tool(name, args):
    """מריץ כלי ומחזיר JSON כמחרוזת; שגיאות חוזרות למודל ולא קורסות."""
    func = TOOLS.get(name)
    if func is None:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        return json.dumps(func(**args), ensure_ascii=False)
    except TypeError as e:
        return json.dumps({"error": f"Bad arguments: {e}"})


TOOL_DEFINITIONS = [
    {
        "name": "search_products",
        "description": "Search the laptop catalog. All filters are optional and combined with AND. "
                       "Returns a short list (id, brand, model, price_ils).",
        "input_schema": {
            "type": "object",
            "properties": {
                "max_price_ils": {"type": "number", "description": "Maximum price in ILS"},
                "min_ram_gb": {"type": "number", "description": "Minimum RAM in GB"},
                "use_case": {"type": "string", "enum": ["study", "gaming", "work", "creative", "travel"]},
                "max_weight_kg": {"type": "number", "description": "Maximum weight in kg"},
                "min_battery_hours": {"type": "number", "description": "Minimum battery life in hours"},
            },
        },
    },
    {
        "name": "get_specs",
        "description": "Get the full details of one laptop by its id.",
        "input_schema": {
            "type": "object",
            "properties": {"product_id": {"type": "string", "description": "e.g. L03"}},
            "required": ["product_id"],
        },
    },
    {
        "name": "compare_products",
        "description": "Side-by-side comparison of 2 to 4 laptops by id.",
        "input_schema": {
            "type": "object",
            "properties": {
                "product_ids": {"type": "array", "items": {"type": "string"},
                                "minItems": 2, "maxItems": 4},
            },
            "required": ["product_ids"],
        },
    },
]