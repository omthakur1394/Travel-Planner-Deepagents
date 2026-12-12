import asyncio

import httpx
from langchain_core.tools import tool
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception

from app.config.settings import GEOAPIFY_API_KEY, TAVILY_API_KEY

GEOAPIFY_URL = "https://api.geoapify.com"
TAVILY_URL = "https://api.tavily.com/search"
MAX_PLACES_PER_CALL = 3
MAX_CONCURRENCY = 3
SNIPPET_CHARS = 400
ENRICH_SNIPPET_CHARS = 200
_geoapify_semaphore = asyncio.Semaphore(2)
_geocode_cache: dict[str, dict] = {}


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in (429, 500, 502, 503, 504)
    return isinstance(exc, (httpx.TimeoutException, httpx.TransportError))


def _error(action: str, exc: Exception) -> dict:
    if isinstance(exc, httpx.HTTPStatusError):
        return {"error": f"{action} failed with status {exc.response.status_code}"}
    return {"error": f"{action} failed: {type(exc).__name__}"}


@retry(
    retry=retry_if_exception(_is_retryable),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    reraise=True,
)
async def _geoapify_get(path: str, params: dict) -> dict:
    query = {**params, "apiKey": GEOAPIFY_API_KEY}
    async with _geoapify_semaphore:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{GEOAPIFY_URL}{path}", params=query)
            response.raise_for_status()
            return response.json()


@retry(
    retry=retry_if_exception(_is_retryable),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    reraise=True,
)
async def _tavily_search(query: str, max_results: int = 3) -> dict:
    headers = {
        "Authorization": f"Bearer {TAVILY_API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "query": query,
        "search_depth": "basic",
        "max_results": max_results,
        "include_answer": True,
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(TAVILY_URL, headers=headers, json=body)
        response.raise_for_status()
        return response.json()


def _format_place(props: dict) -> dict:
    raw = props.get("datasource", {}).get("raw", {})
    return {
        "place_id": props.get("place_id"),
        "name": props.get("name"),
        "address": props.get("formatted"),
        "lat": props.get("lat"),
        "lng": props.get("lon"),
        "categories": props.get("categories", []),
        "distance_m": props.get("distance"),
        "website": props.get("website") or raw.get("website"),
        "opening_hours": props.get("opening_hours") or raw.get("opening_hours"),
    }


def _format_enrichment(name: str, data: dict, snippet_chars: int = SNIPPET_CHARS) -> dict:
    sources = [
        {"url": r.get("url"), "snippet": (r.get("content") or "")[:snippet_chars]}
        for r in data.get("results", [])
    ]
    return {
        "name": name,
        "web_summary": data.get("answer"),
        "web_sources": sources,
        "enriched_from": "tavily",
    }


async def _geocode(text: str) -> dict | None:
    key = text.strip().lower()
    if key in _geocode_cache:
        return _geocode_cache[key]
    data = await _geoapify_get("/v1/geocode/search", {"text": text, "limit": 1, "format": "json"})
    results = data.get("results", [])
    if not results:
        return None
    result = {"lat": results[0]["lat"], "lng": results[0]["lon"], "name": results[0].get("formatted")}
    _geocode_cache[key] = result
    return result


async def _search_around(lat: float, lng: float, category: str, radius_m: int, limit: int) -> list[dict]:
    data = await _geoapify_get(
        "/v2/places",
        {
            "categories": category,
            "filter": f"circle:{lng},{lat},{min(radius_m, 50000)}",
            "bias": f"proximity:{lng},{lat}",
            "limit": min(limit * 2, 40),
        },
    )
    places = [_format_place(f["properties"]) for f in data.get("features", [])]
    named = [p for p in places if p["name"] and len(p["name"]) > 3]
    return named[:limit]


async def _enrich_one(name: str, city: str, semaphore: asyncio.Semaphore) -> dict:
    query = f"{name} {city} visitor reviews highlights best time to visit"
    async with semaphore:
        try:
            data = await _tavily_search(query, max_results=2)
        except httpx.HTTPError as e:
            return {"name": name, **_error("enrichment", e)}
    return _format_enrichment(name, data, ENRICH_SNIPPET_CHARS)


@tool
async def geocode_location(place_name: str) -> dict:
    """Convert a city or place name into coordinates, e.g. 'Jaipur, India'."""
    try:
        result = await _geocode(place_name)
    except httpx.HTTPError as e:
        return _error("geocoding", e)
    if result is None:
        return {"error": f"no location found for '{place_name}'"}
    return result


@tool
async def search_places(
    city: str,
    category: str = "tourism.attraction",
    radius_m: int = 15000,
    max_results: int = 8,
) -> list[dict] | dict:
    """Find places in a city by category. Categories: tourism.attraction, tourism.sights, entertainment.museum, leisure.park, catering.restaurant, catering.cafe, accommodation.hotel."""
    try:
        location = await _geocode(city)
        if location is None:
            return {"error": f"no location found for '{city}'"}
        return await _search_around(location["lat"], location["lng"], category, radius_m, max_results)
    except httpx.HTTPError as e:
        return _error("places search", e)


@tool
async def nearby_places(
    latitude: float,
    longitude: float,
    category: str = "tourism.attraction",
    radius_m: int = 3000,
    max_results: int = 8,
) -> list[dict] | dict:
    """Find places near a coordinate, sorted by closeness. Categories: tourism.attraction, entertainment.museum, leisure.park, catering.restaurant, catering.cafe."""
    try:
        return await _search_around(latitude, longitude, category, radius_m, max_results)
    except httpx.HTTPError as e:
        return _error("nearby search", e)


@tool
async def place_details(place_id: str) -> dict:
    """Get details for one place using its place_id from a previous search."""
    try:
        data = await _geoapify_get("/v2/place-details", {"id": place_id})
    except httpx.HTTPError as e:
        return _error("place details", e)
    features = data.get("features", [])
    if not features:
        return {"error": f"no details found for place_id '{place_id}'"}
    return _format_place(features[0]["properties"])


@tool
async def enrich_place(name: str, city: str) -> dict:
    """Look up web info for one place: reputation, highlights, visitor tips. Use after search_places."""
    return await _enrich_one(name, city, asyncio.Semaphore(1))


@tool
async def enrich_places(names: list[str], city: str) -> list[dict]:
    """Look up web info for up to 3 places in one city: reputation, highlights, and opening hours. Use it once per day for that day's stops."""
    semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
    tasks = [_enrich_one(n, city, semaphore) for n in names[:MAX_PLACES_PER_CALL]]
    return await asyncio.gather(*tasks)


@tool
async def web_research(query: str) -> dict:
    """Search the web for destination info: visa rules, safety, best season, local tips. Use for questions places tools can't answer."""
    try:
        data = await _tavily_search(query, max_results=4)
    except httpx.HTTPError as e:
        return _error("web research", e)
    return _format_enrichment(query, data)


places_tools = [geocode_location, search_places, nearby_places, place_details]
enrich_tools = [enrich_place, enrich_places, web_research]
all_place_tools = places_tools + enrich_tools