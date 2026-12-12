import asyncio
import re

from app.tools.maps import get_route

TRAVEL_LINE = re.compile(
    r"^(?P<prefix>[ \t]*[-*]?[ \t]*Travel:[ \t]*)(?P<a>.+?) to (?P<b>.+?): travel time not (?:available|calculated)\.?[ \t]*$",
    re.MULTILINE,
)
CITY_LINE = re.compile(r"Destination:[ \t]*(?P<city>[^|\n]+?)[ \t]*\|")


async def _lookup(a: str, b: str, city: str) -> str | None:
    result = await get_route.ainvoke({"origin": f"{a}, {city}", "destination": f"{b}, {city}"})
    if not isinstance(result, dict) or "error" in result:
        return None
    return f"{result['duration']} by drive, {result['distance_km']} km (estimate, ignores traffic)"


async def fill_travel_times(plan: str) -> str:
    city_match = CITY_LINE.search(plan)
    if not city_match:
        return plan
    city = city_match.group("city")
    matches = list(TRAVEL_LINE.finditer(plan))
    if not matches:
        return plan
    found = await asyncio.gather(*[_lookup(m.group("a"), m.group("b"), city) for m in matches])
    lookups = {(m.group("a"), m.group("b")): text for m, text in zip(matches, found)}

    def replace(m: re.Match) -> str:
        text = lookups.get((m.group("a"), m.group("b")))
        if text is None:
            return m.group(0)
        return f"{m.group('prefix')}{m.group('a')} to {m.group('b')}: {text}"

    return TRAVEL_LINE.sub(replace, plan)
