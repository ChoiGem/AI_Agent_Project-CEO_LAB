from uuid import uuid4

from langgraph.runtime import Runtime

from domain import current_snapshot
from state_v3 import MissionContext, MissionState


def load_preference(state: MissionState, runtime: Runtime[MissionContext]):
    # TODO(Q4): 사용자별 Store에 선호를 저장·조회하고 새 미션의 체크포인트 필드를 초기화한다.
    namespace = ("v3_preferences", state["user_id"])

    if state.get("preferred"):
        runtime.store.put(namespace, "profile", {"preference": state["preferred"]})

    item = runtime.store.get(namespace, "profile")
    preference = item.value["preference"] if item else ""
    operation_id = str(uuid4())
    
    return {
        "preference": preference,
        "operation_id": operation_id,
        "baseline": current_snapshot(),
        "decision": "",
        "result": "",
    }