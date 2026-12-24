# CEO LAB [V1] Tool Agent

회사 가용 예산을 조회하고, 예상 비용에 따른 잔액을 계산하고, 업무를 등록하는 LangGraph 기반 도구 에이전트입니다.

## 구현 내용

### 도구 (`tools.py`)

| 함수 | 동작 | 실패 |
|---|---|---|
| `get_company_budget(company_id)` | 회사 ID·이름·가용 예산 반환 (읽기 전용) | 없는 회사 → `NOT_FOUND` |
| `calculate_budget(company_id, estimated_cost)` | 가용 예산·예상 비용·예상 잔액·집행 가능 여부(`is_execution`) 반환. 실제 예산은 변경하지 않음 | 음수·정수가 아닌 금액(`bool` 포함) → `INVALID_INPUT`, 없는 회사 → `NOT_FOUND` |
| `create_task(company_id, title, priority)` | 새 ID(`TASK-00N`)로 `TODO` 업무를 추가하고 `data/state.json`에 저장 | 빈 제목·허용 외 우선순위(`LOW`/`MEDIUM`/`HIGH` 외) → `INVALID_INPUT`, 없는 회사 → `NOT_FOUND` |

모든 도구는 성공 시 `{"ok": True, "data": {...}}`, 실패 시 `{"ok": False, "error": {"code", "message"}}` 형식으로 반환합니다.

### 에이전트 (`agent.py`)

```
START → agent ──(tool_calls 있음)──→ tools ─┐
          ↑  └──(tool_calls 없음)──→ END    │
          └─────────────────────────────────┘
```

- 세 도메인 함수를 `tool()`로 감싸 `ChatOpenAI`에 `bind_tools`로 연결
- `agent` 노드: 시스템 프롬프트 + 대화 메시지로 모델 호출
- `tools_condition`으로 도구 실행 또는 종료를 분기하고, 도구 실행 후 다시 모델 호출

## 실행

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }   # .env에 OPENAI_API_KEY 입력
python storage.py   # 초기 데이터로 복원
python main.py
```

요청 예시: `COMP-001 예산 알려줘`, `COMP-001에 150만원 쓰면 얼마 남아?`, `COMP-001에 시장조사 업무 HIGH로 등록해줘`

테스트 사례는 [EVALUATION_V1.md](EVALUATION_V1.md)를 참고하세요.
