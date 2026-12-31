from langgraph.types import interrupt

from domain import SCENARIO, apply_approved, choose_option
from state_v3 import MissionState


def request_approval(state: MissionState):
    # TODO(Q5): interrupt로 작업을 멈추고 승인·거절·수정 응답을 분기한다.
    response = interrupt({
        "proposal": state["proposal"], # 총괄에 대한 설명
        "selected": state["option_id"], # 현재 선택된 option_id
        "options": SCENARIO["options"], # 전체 선택지
    })

    if response["decision"] == "edit":
        if choose_option(response["option_id"]): # 사용자가 입력한 ID
            return {"decision": "again", "option_id": response["option_id"]}
        return {"decision": "again"} # 없는 ID면 기존 선택 유지

    return {"decision": response["decision"]}


def route_approval(state: MissionState):
    return state["decision"]


def execute_approved(state: MissionState):
    # TODO(Q5): 확정된 옵션과 미션 ID·원본 상태로 승인 작업을 적용한다.
    option = choose_option(state["option_id"])
    result = apply_approved(option, state["operation_id"], state["baseline"])
    return {"result": result}


def reject_change(state: MissionState):
    return {"result": "거절했습니다. 업무 데이터는 변경하지 않았습니다."}
