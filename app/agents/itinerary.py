from langchain.agents import create_agent

from app.config.settings import ChatOpenAI_LLM
from app.config.prompts import ITINERARY_AGENT_PROMPT
from app.tools.places import search_places, nearby_places, place_details, enrich_places
from app.tools.maps import get_route

tools = [search_places, nearby_places, place_details, enrich_places, get_route]

itinerary_agent = create_agent(
    model=ChatOpenAI_LLM,
    tools=tools,
    system_prompt=ITINERARY_AGENT_PROMPT,
)