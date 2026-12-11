from collections import Counter, defaultdict

import httpx
from langchain_core.tools import tool
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception

from app.config.settings import OPENWEATHER_API_KEY

OPENWEATHER_URL = "https://api.openweathermap.org"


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
async def _get(path: str, params: dict):
    query = {**params, "appid": OPENWEATHER_API_KEY}
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{OPENWEATHER_URL}{path}", params=query)
        response.raise_for_status()
        return response.json()


async def _resolve_city(city: str) -> dict | None:
    data = await _get("/geo/1.0/direct", {"q": city, "limit": 1})
    if not data:
        return None
    return {
        "name": data[0].get("name"),
        "country": data[0].get("country"),
        "lat": data[0]["lat"],
        "lon": data[0]["lon"],
    }


def _daily_summary(slots: list[dict]) -> list[dict]:
    by_day = defaultdict(list)
    for slot in slots:
        by_day[slot["dt_txt"][:10]].append(slot)

    days = []
    for date, items in sorted(by_day.items()):
        temps = [i["main"]["temp"] for i in items]
        conditions = Counter(i["weather"][0]["description"] for i in items)
        days.append(
            {
                "date": date,
                "temp_min_c": round(min(temps), 1),
                "temp_max_c": round(max(temps), 1),
                "humidity_avg": round(sum(i["main"]["humidity"] for i in items) / len(items)),
                "rain_chance_pct": round(max(i.get("pop", 0) for i in items) * 100),
                "wind_max_ms": round(max(i["wind"]["speed"] for i in items), 1),
                "condition": conditions.most_common(1)[0][0],
            }
        )
    return days


@tool
async def get_current_weather(city: str) -> dict:
    """Get the current weather for a city, e.g. 'Jaipur, IN'."""
    try:
        location = await _resolve_city(city)
        if location is None:
            return {"error": f"no location found for '{city}'"}
        data = await _get(
            "/data/2.5/weather",
            {"lat": location["lat"], "lon": location["lon"], "units": "metric"},
        )
    except httpx.HTTPError as e:
        return _error("current weather", e)
    return {
        "city": location["name"],
        "country": location["country"],
        "temp_c": round(data["main"]["temp"], 1),
        "feels_like_c": round(data["main"]["feels_like"], 1),
        "humidity": data["main"]["humidity"],
        "condition": data["weather"][0]["description"],
        "wind_ms": data["wind"]["speed"],
    }


@tool
async def get_weather_forecast(city: str) -> dict:
    """Get a daily weather forecast for the next 5 days for a city. For trip dates further away, use web_research for seasonal climate instead."""
    try:
        location = await _resolve_city(city)
        if location is None:
            return {"error": f"no location found for '{city}'"}
        data = await _get(
            "/data/2.5/forecast",
            {"lat": location["lat"], "lon": location["lon"], "units": "metric"},
        )
    except httpx.HTTPError as e:
        return _error("weather forecast", e)
    return {
        "city": location["name"],
        "country": location["country"],
        "forecast_days": _daily_summary(data.get("list", [])),
        "note": "Forecast covers only the next 5 days. For later dates use seasonal climate info.",
    }


weather_tools = [get_current_weather, get_weather_forecast]