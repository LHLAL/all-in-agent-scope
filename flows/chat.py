# Example Langflow workflow
# This file should be exported from Langflow

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import START, StateGraph, MessagesState

# Configure LLM
llm = ChatOpenAI(
    model="gpt-4o",
    temperature=0.7,
)


def call_model(state: MessagesState):
    """Call the LLM with messages"""
    messages = state["messages"]
    response = llm.invoke(messages)
    return {"messages": [response]}


# Build graph
workflow = StateGraph(MessagesState)
workflow.add_node("call_model", call_model)
workflow.add_edge(START, "call_model")
flow = workflow.compile()