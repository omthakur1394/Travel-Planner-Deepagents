from langchain.agents import create_agent

from app.config.settings import ChatOpenAI_LLM
from app.config.prompts import TRANSPORT_AGENT_PROMPT
from app.tools.maps import get_route
from app.tools.flights import search_transport_options
from app.tools.places import web_research

tools = [get_route, search_transport_options, web_research]

transport_agent = create_agent(
    model=ChatOpenAI_LLM,
    tools=tools,
    system_prompt=TRANSPORT_AGENT_PROMPT,
)