from langchain.agents import create_agent

from app.config.settings import ChatOpenAI_LLM
from app.config.prompts import DESTINATION_AGENT_PROMPT
from app.tools.places import web_research, geocode_location, search_places
from app.tools.weather import get_current_weather, get_weather_forecast

tools = [web_research, geocode_location, search_places, get_current_weather, get_weather_forecast]

destinations_agent = create_agent(
    model=ChatOpenAI_LLM,
    tools=tools,
    system_prompt=DESTINATION_AGENT_PROMPT,
)