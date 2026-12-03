import json
import re
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage

from config import settings
from models.extracted_product import ExtractedProduct
from prompts.gemini_extraction import (
    NOT_FOUND,
    OFFICIAL_NAME_LABEL,
    add_search_result,
    ask_official_name,
    build_prompt,
    build_search_prompt,
)
from services.oliveyoung_page import cited_goods_url, is_oliveyoung, page_names, product_name

# TODO(llm): services.llm 은 OpenAI 호환 채팅만 다룬다. 이쪽은 google_search 도구를
#            함께 넘기는 호출이라 같은 래퍼에 넣으면 둘 다 어색해진다. 웹 검색을
#            쓰는 호출을 따로 묶을 때 같이 정리한다.
def _make_client(temperature: float) -> ChatGoogleGenerativeAI:
    # 요구하는 JSON이 가격·리뷰·성분·feature까지 한 덩어리라 기본 출력 한도로는
    # 문장 중간에서 잘린다("Unterminated string"). 넉넉히 잡는다.
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.GEMINI_API_KEY,
        temperature=temperature,
        max_output_tokens=8192,
        # 시간을 정하지 않으면 응답이 안 올 때 끝없이 기다린다. 시도 횟수의 기본값은
        # 여섯 번이라, 30초를 기다리는 사진으로 찾기에 맞게 줄인다.
        timeout=15,
        max_retries=2,
    )


def _make_search_client(temperature: float):
    # 검색 도구는 생성자에 넘기면 무시된다. bind_tools로 붙여야 실제로 검색한다.
    return _make_client(temperature).bind_tools([{"google_search": {}}])

# 재시도는 온도를 올려서 한다. 온도 0에서는 같은 프롬프트가 같은 실패를
# 그대로 되풀이한다. 실제로 특정 제품에서 모델이 "0"만 수천 자 뱉다가
# MAX_TOKENS로 끝나는 퇴화 루프에 빠졌고, 같은 온도로는 몇 번을 해도 같았다.
_RETRY_TEMPERATURES = (0.0, 0.4, 0.8)


# 정식 상품명을 확인하지 못했을 때 검색하는 횟수. BE 가 30초만 기다려 더 늘리지 않는다
_NAME_SEARCHES = 2

# 검색에 넣는 포장 글자의 한도. 포장 문구가 많은 사진은 글자가 끝없이 길다
_MAX_PACKAGE_TEXTS = 20
_MAX_PACKAGE_CHARS = 300


def _package_text(product: ExtractedProduct) -> str:
    """포장에서 읽은 글자의 앞부분. 읽은 글자가 없으면 상품명."""
    texts = [text.strip() for text in product.detected_objects if text.strip()]
    return ", ".join(texts[:_MAX_PACKAGE_TEXTS])[:_MAX_PACKAGE_CHARS] or product.product_name or ""


def enrich_product(product: ExtractedProduct, need_official_name: bool = False) -> dict:
    """
    Gemini로 상품 가격/리뷰/성분/feature 정보를 수집하고 보강한다.

    웹에서 찾은 내용을 글로 받은 뒤, 그 글을 JSON으로 정리한다. 한 번에 JSON을
    요구하면 모델이 검색하지 않고 기억으로 답해, 근거 없는 가격이 저장된다.
    need_official_name 이면 올리브영의 정식 상품명도 찾아 official_name 에 담는다.
    찾지 못하면 저장하지 않을 상품이라 정리하지 않고 빈 dict 를 돌려준다.
    반환값: price_data, review_data, product_features, ingredient_data, analysis
    DB 저장은 product_repository에서 담당.
    """
    category = product.category or {}
    attrs = product.attributes or {}

    prompt = build_prompt(
        product_name=product.product_name or "",
        brand=product.brand or "",
        category_main=category.get("main") or "skincare",
        category_sub=category.get("sub") or "",
        shade=attrs.get("shade"),
        volume=attrs.get("volume"),
        unit=attrs.get("unit") or "",
    )

    search_prompt = build_search_prompt(
        product_name=product.product_name or "",
        brand=product.brand or "",
        shade=attrs.get("shade"),
        volume=attrs.get("volume"),
        unit=attrs.get("unit") or "",
    )

    if need_official_name:
        search_prompt = ask_official_name(search_prompt, _package_text(product))

    # 검색하지 않고 답하거나 JSON이 잘리는 일이 이따금 있다.
    # 온도를 바꿔가며 다시 물으면 대개 통과한다. 검색은 됐으면 다시 하지 않는다.
    search_text = ""
    official_name = None
    name_searches = 0
    last_error: Exception | None = None
    for temperature in _RETRY_TEMPERATURES:
        try:
            if not search_text:
                search_text, sources = _search(search_prompt, temperature)
                if need_official_name:
                    name_searches += 1
                    official_name = _official_name(search_text, sources)
                    if official_name is None:
                        if name_searches >= _NAME_SEARCHES:
                            return {}
                        search_text = ""
                        continue
            response = _make_client(temperature).invoke(
                [HumanMessage(content=add_search_result(prompt, search_text))]
            )
            enriched = _parse_json(_answer_text(response.content))
            if official_name:
                enriched["official_name"] = official_name
                # 이름을 확인한 검색이 인용한 상품 페이지다
                enriched["oliveyoung_url"] = cited_goods_url(sources)
            return enriched
        except (ValueError, json.JSONDecodeError) as e:
            last_error = e
    if last_error is None:
        return {}
    raise last_error


def _official_name(search_text: str, sources: list[tuple[str, str]]) -> str | None:
    """검색한 글의 올리브영 상품명.

    올리브영을 검색한 출처가 없으면 믿지 않는다. 출처의 상품 페이지가 열리면 그 제목과 같아야 한다.
    """
    if not any(is_oliveyoung(host) for host, _ in sources):
        return None
    name = ""
    for line in search_text.splitlines():
        # 모델이 굵은 글씨나 목록 표시를 붙이기도 한다
        line = line.replace("*", "").strip(" -#\"")
        if line.startswith(OFFICIAL_NAME_LABEL):
            name = line.removeprefix(OFFICIAL_NAME_LABEL).strip(" \"")
            break
    if not name or NOT_FOUND in name:
        return None
    name = product_name(name)
    names = page_names(sources)
    return name if name and (not names or name in names) else None


def _search(prompt: str, temperature: float) -> tuple[str, list[tuple[str, str]]]:
    """웹에서 찾은 글과 출처의 (도메인, 주소)들. 검색한 출처가 없으면 ValueError."""
    response = _make_search_client(temperature).invoke([HumanMessage(content=prompt)])
    grounding = response.response_metadata.get("grounding_metadata") or {}
    if not grounding.get("grounding_chunks"):
        raise ValueError("웹 검색을 하지 않은 답입니다")
    text = _answer_text(response.content)
    if not text.strip():
        raise ValueError("검색한 내용이 비어 있습니다")
    sources = [
        (web.get("title") or "", web.get("uri") or "")
        for web in (chunk.get("web") or {} for chunk in grounding["grounding_chunks"])
    ]
    return text, sources


def _answer_text(content: str | list | None) -> str:
    """
    Gemini 답에서 글만 꺼내 하나로 잇는다.

    모델에 따라 답이 글자 하나로 오기도 하고 조각 목록으로 오기도 한다.
    글이 아닌 조각(생각 단계 등)은 버린다.
    """
    if not content:
        return ""
    if isinstance(content, str):
        return content
    return "".join(
        part if isinstance(part, str) else part.get("text") or ""
        for part in content
        if isinstance(part, str) or part.get("type") == "text"
    )


def _parse_json(raw: str) -> dict:
    """
    Gemini 응답에서 JSON 객체를 꺼낸다.

    검색 도구를 붙이면 JSON 뒤에 설명 문장이나 두 번째 블록이 붙어 오는 일이
    있어 json.loads가 "Extra data"로 실패한다. 첫 번째 객체만 읽고 뒤는 버린다.
    """
    match = re.search(r"```json\s*([\s\S]+?)\s*```", raw)
    if match:
        raw = match.group(1)

    start = raw.find("{")
    if start == -1:
        raise ValueError("응답에 JSON 객체가 없습니다")

    # raw_decode는 첫 객체만 읽고 나머지 텍스트를 무시한다.
    return json.JSONDecoder().raw_decode(raw, start)[0]
