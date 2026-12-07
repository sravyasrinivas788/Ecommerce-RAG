import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

primary=ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=os.environ.get("GROQ_API_KEY"),
    timeout=30,
    max_retries=3,

)
fallback=ChatGoogleGenerativeAI(
    model="gemini-2.5-flash-lite",
    api_key=os.environ.get("GOOGLE_API_KEY"),
    timeout=30,
    max_retries=3,
)

llm=primary.with_fallbacks([fallback])

def call_llm(messages):
    return llm.invoke(messages)

if __name__ == "__main__":
    response = call_llm("What is the capital of France?")
    print(response.content)