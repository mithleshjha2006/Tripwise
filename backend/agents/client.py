from langchain_groq import ChatGroq
from backend.core.config import settings
from groq import Groq


llm = ChatGroq(model=settings.GROQ_MODEL,
            api_key=settings.GROQ_API_KEY,
            temperature=0.2,
            max_retries=2,
            max_tokens=1024)

groq_client = Groq(api_key=settings.GROQ_API_KEY)
