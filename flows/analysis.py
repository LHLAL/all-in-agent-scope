# Example Langflow Analysis Workflow
# Export this from Langflow and save to flows/analysis.py

from langchain_openai import ChatOpenAI
from langgraph.graph import START, StateGraph, MessagesState

llm = ChatOpenAI(
    model="gpt-4o",
    temperature=0.5,
)


def call_model(state):
    """Process analysis request"""
    messages = state.get("messages", [])
    response = llm.invoke(messages)
    return {"messages": [response]}


workflow = StateGraph(MessagesState)
workflow.add_node("call_model", call_model)
workflow.add_edge(START, "call_model")
flow = workflow.compile()