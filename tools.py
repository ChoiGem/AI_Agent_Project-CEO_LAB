from storage import load_data, save_data


def success(**data):
    return {"ok": True, "data": data}


def failure(code, message):
    return {"ok": False, "error": {"code": code, "message": message}}


def find(records, record_id):
    return next((record for record in records if record["id"] == record_id), None)


def valid_text(value):
    return isinstance(value, str) and bool(value.strip())


def valid_amount(value):
    return type(value) is int and value >= 0


def next_id(records, prefix):
    used = {record["id"] for record in records}
    number = 1
    while f"{prefix}-{number:03d}" in used:
        number += 1
    return f"{prefix}-{number:03d}"


def get_company_budget(company_id: str) -> dict:
    """회사 이름과 가용 예산을 조회한다."""
    # TODO(Q1): 회사 ID로 검색해 회사명과 가용 예산을 조회한다.
    # raise NotImplementedError("get_company_budget 구현 필요")
    

    return {}


def calculate_budget(company_id: str, estimated_cost: int) -> dict:
    """예상 비용을 반영한 잔액과 집행 가능 여부를 계산한다."""
    # TODO(Q2): 예상 잔액과 집행 가능 여부를 계산하고 예산은 유지한다.
    raise NotImplementedError("calculate_budget 구현 필요")


def create_task(company_id: str, title: str, priority: str) -> dict:
    """회사에 TODO 업무를 등록한다. 우선순위는 LOW, MEDIUM, HIGH다."""
    # TODO(Q3): 회사·제목·우선순위를 확인한 뒤 TODO 업무를 추가한다.
    raise NotImplementedError("create_task 구현 필요")


DOMAIN_TOOLS = (get_company_budget, calculate_budget, create_task)
