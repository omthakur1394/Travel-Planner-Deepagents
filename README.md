# Travel Planner Multi-Agent API

A multi-agent travel planning backend built with **FastAPI**, **LangChain**, and **DeepAgents** (`create_deep_agent`), featuring SSE streaming, MongoDB conversation memory, Redis response caching, per-IP rate limiting, and LangSmith observability.

## Architecture

1. **Supervisor Agent** (`app/agents/supervisor.py`) orchestrates 4 specialist subagents:
   - **Destination Researcher** (`app/agents/destination.py`): Visa rules, safety, best season, weather, and top attractions.
   - **Itinerary Planner** (`app/agents/itinerary.py`): Area-grouped day-by-day plans and travel times.
   - **Accommodation Finder** (`app/agents/accommodation.py`): Budget-matched stays and area recommendations.
   - **Transport Advisor** (`app/agents/transport.py`): Road, rail, flight, bus, and local transport options.
2. **Execution Flow**: `destination-researcher` runs first; `itinerary-planner`, `accommodation-finder`, and `transport-advisor` then run in parallel.
3. **External Tools** (`app/tools/`):
   - **Geoapify**: Geocoding, places search, nearby places, place details, and road routing (`places.py`, `maps.py`, `hotels.py`).
   - **Tavily**: Web research for visas, safety, stay estimates, transport estimates, and place highlights (`places.py`, `hotels.py`, `flights.py`).
   - **OpenWeather**: Current weather and 5-day forecasts (`weather.py`).

## Features

- **SSE Streaming (`POST /plan`)**: Streams the supervisor's final plan in real time using `supervisor.astream(..., stream_mode="messages")`.
- **Multi-Turn Memory**: Uses `MongoDBSaver` (`langgraph-checkpoint-mongodb`) keyed by `thread_id` so users can ask follow-up questions.
- **Redis Caching (`app/cache.py`)**: Caches first-turn `/plan` responses in Redis (`travel:plan:<sha256>`) with configurable `CACHE_TTL` to reduce latency and LLM/API costs.
- **Rate Limiting**: Limits `POST /plan` to `3/minute` per IP via `slowapi`.
- **CORS**: Open CORS (`*`) enabled for frontend integration.
- **Observability**: LangSmith tracing support via `.env`.

## Project Structure

```text
Travel-planner/
├── app/
│   ├── agents/
│   │   ├── accommodation.py
│   │   ├── destination.py
│   │   ├── itinerary.py
│   │   ├── supervisor.py
│   │   └── transport.py
│   ├── config/
│   │   ├── prompts.py
│   │   └── settings.py
│   ├── tools/
│   │   ├── flights.py
│   │   ├── hotels.py
│   │   ├── maps.py
│   │   ├── places.py
│   │   └── weather.py
│   ├── cache.py
│   └── main.py
├── Dockerfile
├── requirements.txt
└── .env.example
```

## Setup & Run Locally

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment variables** in `.env`:
   ```env
   OPENAI_API_KEY=your_openai_api_key
   GEOAPIFY_API_KEY=your_geoapify_api_key
   TAVILY_API_KEY=your_tavily_api_key
   OPENWEATHER_API_KEY=your_openweather_api_key
   MONGODB_URI=mongodb://localhost:27017
   MONGODB_DB=travel_planner
   REDIS_URL=redis://localhost:6379
   CACHE_ENABLED=true
   CACHE_TTL=86400
   LANGSMITH_API_KEY=your_langsmith_api_key
   LANGSMITH_TRACING=true
   LANGSMITH_PROJECT=Travel_Planner
   ```

3. **Start the FastAPI server**:
   ```bash
   uvicorn app.main:app --reload
   ```

## Run with Docker

```bash
docker build -t travel-planner .
docker run -p 8000:8000 --env-file .env travel-planner
```

## API Usage

### `POST /plan`

Streams Server-Sent Events (`text/event-stream`).

**Request body:**
```json
{
  "message": "Plan a 3 day trip to Jaipur from Pune. 2 travelers, moderate budget, interests: forts and food. I'm an Indian citizen.",
  "thread_id": "user-session-1"
}
```

**Streamed response chunks:**
```text
data: {"content": "..."}

data: [DONE]
```
