from deepagents import CompiledSubAgent, create_deep_agent

from app.config.settings import ChatOpenAI_LLM
from app.config.prompts import SUPERVISOR_PROMPT
from app.agents.destination import destinations_agent
from app.agents.itinerary import itinerary_agent
from app.agents.accommodation import accommodation_agent
from app.agents.transport import transport_agent

subagents = [
    CompiledSubAgent(
        name="destination-researcher",
        description="Researches a destination: visa, safety, best season, weather, and top attractions. Call this first.",
        runnable=destinations_agent,
    ),
    CompiledSubAgent(
        name="itinerary-planner",
        description="Builds a day-by-day itinerary. Needs the destination, number of days, interests, and the destination researcher output.",
        runnable=itinerary_agent,
    ),
    CompiledSubAgent(
        name="accommodation-finder",
        description="Suggests places to stay by budget and area. Needs the destination, nights, travelers, and budget.",
        runnable=accommodation_agent,
    ),
    CompiledSubAgent(
        name="transport-advisor",
        description="Suggests how to travel from the origin to the destination and how to get around locally. Needs the origin and destination.",
        runnable=transport_agent,
    ),
]

def build_supervisor(checkpointer=None):
    return create_deep_agent(
        model=ChatOpenAI_LLM,
        system_prompt=SUPERVISOR_PROMPT,
        subagents=subagents,
        checkpointer=checkpointer,
    )


supervisor = build_supervisor()