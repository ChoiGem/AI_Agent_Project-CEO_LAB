import json

from langgraph.runtime import Runtime

from domain import SCENARIO, choose_option
from state_v3 import MissionContext, MissionState


def summarize(state: MissionState, runtime: Runtime[MissionContext]):
    # TODO(Q2): 두 보고서와 선호·옵션을 총괄에게 넘기고 허용된 옵션만 반환한다.
    payload = json.dumps({
        "request": state["request"],
        "event": SCENARIO["event"],
        "preference": state.get("preference", ""),
        "report_A": state["expert_a"],
        "report_B": state["expert_b"],
        "options": SCENARIO["options"],
    }, ensure_ascii=False)

    result = runtime.context["supervisor"](payload)

    option_id = result["option_id"]
    if not choose_option(option_id):
        option_id = SCENARIO["recommended"] # SCENARIO의 추천 옵션으로 사용

    return {"proposal": result["summary"], "option_id": option_id}