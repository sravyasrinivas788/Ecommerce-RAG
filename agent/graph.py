from langgraph.graph import StateGraph,START,END
from agent.graph_state import RouterState
from agent.nodes import(
    guard_input, contextualize_query, classify_intent, check_cache, retrieve,
    check_escalate, generate_answer, validate_output, maybe_write_cache, respond,

)
from agent.checkpointer import get_checkpointer

def route_after_guard(state):
    return "end" if state.get("rejected") else "continue"

def build_graph():
    builder=StateGraph(RouterState)
    builder.add_node("guard_input",guard_input)
    builder.add_node("contextualize_query",contextualize_query)
    builder.add_node("classify_intent",classify_intent)
    builder.add_node("check_cache",check_cache)
    builder.add_node("retrieve",retrieve)
    builder.add_node("check_escalate", check_escalate)
    builder.add_node("generate_answer", generate_answer)
    builder.add_node("validate_output", validate_output)
    builder.add_node("maybe_write_cache", maybe_write_cache)
    builder.add_node("respond", respond)

    builder.add_edge(START,"guard_input")
    builder.add_conditional_edges("guard_input",route_after_guard,{"end":END,"continue":"contextualize_query"})
    builder.add_edge("contextualize_query","classify_intent")
    builder.add_edge("classify_intent","check_cache")
    builder.add_edge("check_cache","retrieve")
    builder.add_edge("retrieve","check_escalate")
    builder.add_edge("check_escalate","generate_answer")
    builder.add_edge("generate_answer", "validate_output")
    builder.add_edge("validate_output", "maybe_write_cache")
    builder.add_edge("maybe_write_cache", "respond")
    builder.add_edge("respond", END)
    checkpointer=get_checkpointer()
    return builder.compile(checkpointer=checkpointer)

graph=build_graph()
    


    
