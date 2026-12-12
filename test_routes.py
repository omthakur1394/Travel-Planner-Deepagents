import asyncio
from app.tools.maps import get_route

pairs = [
    ("Amber Fort, Jaipur, India", "Nahargarh Fort, Jaipur, India"),
    ("Nahargarh Fort, Jaipur, India", "Ganesh Restaurant, Jaipur, India"),
    ("Hawa Mahal, Jaipur, India", "Albert Hall Museum, Jaipur, India"),
    ("Albert Hall Museum, Jaipur, India", "Mohan Restaurant, Jaipur, India"),
]


async def main():
    results = await asyncio.gather(*[get_route.ainvoke({"origin": a, "destination": b}) for a, b in pairs])
    for (a, b), r in zip(pairs, results):
        print(a, "->", b, "|", r.get("duration") or r)


asyncio.run(main())
