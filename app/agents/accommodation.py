from langchain.agents import create_agent

from app.config.settings import ChatOpenAI_LLM
from app.config.prompts import ACCOMMODATION_AGENT_PROMPT
from app.tools.hotels import search_hotels, get_stay_info
from app.tools.places import web_research

tools = [search_hotels, get_stay_info, web_research]

accommodation_agent = create_agent(
    model=ChatOpenAI_LLM,
    tools=tools,
    system_prompt=ACCOMMODATION_AGENT_PROMPT,
)