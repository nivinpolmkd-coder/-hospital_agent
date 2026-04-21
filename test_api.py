from dotenv import load_dotenv
import os

from langchain_groq import ChatGroq

# load your .env file

load_dotenv()

#initialize the groq model

model = ChatGroq (
    model = "llama-3.1-8b-instant",              # Groq model
    api_key = os.getenv("GROQ_API_KEY"),    # must match your .env file
)

# simple test prompt ("like say hello")

prompt = "say hello"

# send the message to Groq 

response = model.invoke(prompt)

# print the result

print ("Groke response")
print (response.content)