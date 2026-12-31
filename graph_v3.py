from langgraph.graph import END, START, StateGraph

from nodes.approval import execute_approved, reject_change, request_approval, route_approval
from nodes.memory import load_preference
from nodes.specialists import report_a, report_b
from nodes.supervisor import summarize
from state_v3 import MissionContext, MissionState


def build_graph(checkpointer, store):
    # TODO(Q2): 가져온 노드와 엣지를 이어 그래프를 구성한다. 승인 분기와 체크포인터·Store도 연결한다.
    graph = StateGraph(MissionState, context_schema=MissionContext)

    graph.add_node("load", load_preference)
    graph.add_node("report_a", report_a)
    graph.add_node("report_b", report_b)
    graph.add_node("summarize", summarize)
    graph.add_node("request_approval", request_approval)
    graph.add_node("approve", execute_approved)
    graph.add_node("reject", reject_change)

    graph.add_edge(START, "load")
    graph.add_edge("load", "report_a")
    graph.add_edge("report_a", "report_b")
    graph.add_edge("report_b", "summarize")
    graph.add_edge("summarize", "request_approval")
    graph.add_conditional_edges("request_approval", route_approval, {
        "approve": "approve", "reject": "reject", "again": "request_approval",})
    graph.add_edge("approve", END)
    graph.add_edge("reject", END)

    return graph.compile(checkpointer=checkpointer, store=store)
