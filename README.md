# CEO LAB [V2] RAG Agent

회사 예산 조회, 잔액 계산, 업무 등록을 하는 V1 도구 에이전트에 문서 검색(RAG)과 답변 검증을 더한 LangGraph 기반 에이전트입니다. 정책과 조사 기준은 문서에서 찾아 출처와 함께 답합니다.

## 구현 내용

### 문서 검색 (`rag.py`)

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

### 재검색 (`search_flow.py`)

```
search → assess ──(근거 있음)──→ found
  ↑        ├──(새 검색어 있음)──→ rewrite ─┐
  │        └──(그 외)──→ insufficient      │
  └────────────────────────────────────────┘
```

근거가 부족하면 새 검색어로 한 번만 더 검색합니다. 검색어가 같거나 두 번째도 실패하면 `insufficient`로 끝냅니다.

### 에이전트 (`agent_v2.py`)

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
python -m pip install -r requirements-v2.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }   # .env에 OPENAI_API_KEY 입력
python storage.py   # 초기 데이터로 복원
python run_v2.py
```

첫 문서 검색 때 리랭커 약 2.3GB를 내려받습니다. V1 에이전트는 `python main.py`로 실행합니다.

요청 예시:

- `시장조사 사전 검토 기준 금액은 얼마야?`
- `COMP-001에서 시장조사 250만 원을 계획하면 소규모 안도 비교해야 해?`
- `COMP-001에 시장조사 업무 HIGH로 등록해줘`

## 알려진 한계

답변 검증은 틀린 내용은 잡지만 빠진 내용은 잡지 못합니다.

## 문서

| 문서 | 내용 |
|---|---|
| [EVALUATION_V2.md](EVALUATION_V2.md) | V2 평가 사례 |
| [GUIDE_V2.md](GUIDE_V2.md) | V2 과제 안내 |
| [documents/SOURCES.md](documents/SOURCES.md) | 실습 문서 구성과 출처 |
| [EVALUATION_V1.md](EVALUATION_V1.md), [GUIDE_V1.md](GUIDE_V1.md) | V1 평가 사례와 과제 안내 |
