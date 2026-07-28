from fastapi import APIRouter, HTTPException
from groq import RateLimitError
from langdetect import detect, LangDetectException

from app.core.config import settings
from app.models.schemas import ChatRequest, ChatResponse, Citation, ScopeLabel
from app.services import retrieval
from app.services.decompose import decompose_and_scope
from app.services.generation import generate_answer
from app.services.reranker import rerank

router = APIRouter()


@router.get("/health")
def health() -> dict:
    """Used by the frontend to detect cold-start wake-up on free-tier hosting."""
    return {"status": "ok"}


_DECLINE_MESSAGES = {
    ScopeLabel.WRONG_JURISDICTION: (
        "This question is outside ICT (Islamabad Capital Territory) law and isn't covered here."
    ),
    ScopeLabel.NOT_LEGAL: (
        "That's outside what I can help with. I can answer questions about ICT law on: "
        "contract basics, consumer protection, tenancy/rental rights, and employment basics."
    ),
}

_NO_MATCH_MESSAGE = "No sufficiently relevant statute text was found for this question."
_GENERATION_FAILED_MESSAGE = (
    "Something went wrong generating an answer for this part of your question. "
    "The other parts of your question, if any, were still answered."
)
_RATE_LIMIT_MESSAGE = (
    "The service is receiving too many requests right now. Please wait a moment and try again."
)


def _label(sub_question_text: str, body: str) -> str:
    """
    Prefixes every answer part -- generated answers, declines, and
    no-match/failure notes alike -- with the sub-question it's
    answering, so a compound-question response reads as clearly
    separated sections rather than one continuous, ambiguous block.
    Applied uniformly (not just to declines) so it also disambiguates
    between two in-scope answers in a 3+ sub-question compound query.
    """
    return f'On "{sub_question_text}":\n{body}'


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    stripped_message = request.message.strip()
    if not stripped_message:
        raise HTTPException(status_code=422, detail="Message cannot be empty or whitespace only.")

    MIN_CHARS_FOR_LANG_DETECTION = 15

    if len(stripped_message) >= MIN_CHARS_FOR_LANG_DETECTION:
        try:
            detected_lang = detect(stripped_message)
        except LangDetectException:
            detected_lang = None

        if detected_lang is not None and detected_lang != "en":
            raise HTTPException(
                status_code=422,
                detail="This assistant currently only supports English. Please ask your question in English.",
            )

    try:
        decomposed = decompose_and_scope(stripped_message)
    except RateLimitError:
        raise HTTPException(status_code=429, detail=_RATE_LIMIT_MESSAGE)
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to process your question (decomposition/scope-check step). "
            f"Please try again. ({type(e).__name__})",
        ) from e

    MAX_SUB_QUESTIONS = 4
    if len(decomposed.sub_questions) > MAX_SUB_QUESTIONS:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Please ask up to {MAX_SUB_QUESTIONS} questions at a time — "
                f"this question was split into more than that."
            ),
        )

    retriever = retrieval.get_retriever()

    answer_parts: list[str] = []
    all_citations: list[Citation] = []
    seen_citation_keys: set[tuple[str, str]] = set()

    multi_part = len(decomposed.sub_questions) > 1

    for sub_question in decomposed.sub_questions:
        if sub_question.scope != ScopeLabel.IN_SCOPE:
            body = _DECLINE_MESSAGES[sub_question.scope]
            answer_parts.append(_label(sub_question.text, body) if multi_part else body)
            continue

        try:
            candidates = retriever.retrieve(sub_question.text, top_k=settings.retrieval_top_k)
            reranked = rerank(sub_question.text, candidates, top_k=settings.rerank_top_k)

            if not reranked or reranked[0]["_rerank_score"] < settings.rerank_score_threshold:
                answer_parts.append(_label(sub_question.text, _NO_MATCH_MESSAGE) if multi_part else _NO_MATCH_MESSAGE)
                continue

            sub_answer, sub_citations = generate_answer(sub_question.text, reranked)
        except RateLimitError:
            answer_parts.append(_label(sub_question.text, _RATE_LIMIT_MESSAGE) if multi_part else _RATE_LIMIT_MESSAGE)
            continue
        except Exception:
            body = _GENERATION_FAILED_MESSAGE
            answer_parts.append(_label(sub_question.text, body) if multi_part else body)
            continue

        answer_parts.append(_label(sub_question.text, sub_answer) if multi_part else sub_answer)
        for citation in sub_citations:
            key = (citation.act_name, citation.section_number)
            if key not in seen_citation_keys:
                seen_citation_keys.add(key)
                all_citations.append(citation)

    merged_answer = "\n\n".join(answer_parts)

    return ChatResponse(
        answer=merged_answer,
        citations=all_citations,
        scope=decomposed.overall_scope,
    )

