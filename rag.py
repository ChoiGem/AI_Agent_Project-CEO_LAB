import json
import threading

from search_flow import build_search_graph
from pathlib import Path

from langchain_core.tools import tool
from langchain_chroma import Chroma
from langchain_community.cross_encoders import HuggingFaceCrossEncoder
from langchain_community.document_loaders import CSVLoader,PyPDFLoader
from langchain_community.retrievers import BM25Retriever
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter, MarkdownHeaderTextSplitter
from kiwipiepy import Kiwi

DOCUMENTS = Path(__file__).resolve().parent / "documents"
EMBEDDING_MODEL = "text-embedding-3-small"
RERANK_MODEL = "BAAI/bge-reranker-v2-m3"
SPLITTER = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=100)
MD_SPLITTER = MarkdownHeaderTextSplitter(
    [("#", "h1"), ("##", "h2"), ("###", "h3")], strip_headers=False
)
KIWI = Kiwi()



def load_pdf(path): # pdf는 chunk 크기 500자에 overlap 100자 기준
    pages = PyPDFLoader(str(path)).load()
    for page in pages:
        page.metadata["page"] += 1   # PyPDFLoader의 page는 0부터 → 1부터
    return SPLITTER.split_documents(pages)

def load_csv(path): # csv는 한 행에 한 chunk
    rows = CSVLoader(str(path), encoding="utf-8").load()
    for row in rows:
        row.metadata["page"] = row.metadata["row"] + 1 # CSVLoader도 0부터 세서 바꿔줌
    return rows

def load_markdown(path): # 헤더 별로 chunk 하나, 500자 넘기면 쪼개짐(overlap 100자)
    sections = MD_SPLITTER.split_text(path.read_text(encoding="utf-8"))
    for number, section in enumerate(sections, 1):
        section.metadata["page"] = number
    return SPLITTER.split_documents(sections)

LOADERS = {".pdf": load_pdf, ".csv": load_csv, ".md": load_markdown} # 확장자 to 로더 변환 딕셔너리

def load_chunks(directory=DOCUMENTS):
    """문서들을 청크로 나누고 출처·페이지·청크 ID를 붙인다."""
    # TODO(Q1): PDF를 페이지별로 읽고 청크를 나눈 뒤 source, page, chunk_id를 채운다.
    chunks = []

    for path in sorted(Path(directory).iterdir()): # 하위 파일과 폴더 객체를 하나씩(정렬은 순서 보장을 위해)
        loader = LOADERS.get(path.suffix.lower()) # 형식에 맞는 함수 가져오기

        if loader is None or path.name == "SOURCES.md": # 자료 출처 정보는 제외
            continue

        for i, doc in enumerate(loader(path)): # 반환된 list를 for문 돌리기 -> metadata 주입
            doc.metadata = {
                "source": path.name,
                "page": doc.metadata["page"],
                "chunk_id": f"{path.name}-{i}",
            }
            chunks.append(doc)

    return chunks



def tokenize(text):
    return [token.form for token in KIWI.tokenize(text)]

def build_index(directory=DOCUMENTS, embeddings=None):
    chunks = load_chunks(directory)
    ids = [doc.metadata["chunk_id"] for doc in chunks]
    vector = Chroma.from_documents(
        chunks, embedding=embeddings if embeddings is not None else OpenAIEmbeddings(model=EMBEDDING_MODEL),
        ids=ids, collection_name="course_v2",
    )
    keyword = BM25Retriever.from_documents(chunks, k=min(6, len(chunks)), preprocess_func=tokenize)
    return vector.as_retriever(search_kwargs={"k": min(6, len(chunks))}), keyword



def rrf(rankings, k=60):
    scores, docs = {}, {}

    for ranking in rankings: # vector 순위 -> bm25 순위로 for문
        for rank, doc in enumerate(ranking, 1):
            chunk_id = doc.metadata["chunk_id"]
            scores[chunk_id] = scores.get(chunk_id, 0) + 1 / (k + rank) # 점수 누적
            docs[chunk_id] = doc # 원문 저장

    # 점수가 높은 순으로 원문 리스트 반환
    return [docs[chunk_id] for chunk_id in sorted(scores, key=scores.get, reverse=True)]

def hybrid_search(query, vector, keyword):
    """두 순위를 역순위 점수로 합치고 청크 ID 기준 중복을 제거한다."""
    # TODO(Q2): 두 검색기의 결과를 청크 ID로 합치고 순위 점수가 높은 후보를 정렬한다.
    return rrf([vector.invoke(query), keyword.invoke(query)])



def get_score(pair):  # (점수, 문서) 쌍에서 점수만 꺼냄
    return pair[0]

def rerank(query, candidates, ranker, limit=3):
    """Cross-Encoder 점수로 재정렬하고 근거와 출처를 반환한다."""
    # TODO(Q3): 질문·청크 쌍을 점수화하고 text, source, page가 담긴 상위 근거를 반환한다.
    # (질문, 본문) 쌍마다 점수 계산, ranker는 허깅페이스 모델 -> 위의 'RERANK_MODEL'
    scores = ranker.score([(query, doc.page_content) for doc in candidates])

    # 점수랑 문서 묶은 뒤에 점수 높은순 정렬
    pairs = list(zip(scores, candidates))
    ranked = sorted(pairs, key=get_score, reverse=True)

    # 상위 limit개를 딕셔너리로 반환
    return [
        {"text": doc.page_content, "source": doc.metadata["source"], "page": doc.metadata["page"]}
        for score, doc in ranked[:limit]
    ]



def build_search_tool(review, directory=DOCUMENTS):
    @tool
    def search_documents(query: str) -> str:
        """프로젝트 문서에서 정책, 규정, 조사 가이드, 인터뷰·설문 응답, 상품 FAQ의 근거와 위치를 검색한다.

        query는 사용자 질문의 표현을 그대로 쓰고, 질문에 없는 조건이나 추측한 용어는 넣지 않는다."""
        nonlocal index, ranker
        with lock:  # 병렬 첫 검색이 인덱스를 동시에 만들지 않도록 한다.
            if index is None:
                index = build_index(directory)
            if ranker is None:
                ranker = HuggingFaceCrossEncoder(
                    model_name=RERANK_MODEL, model_kwargs={"device": "cpu"}
                )
        vector, keyword = index

        def retrieve(question):
            return rerank(question, hybrid_search(question, vector, keyword), ranker)

        # TODO(Q4): build_search_graph(retrieve, review)를 만들고 invoke 결과의 result를 JSON으로 반환한다.
        # 입력 상태는 original=query, query=query, rewrites=0이다.
        graph = build_search_graph(retrieve, review)
        state = graph.invoke({"original": query, "query": query, "rewrites": 0})
        
        return json.dumps(state["result"], ensure_ascii=False)

    index = ranker = None
    lock = threading.Lock()
    return search_documents
