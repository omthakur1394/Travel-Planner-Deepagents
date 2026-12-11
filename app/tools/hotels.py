import httpx
from langchain_core.tools import tool

from app.tools.places import _geocode, _search_around, _tavily_search, _error

STAY_TYPES = {
    "hotel": "accommodation.hotel",
    "hostel": "accommodation.hostel",
    "guest_house": "accommodation.guest_house",
    "motel": "accommodation.motel",
    "apartment": "accommodation.apartment",
    "any": "accommodation",
}
SNIPPET_CHARS = 400


@tool
async def search_hotels(
    city: str,
    stay_type: str = "hotel",
    area: str = "",
    radius_m: int = 4000,
    max_results: int = 8,
) -> list[dict] | dict:
    """Find places to stay in a city. stay_type is hotel, hostel, guest_house, motel, apartment, or any. Optionally pass an area or neighborhood like 'Civil Lines' to search around it."""
    category = STAY_TYPES.get(stay_type)
    if category is None:
        return {"error": f"stay_type must be one of {list(STAY_TYPES)}"}
    target = f"{area}, {city}" if area else city
    try:
        location = await _geocode(target)
        if location is None:
            return {"error": f"no location found for '{target}'"}
        stays = await _search_around(
            location["lat"], location["lng"], category, radius_m, min(max_results, 15)
        )
    except httpx.HTTPError as e:
        return _error("hotel search", e)
    for stay in stays:
        stay["stay_type"] = stay_type
    return stays


@tool
async def get_stay_info(name: str, city: str) -> dict:
    """Look up web info for one place to stay: typical price per night, guest rating, and the area it is in. Results are web-based estimates, not live prices. Use after search_hotels."""
    query = f"{name} {city} price per night in INR guest rating reviews location"
    try:
        data = await _tavily_search(query, max_results=3)
    except httpx.HTTPError as e:
        return {"name": name, **_error("stay lookup", e)}
    sources = [
        {
            "title": r.get("title"),
            "url": r.get("url"),
            "snippet": (r.get("content") or "")[:SNIPPET_CHARS],
        }
        for r in data.get("results", [])
    ]
    return {
        "name": name,
        "city": city,
        "web_summary": data.get("answer"),
        "web_sources": sources,
        "note": "Estimates from web sources, not live prices or availability. Verify before travel.",
    }


hotels_tools = [search_hotels, get_stay_info]