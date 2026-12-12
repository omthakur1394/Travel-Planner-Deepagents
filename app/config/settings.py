import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv(override=True)

GEOAPIFY_API_KEY = os.getenv("GEOAPIFY_API_KEY")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY is missing from .env file")

ChatOpenAI_LLM = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0,
    api_key=OPENAI_API_KEY
)

Supervisor_LLM = ChatOpenAI(
    model="gpt-6-luna",
    reasoning_effort="low",
    use_responses_api=True,
    api_key=OPENAI_API_KEY
)