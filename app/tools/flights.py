import httpx
from langchain_core.tools import tool

from app.tools.places import _tavily_search, _error

TRANSPORT_MODES = ("rail", "flight", "bus")
SNIPPET_CHARS = 400


@tool
async def search_transport_options(origin: str, destination: str, mode: str = "rail") -> dict:
    """Find typical rail, flight, or bus options between two places: operators, duration, and price range. Results are web-based estimates, not live fares. Mode is rail, flight, or bus."""
    if mode not in TRANSPORT_MODES:
        return {"error": f"mode must be one of {list(TRANSPORT_MODES)}"}
    query = f"{mode} from {origin} to {destination} typical duration ticket price range in INR operators"
    try:
        data = await _tavily_search(query, max_results=4)
    except httpx.HTTPError as e:
        return _error("transport search", e)
    sources = [
        {
            "title": r.get("title"),
            "url": r.get("url"),
            "snippet": (r.get("content") or "")[:SNIPPET_CHARS],
        }
        for r in data.get("results", [])
    ]
    return {
        "origin": origin,
        "destination": destination,
        "mode": mode,
        "web_summary": data.get("answer"),
        "web_sources": sources,
        "note": "Estimates from web sources, not live fares or schedules. Verify before travel.",
    }


flights_tools = [search_transport_options]