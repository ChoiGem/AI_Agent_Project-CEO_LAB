# CEO LAB [V3] Multi-Agent

시장 담당과 재무 담당의 보고서를 총괄(Supervisor)이 비교해 대안을 제안하고, 사용자가 승인해야만 업무 데이터를 바꾸는 LangGraph 기반 멀티 에이전트입니다. V1의 업무 도구와 V2의 문서 검색을 그대로 사용합니다.

## 구현 내용

### 미션 흐름 (`graph_v3.py`)

```
START → load → report_a → report_b → summarize → request_approval
        선호     시장        재무        총괄          승인 대기

request_approval ──(approve)──→ approve → END
          ↑  │  └──(reject)──→ reject → END
          └──┘
     (edit: 옵션을 바꾸고 다시 승인 대기)
```

### 담당자와 총괄 (`nodes/specialists.py`, `nodes/supervisor.py`)

| 역할 | 하는 일 | 연결한 도구 |
|---|---|---|
| 시장 담당 | 빠른 검증 방법과 제출할 정보 확인 | `search_documents` |
| 재무 담당 | 가용 예산, 예상 잔액, 축소안 검토 기준 확인 | `get_company_budget`, `calculate_budget`, `search_documents` |
| 총괄 | 두 보고서와 선호를 비교해 옵션 하나를 제안 | 없음 |

- 담당자에게는 `scenario_v3.json`에 지정한 읽기 전용 도구만 연결합니다. 데이터를 바꾸는 `create_task`는 연결하지 않습니다.
- 총괄이 목록에 없는 옵션을 답하면 추천 옵션(`pilot`)으로 바꿉니다.

### 승인 (`nodes/approval.py`)

| 옵션 | 승인하면 |
|---|---|
| `pilot` | 잠재 고객 5명 인터뷰 업무 1건 등록, 예산 유지 |
| `survey` | 가상 시장조사 비용 250만 원 집행, 거래 1건 기록 |

- `interrupt`로 멈춰 제안, 선택된 옵션, 전체 옵션을 보여 줍니다. 승인 전과 거절 시에는 데이터를 바꾸지 않습니다.
- 대기 중에 업무 데이터가 바뀌면 저장하지 않고 새 미션을 안내합니다.
- 미션마다 `operation_id`를 기록해 같은 승인을 두 번 적용하지 않습니다.

### 상태와 선호 저장 (`run_v3.py`, `nodes/memory.py`)

| 저장소 | 저장하는 것 | 구분 기준 |
|---|---|---|
| `InMemorySaver` | 미션 진행 상태와 승인 대기 | 사용자 + 스레드 |
| `InMemoryStore` | 사용자 선호 | 사용자 |

같은 사용자의 새 스레드에는 저장한 선호가 이어지고, 다른 사용자에게는 전달되지 않습니다.

### 문서 검색 (`rag.py`, V2)

```
질문 → 벡터 검색 + BM25 → RRF로 순위 합산 → Cross-Encoder 리랭킹 → 상위 3개 근거
```

- **청크 생성**: `documents/`의 PDF, CSV, 마크다운을 298개 청크로 나누고 `source`, `page`, `chunk_id`를 기록합니다. `SOURCES.md`는 제외합니다.
- **하이브리드 검색**: Chroma 벡터 검색과 BM25에서 각각 최대 6개를 찾아 순위 점수(RRF)를 더합니다. BM25는 Kiwi 형태소 분석기로 한국어를 나눕니다.
- **리랭킹**: `BAAI/bge-reranker-v2-m3`가 질문과 청크를 함께 읽어 점수를 매깁니다. CPU에서 실행합니다.

`page`의 뜻은 파일 형식마다 다르며 모두 1부터 시작합니다.

| 형식 | 청크 기준 | `page` |
|---|---|---|
| PDF | 페이지별로 최대 500자, 100자 겹침 | 페이지 번호 |
| CSV | 한 행 | 데이터 행 번호 |
| 마크다운 | 제목 구역별로 최대 500자, 100자 겹침 | 구역 순서 |

### 재검색 (`search_flow.py`, V2)

```
search → assess ──(근거 있음)──→ found
  ↑        ├──(새 검색어 있음)──→ rewrite ─┐
  │        └──(그 외)──→ insufficient      │
  └────────────────────────────────────────┘
```

근거가 부족하면 새 검색어로 한 번만 더 검색합니다. 검색어가 같거나 두 번째도 실패하면 `insufficient`로 끝냅니다.

### 답변 검증 에이전트 (`agent_v2.py`, V2)

```
START → model ──(도구 호출)──→ tools → model
          ├──(문서를 검색한 답변)──→ capture → validate
          └──(그 외)──→ finish → END

validate ──(통과)──→ finish → END
          ├──(첫 실패)──→ revise → validate
          └──(두 번째 실패)──→ unverified → END
```

- 답변의 출처가 실제 검색 결과에 있는지 코드로 확인한 뒤, 내용이 근거와 맞는지 모델이 판단합니다.
- 수정 단계는 도구를 연결하지 않은 모델을 사용하므로 업무 도구를 다시 실행하지 않습니다.

### 업무 도구 (`tools.py`, V1)

| 함수 | 동작 | 실패 |
|---|---|---|
| `get_company_budget(company_id)` | 회사 ID·이름·가용 예산 반환 (읽기 전용) | 없는 회사 → `NOT_FOUND` |
| `calculate_budget(company_id, estimated_cost)` | 가용 예산·예상 비용·예상 잔액·집행 가능 여부(`is_execution`) 반환. 실제 예산은 변경하지 않음 | 음수·정수가 아닌 금액(`bool` 포함) → `INVALID_INPUT`, 없는 회사 → `NOT_FOUND` |
| `create_task(company_id, title, priority)` | 새 ID(`TASK-00N`)로 `TODO` 업무를 추가하고 `data/state.json`에 저장 | 빈 제목·허용 외 우선순위(`LOW`/`MEDIUM`/`HIGH` 외) → `INVALID_INPUT`, 없는 회사 → `NOT_FOUND` |

모든 도구는 성공 시 `{"ok": True, "data": {...}}`, 실패 시 `{"ok": False, "error": {"code", "message"}}` 형식으로 반환합니다.

## 실행

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-v2.txt -r requirements-v3.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }   # .env에 OPENAI_API_KEY 입력
python storage.py   # 초기 데이터로 복원
python run_v3.py
```

첫 문서 검색 때 리랭커 약 2.3GB를 내려받습니다. V1 에이전트는 `python main.py`, V2 에이전트는 `python run_v2.py`로 실행합니다.

`user1`은 사용자 ID, `t1`은 스레드 ID입니다.

| 명령 | 동작 |
|---|---|
| `start user1 t1` | 선호와 요청을 입력하고 새 미션 시작 |
| `show user1 t1` | 보고서와 승인 대기 중인 제안 조회 |
| `approve user1 t1` | 선택된 옵션을 승인하고 저장 |
| `reject user1 t1` | 거절하고 데이터 유지 |
| `edit user1 t1 survey` | 옵션을 바꾸고 다시 승인 대기 |
| `quit` | 종료 |

## 알려진 한계

- 프로그램을 종료하면 승인 대기 상태와 사용자 선호가 사라집니다. 승인해 저장한 데이터는 `data/state.json`에 남습니다.
- `edit`로 옵션을 바꿔도 총괄의 제안 설명은 처음 내용 그대로입니다. 승인할 옵션은 `selected`로 확인합니다.
- V3의 보고서와 제안에는 V2의 답변 검증을 적용하지 않습니다.
- V2의 답변 검증은 틀린 내용은 잡지만 빠진 내용은 잡지 못합니다.

## 문서

| 문서 | 내용 |
|---|---|
| [EVALUATION_V3.md](guides/EVALUATION_V3.md), [GUIDE_V3.md](guides/GUIDE_V3.md) | V3 평가 사례와 과제 안내 |
| [documents/SOURCES.md](documents/SOURCES.md) | 실습 문서 구성과 출처 |
| [EVALUATION_V2.md](guides/EVALUATION_V2.md), [GUIDE_V2.md](guides/GUIDE_V2.md) | V2 평가 사례와 과제 안내 |
| [EVALUATION_V1.md](guides/EVALUATION_V1.md), [GUIDE_V1.md](guides/GUIDE_V1.md) | V1 평가 사례와 과제 안내 |
