# Example Langflow Research Workflow
# Export this from Langflow and save to flows/research.py

from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import START, StateGraph, MessagesState

# Research agent prompt
RESEARCH_PROMPT = """You are a research assistant that helps users gather and analyze information.

For each query:
1. Break down the research question into sub-topics
2. Search for relevant information on each sub-topic
3. Synthesize findings into a comprehensive response
4. Cite your sources

Be thorough but concise. Focus on accuracy and relevance."""

llm = ChatOpenAI(
    model="gpt-4o",
    temperature=0.3,
)


def call_model(state: MessagesState):
    """Process messages with research focus"""
    messages = state["messages"]
    response = llm.invoke(messages)
    return {"messages": [response]}


# Build research graph
workflow = StateGraph(MessagesState)
workflow.add_node("call_model", call_model)
workflow.add_edge(START, "call_model")
flow = workflow.compile()