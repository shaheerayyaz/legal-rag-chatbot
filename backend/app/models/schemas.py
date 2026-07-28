"""
Shared data shapes. These get filled in properly as each pipeline stage
(chunking, retrieval, reranking, generation) is built — right now they
define the contracts between stages so every later step has something
concrete to import against.
"""

from enum import Enum
from pydantic import BaseModel, Field


class ScopeLabel(str, Enum):
    IN_SCOPE = "in_scope"
    WRONG_JURISDICTION = "wrong_jurisdiction"
    NOT_LEGAL = "not_legal"
    MIXED = "mixed"

class Chunk(BaseModel):
    """One retrievable unit: exactly one statute section (or sub-part)."""

    chunk_id: str
    act_name: str
    section_number: str
    section_title: str | None = None
    text: str
    is_definitions_section: bool = False


class SubQuestion(BaseModel):
    text: str
    scope: ScopeLabel


class DecomposeResponse(BaseModel):
    sub_questions: list[SubQuestion]
    overall_scope: ScopeLabel


class Citation(BaseModel):
    act_name: str
    section_number: str


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation] = []
    scope: ScopeLabel
