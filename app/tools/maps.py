import httpx
from langchain_core.tools import tool

from app.tools.places import _geoapify_get, _geocode, _error

ROUTE_MODES = ("drive", "walk", "bicycle")


def _format_duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    hours, mins = divmod(minutes, 60)
    if hours == 0:
        return f"{mins} min"
    return f"{hours} h {mins} min"


@tool
async def get_route(origin: str, destination: str, mode: str = "drive") -> dict:
    """Get distance and travel time between two places by road. Pass place names like 'Pune, India'. Mode is drive, walk, or bicycle."""
    if mode not in ROUTE_MODES:
        return {"error": f"mode must be one of {list(ROUTE_MODES)}"}
    try:
        start = await _geocode(origin)
        end = await _geocode(destination)
        if start is None:
            return {"error": f"no location found for '{origin}'"}
        if end is None:
            return {"error": f"no location found for '{destination}'"}
        data = await _geoapify_get(
            "/v1/routing",
            {
                "waypoints": f"{start['lat']},{start['lng']}|{end['lat']},{end['lng']}",
                "mode": mode,
            },
        )
    except httpx.HTTPError as e:
        return _error("route lookup", e)
    features = data.get("features", [])
    if not features:
        return {"error": f"no route found from '{origin}' to '{destination}' by {mode}"}
    props = features[0]["properties"]
    return {
        "origin": start["name"],
        "destination": end["name"],
        "mode": mode,
        "distance_km": round(props["distance"] / 1000, 1),
        "duration": _format_duration(props["time"]),
        "duration_seconds": round(props["time"]),
        "source": "geoapify routing",
    }


maps_tools = [get_route]