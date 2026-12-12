<div align="center">

# 🧭 Travel Planner

### One request. Four specialists. A complete travel-plan draft.

A conversational travel-planning API that brings destination research, daily itineraries, stays, and transport into one response.

**FastAPI · LangChain · Deep Agents · MongoDB · Redis**

[Overview](#overview) · [Architecture](#architecture) · [Quick start](#quick-start) · [API](#api) · [Configuration](#configuration) · [Docker](#docker)

</div>

---

## Overview

Describe the trip you have in mind. A supervisor delegates research to four specialist agents and combines their findings into a plan delivered through Server-Sent Events (SSE).

> “Plan a 3-day trip to Jaipur from Pune for 2 travelers. We have a moderate budget and enjoy forts and local food.”

The response is designed to include destination guidance, a day-by-day itinerary, accommodation suggestions, transport options, source links, and any missing information. Reuse a conversation ID to ask follow-up questions.

This repository contains the **backend API**. A frontend is not included.

## What it does

| Capability | What the backend provides |
| --- | --- |
| 🗺️ Destination research | Best season, weather, attractions, visa guidance, and safety information |
| 📅 Daily itineraries | Morning, afternoon, and evening suggestions, with route estimates when requested by the agent |
| 🏨 Accommodation | Area recommendations and hotel or guesthouse options based on the stated budget |
| 🚆 Transport | Road routing, web estimates for rail, flights, and buses, plus local transport information |
| 💬 Conversation memory | MongoDB checkpoints associated with a `thread_id` |
| ⚡ Response delivery | SSE content chunks and optional Redis caching for first-turn requests |
| 🔎 Observability | Optional LangSmith tracing configured through environment variables |

## Architecture

```mermaid
flowchart TD
    Client["Client · POST /plan"] --> API["FastAPI · SSE"]
    API --> Cache{"First turn + cache hit?"}
    Cache -->|Yes| Cached["Return cached response"]
    Cache -->|No| Supervisor["Travel Planning Supervisor"]
    Supervisor --> Destination["Destination Researcher"]
    Destination --> Itinerary["Itinerary Planner"]
    Destination --> Stays["Accommodation Finder"]
    Destination --> Transport["Transport Advisor"]
    Itinerary --> Response["Combined travel plan"]
    Stays --> Response
    Transport --> Response
    Response --> API
    Supervisor <-.-> Memory[("MongoDB · conversation memory")]

    classDef api fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    classDef agent fill:#f0fdf4,stroke:#16a34a,color:#14532d
    classDef data fill:#fff7ed,stroke:#ea580c,color:#7c2d12
    class Client,API,Response,Cached api
    class Supervisor,Destination,Itinerary,Stays,Transport agent
    class Cache,Memory data
```

The supervisor's prompt instructs it to research the destination first, then delegate itinerary, accommodation, and transport work together. This sequence is guided by the model's instructions rather than enforced as a fixed application pipeline.

| Agent | Responsibility | Main data tools |
| --- | --- | --- |
| Destination Researcher | Destination facts and travel context | Tavily, Geoapify, OpenWeather |
| Itinerary Planner | Places to visit and routes between stops | Geoapify, Tavily enrichment |
| Accommodation Finder | Areas, stays, and price/rating research | Geoapify, Tavily |
| Transport Advisor | Intercity options and local transport | Geoapify routing, Tavily |

All agents currently share the `gpt-4o-mini` model configuration in [settings.py](app/config/settings.py).

## Quick start

### 1. Prepare the prerequisites

Use Python **3.11** to match the included Docker image. You will also need:

- API keys for **OpenAI**, **Geoapify**, **Tavily**, and **OpenWeather**.
- A reachable **MongoDB** instance for conversation checkpoints.
- **Redis**, if you want response caching.
- A **LangSmith** API key, if you want tracing.

### 2. Install the dependencies

Run the following from the repository root.

**Windows · PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

<details>
<summary><strong>macOS / Linux</strong></summary>

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

</details>

### 3. Create your configuration

Create a file named `.env` in the repository root and replace the API-key placeholders:

```dotenv
# Model and research services
OPENAI_API_KEY=your_openai_api_key
GEOAPIFY_API_KEY=your_geoapify_api_key
TAVILY_API_KEY=your_tavily_api_key
OPENWEATHER_API_KEY=your_openweather_api_key

# Conversation memory
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=travel_planner

# Optional response cache
CACHE_ENABLED=false
# REDIS_URL=redis://localhost:6379
CACHE_TTL=86400

# Optional tracing
LANGSMITH_TRACING=false
# LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_PROJECT=Travel_Planner
```

To enable caching, set `CACHE_ENABLED=true` and provide `REDIS_URL`. To enable tracing, set `LANGSMITH_TRACING=true` and provide `LANGSMITH_API_KEY`. The repository's `.gitignore` excludes `.env`.

### 4. Start the API

Make sure MongoDB is available at your configured URI.

**Windows · PowerShell**

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

**macOS / Linux · activated virtual environment**

```bash
python -m uvicorn app.main:app --reload
```

| Local endpoint | Purpose |
| --- | --- |
| [localhost:8000/docs](http://localhost:8000/docs) | Interactive API documentation |
| [localhost:8000/redoc](http://localhost:8000/redoc) | API reference |
| `POST http://localhost:8000/plan` | Request a travel plan |

## API

### Request a plan

**`POST /plan`**  
Request: `application/json` · Response: `text/event-stream`

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `message` | string | Yes | Trip details or a follow-up request |
| `thread_id` | string | Yes | Conversation identifier; reuse it for related requests |

Save this example as `request.json`:

```json
{
  "message": "Plan a 3-day trip to Jaipur from Pune for 2 travelers, staying 2 nights. Moderate budget, interests: forts and local food. We are Indian citizens.",
  "thread_id": "jaipur-trip-001"
}
```

**Windows · PowerShell**

```powershell
curl.exe -N http://localhost:8000/plan -H "Content-Type: application/json" --data-binary "@request.json"
```

**macOS / Linux**

```bash
curl -N http://localhost:8000/plan -H "Content-Type: application/json" --data-binary "@request.json"
```

Include the origin, destination, duration, travel dates, traveler count, nights, budget, interests, and nationality when available. The supervisor is instructed to ask for missing origin, destination, or duration using `NEEDS_INFO: ...`.

### Read the response

The response contains JSON content events followed by a completion marker. This is an illustrative event sequence, not a recorded run:

```text
data: {"content": "Trip summary: Jaipur"}

data: {"content": ", 3 days, 2 travelers..."}

data: [DONE]
```

Concatenate the `content` values in order. Handle `[DONE]` separately rather than parsing it as JSON. Chunk boundaries can fall anywhere in the text; a cached response may arrive in one content event.

The plan's intended sections are:

```text
Trip summary
Destination info
Day-by-day itinerary
Where to stay
Getting there and around
Missing info
Sources
```

### Continue a conversation

Reuse the same `thread_id`:

```json
{
  "message": "Make day 2 more relaxed and include a vegetarian dinner option.",
  "thread_id": "jaipur-trip-001"
}
```

Use a new ID for an unrelated trip. The current route limit is **3 requests per minute per IP**; exceeding it returns HTTP `429`.

## Configuration

| Variable | Purpose | Default / requirement |
| --- | --- | --- |
| `OPENAI_API_KEY` | Shared language model | Required at startup |
| `GEOAPIFY_API_KEY` | Places, geocoding, and road routes | Needed for map tools |
| `TAVILY_API_KEY` | Web research and travel estimates | Needed for research tools |
| `OPENWEATHER_API_KEY` | Current weather and forecast | Needed for weather tools |
| `MONGODB_URI` | Checkpoint database connection | `mongodb://localhost:27017` |
| `MONGODB_DB` | Checkpoint database name | `travel_planner` |
| `REDIS_URL` | Optional cache connection | Unset; caching requires a URL |
| `CACHE_ENABLED` | Enable Redis caching | `true` in code; sample configuration above disables it |
| `CACHE_TTL` | Cache lifetime in seconds | `86400` — 24 hours |
| `LANGSMITH_TRACING` | Optional tracing switch | Set `true` to enable |
| `LANGSMITH_API_KEY` | Tracing credentials | Needed when tracing is enabled |
| `LANGSMITH_PROJECT` | Tracing project name | Set explicitly in `.env` |

Model selection and temperature are configured in [app/config/settings.py](app/config/settings.py). Agent instructions and output formats live in [app/config/prompts.py](app/config/prompts.py).

## Docker

Build the application image and expose the API on port 8000:

```bash
docker build -t travel-planner .
docker run --rm -p 8000:8000 --env-file .env travel-planner
```

The image runs the API only. MongoDB and optional Redis must be available separately.

On Docker Desktop, use `host.docker.internal` in the database URLs when those services run on your host machine, for example `mongodb://host.docker.internal:27017`. For services in other containers, use their network hostnames. `localhost` inside the API container refers to that container.

## Project structure

```text
Travel-planner/
├── app/
│   ├── agents/
│   │   ├── supervisor.py       # Coordinates the specialist agents
│   │   ├── destination.py      # Destination research
│   │   ├── itinerary.py        # Day-by-day planning
│   │   ├── accommodation.py    # Stay recommendations
│   │   └── transport.py        # Intercity and local transport
│   ├── config/
│   │   ├── prompts.py          # Agent instructions and output formats
│   │   └── settings.py         # Environment loading and shared model
│   ├── tools/
│   │   ├── places.py           # Geocoding, places, and web research
│   │   ├── maps.py             # Road routing
│   │   ├── hotels.py           # Stay discovery and web estimates
│   │   ├── flights.py          # Rail, flight, and bus web estimates
│   │   └── weather.py          # Current weather and forecast
│   ├── cache.py               # Optional Redis response cache
│   └── main.py                # FastAPI endpoint, SSE, and checkpoints
├── .gitignore
├── Dockerfile
├── README.md
└── requirements.txt
```

## Sample Output (Sample from One Run)

> Output quality varies between runs depending on LLM and live web search results.

```text
Trip summary: Jaipur, 3 days, 2 travelers, moderate budget
Destination info: Best season: October to March; Weather: Clear skies, temperatures ranging from 8.9°C to 21.8°C; Visa: not applicable (domestic trip); Safety: Use caution in old city bazaars after dark, avoid deserted streets, use app-based transport, and stay in groups. Drink bottled water and be cautious with street food. Emergency contacts: Rajasthan Tourist Helpline at 1800-11-1363, local police at 100.
Top attractions: City Palace, Jantar Mantar, Pink City, Iswari Minar Swarga Sali, Rooftop views at Tripolia Bazaar.

Day-by-day itinerary:
Day 1 (Forts and Views):
- Morning: City Palace. Why: A stunning blend of Rajasthani and Mughal architecture. Hours: 9:30 AM - 5:30 PM.
- Travel: City Palace to Jantar Mantar: 1 min by drive, 0 km.
- Afternoon: Jantar Mantar. Why: An astronomical observatory with impressive instruments. Hours: 9:00 AM - 5:30 PM.
- Travel: Jantar Mantar to Iswari Minar Swarga Sali: 1 min by drive, 0.4 km.
- Evening: Iswari Minar Swarga Sali. Why: Offers panoramic views of Jaipur. Hours: 9:00 AM - 4:30 PM.

Day 2 (Culinary Delights):
- Morning: Laxmi Mishthan Bhandar. Why: Famous for traditional sweets and snacks. Hours: 8:00 AM - 11:00 PM.
- Travel: Laxmi Mishthan Bhandar to Mohan Restaurant: 2 min by drive, 1.1 km.
- Afternoon: Mohan Restaurant. Why: Known for its exquisite vegetarian dishes. Hours: not found.
- Travel: Mohan Restaurant to Ganesh Restaurant: 2 min by drive, 1.6 km.
- Evening: Ganesh Restaurant. Why: A popular vegetarian spot with a cozy ambiance. Hours: 12:00 PM - 11:15 PM.

Day 3 (Exploration and Relaxation):
- Morning: Explore the Pink City. Why: Experience the vibrant culture and architecture. Hours: not found.
- Travel: Pink City to City Palace: 4 min by drive, 2.1 km.
- Afternoon: Return to City Palace for any missed attractions. Why: To fully appreciate its grandeur. Hours: 9:30 AM - 5:30 PM.
- Travel: City Palace to Jantar Mantar: 3 min by drive, 2.3 km.
- Evening: Relax at a rooftop café nearby. Why: Enjoy the sunset views over the city. Hours: not found.

Where to stay:
- Rajputana Guest House (guest house, MI Road): ₹1,083 per night (estimate), rating 4.6/5 (estimate). Why: Family-run with home-cooked meals and good location near attractions.
- Blue King (guest house, Bani Park): ₹954 per night (estimate), rating not found. Why: Features a sun terrace and free WiFi, praised for value.
- Sainik Vishram grah (guest house, Bani Park): price not found, rating not found. Why: Offers budget-friendly accommodation for travelers.
Recommended: Rajputana Guest House. Trade-off: Offers a higher guest rating and home-cooked meals compared to Blue King, but at a slightly higher price.

Getting there and around:
- Road: 1177.6 km, 14 h 28 min (source: geoapify routing).
- Rail: 21 hours, ₹600 - ₹3,820 (estimate).
- Flight: 1h 40m, ₹8,741 - ₹34,861 (estimate).
- Local transport at destination: Auto-rickshaws, Ola/Uber, Jaipur Metro, City buses, Cycle-rickshaws.

Missing info:
- Mohan Restaurant: hours not found.
- Pink City: hours not found.
- Rooftop café: hours not found.
- Specific prices and ratings for Sainik Vishram grah.
```

## Current behavior and limitations

- **Output variance:** Output quality varies between runs; attractions can miss far-away places or include occasional odd or generic entries.
- **Single-chunk SSE delivery:** Because `fill_travel_times` post-processes missing `Travel:` lines after the supervisor finishes, the plan is sent as one SSE content event rather than token-by-token.
- **No auth or automated tests:** There is no user authentication and no automated test suite.

- **Research, not booking:** Hotel prices and rail, flight, and bus fares come from web research. There is no booking integration or live inventory check.
- **Data can be incomplete:** Opening hours, ratings, prices, and route times may be unavailable. The current backend has no separate final validation stage, automatic currency conversion, or full-trip budget calculator.
- **Weather has a limited horizon:** The weather tool retrieves the next five days of forecasts. Later travel dates require seasonal information.
- **Caching affects freshness:** First-turn cache keys use the trimmed, lowercase message text, without dates or prompt versions. Prompt edits do not invalidate existing entries. A cache hit also returns without saving that exchange to MongoDB; disable caching when reliable first-turn follow-up context is essential.

<details>
<summary><strong>Troubleshooting</strong></summary>

| Symptom | What to check |
| --- | --- |
| `OPENAI_API_KEY is missing from .env file` | Create `.env` at the repository root and provide the key before starting the API. |
| Database connection errors | Check `MONGODB_URI`, credentials, and network access. Use the appropriate hostname when running in Docker. |
| Tool results say “not available” | Check the relevant provider's key, quota, and returned error. |
| The same initial answer keeps appearing | Redis may be serving a cached response. Disable caching and restart the app while developing. |
| HTTP `429` | Wait for the per-IP request limit to reset. |
| Text appears all at once | Use an SSE-capable client; the curl examples use `-N` to disable client buffering. A cache hit is sent as one content event. |

</details>
