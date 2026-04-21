from datetime import datetime

from dotenv import load_dotenv
import os

from langchain_core.tools import tool
from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq


# Load your API key
load_dotenv()


# 1) Define your tool: get_current_time
@tool
def get_current_time():
    """Return the current date and time."""
    now = datetime.now()
    return now.strftime("%Y-%m-%d %H:%M:%S")


# 2) Tell the model about the tool
tools = [get_current_time]

model = ChatGroq(
    model="llama-3.1-8b-instant",
    api_key=os.getenv("GROQ_API_KEY"),
)

# Bind the tools to the model
model_with_tools = model.bind_tools(tools)


# 3) Simple chat loop with every step printed
while True:
    user_input = input("\nYou: ").strip()
    if user_input.lower() in ["quit", "exit"]:
        print("Bye!")
        break

    # Send user message + let the model call tools
    messages = [HumanMessage(content=user_input)]
    response = model_with_tools.invoke(messages)

    # 1. What Groq said / thought
    print("\n--- STEP 1: WHAT GROK SAID ---")
    if response.content:
        print("Groq says:", response.content)
    else:
        print("Groq returned no visible text (only tool calls).")

    # 2. What tool it called
    print("\n--- STEP 2: WHAT TOOL IT CALLED ---")
    if response.tool_calls:
        for call in response.tool_calls:
            print("Tool called:", call["name"])
            print("Tool input:", call["args"])

            # 3. What tool returned
            print("\n--- STEP 3: WHAT TOOL RETURNED ---")
            tool_result = get_current_time.invoke(call["args"])
            print("Tool returned:", tool_result)

            # Do NOT call model_with_tools.invoke again
            # (to avoid the 'tool_call_id' bug for now)
    else:
        print("No tool was called by Groq.")