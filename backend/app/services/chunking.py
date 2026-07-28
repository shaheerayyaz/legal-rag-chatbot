"""
Step 2b -- raw Act text -> per-section Chunk objects.

Chunking rule: one chunk per statute section (not fixed token windows),
so every chunk maps to exactly one citable section number. Oversized
sections get split into sub-parts that all still cite back to the same
section number.
"""

import re
import json
import sys
import os
from dataclasses import dataclass, asdict

from app.core.acts_registry import ACTS, get_act_by_slug

MAX_CHUNK_CHARS = 1400


@dataclass
class Chunk:
    chunk_id: str
    act_name: str
    act_slug: str
    section_number: str
    section_title: str
    text: str
    is_definitions_section: bool = False


PAGE_NUMBER_LINE = re.compile(r"^\s*---\s*PAGE\s+\d+\s*---\s*$", re.MULTILINE)
CHAPTER_LINE = re.compile(r"^\s*CHAPTER\s+[IVXLCDMA]+\s*$", re.MULTILINE)

# The source PDF's OWN printed footer, e.g. "Page 15 of 65" -- different
# from our own inserted "--- PAGE N ---" marker above, this is text
# baked into the original document and needs stripping separately.
PAGE_FOOTER = re.compile(r"(?m)^Page\s+\d+\s+of\s+\d+\s*$")

# Footnote reference lines, e.g. "1Subs. by the Federal Laws (Revision
# and Declaration) Ordinance, 1981...". These start with a digit
# immediately followed by a capital letter with NO period between --
# that's the key distinction from a real section header like "16A.",
# which always has a period right after the number/letter suffix.
# Heuristic, not a parser: catches the common single-line case, may
# miss a footnote that wraps onto a second line. Spot-check output.
FOOTNOTE_LINE = re.compile(r"(?m)^\d{1,2}[A-Z][a-z].*$")
# A normal numbered section, e.g. "19A. Power to set aside..."
# The leading "\[?" matters: amended sections are wrapped in
# footnote-marker brackets, e.g. "2\n[16. "Undue influence" defined.",
# where the substituted text starts with a literal "[" immediately
# before the section number. Without this, that section's header fails
# to match and the ENTIRE section silently disappears from the chunked
# corpus -- confirmed by testing against real Contract Act text before
# this fix was added. This is exactly the "runs fine, wrong result"
# failure to watch for.
SECTION_HEADER = re.compile(r"(?m)^(?:\d{1,3}\[|\[)?(\d{1,3}[A-Z]{0,2})\.\s+(.+)$")

# Some Schedules use lettered items (a., b., c.) instead of digits --
# confirmed via Industrial Relations Act Schedule-II ("a. Right to
# conduct business.—", "b. Right to manage.—"). A separate pattern is
# needed since SECTION_HEADER only matches digits.
LETTER_HEADER = re.compile(r"(?m)^([a-z])\.\s+(.+)$")

REPEALED_RANGE = re.compile(r"(?m)^(\d{1,3})\s+to\s+(\d{1,3})\.\s*\[\s*Repealed\.?\s*\]")

# The real Act body starts at "ACT NO. ... OF ...." or "ORDINANCE NO. ...
# OF ....", appearing exactly once, right before the enacting text.
# Everything before this is front matter (title + table of contents),
# and the TOC contains lines shaped identically to real section
# headers -- confirmed that without stripping this first, every TOC
# entry gets double-counted as its own wrong chunk.
BODY_START = re.compile(r"\d?\s*(?:ACT|ORDINANCE)\s+NO\.?\s+[IVXLCDM]+\s+OF\s+\d{4}", re.IGNORECASE)
DEFINITIONS_KEYWORDS = ("definition", "interpretation clause")


def _strip_page_noise(text: str) -> str:
    text = PAGE_NUMBER_LINE.sub("", text)
    text = CHAPTER_LINE.sub("", text)
    text = PAGE_FOOTER.sub("", text)
    text = FOOTNOTE_LINE.sub("", text)
    return text

def _strip_front_matter(text: str) -> str:
    match = BODY_START.search(text)
    if not match:
        raise ValueError(
            "Could not find 'ACT NO. ... OF ....' / 'ORDINANCE NO. ... OF ....' "
            "marker -- cannot safely separate the table of contents from the "
            "real body. Do not proceed; the TOC will pollute the corpus."
        )
    return text[match.end():]

def _fix_known_line_wraps(text: str) -> str:
    """
    Two confirmed real cases where ordinary text wraps so a number
    lands alone at a line start, looking exactly like a section header:
      - a monetary value: "...to the value of \u00a3\n200. C fails..."
      - a cross-reference: "...under section 66 or section\n67."
    Narrowly rejoining just these two known patterns is safer than a
    general "reject headers not preceded by punctuation" rule, which
    was tried and rejected 49 REAL section headers (chapter dividers
    like "PRELIMINARY" don't end in punctuation either) while only
    catching 2 real bugs. Confirmed via full corpus diagnostic before
    reverting that approach.
    """
    text = re.sub(r"£\s*\n(?=\d)", "£", text)
    text = re.sub(r"(?i)\bsection\s*\n(?=\d)", "section ", text)
    return text


def _split_title_and_body(heading_and_body: str) -> tuple[str, str]:
    """
    Section heading ends at the first title/body separator. This is
    NOT always plain ". " (period+space) -- these Acts frequently use
    a dash-variant like ".—(1)" or ".⸺(1)" instead (period, dash, no
    space), e.g. section 16: '"Undue influence" defined.—(1) A
    contract...'. Matching only ". " caused the title field to swallow
    the whole first paragraph for every section using this variant --
    caught by testing against real text, not assumed away.

    The source PDFs use at least THREE different Unicode dash
    characters interchangeably for this same pattern, confirmed via a
    full-corpus scan (not assumed from a single sample):
      - U+2014 EM DASH            (—)
      - U+2015 HORIZONTAL BAR     (―)  e.g. Consumers Protection Act
      - U+2E3A TWO-EM DASH        (⸺)  e.g. Rent Restriction Ordinance
    Matching only U+2014 caused the regex to fall through to the next
    unrelated period in the text for any section using the other two,
    swallowing entire multi-clause sections into the title field
    (e.g. consumers_protection_1995_s5's title previously included
    clauses (a) through (f) in full).

    Some headings also have NO separator at all before the body text
    runs on (e.g. rent_restriction_2001_s18's heading is followed
    directly by a hard line-wrap with no punctuation), in which case
    the whole remainder becomes the title verbatim, including a raw
    '\n' from the PDF's line wrap -- fixed below by collapsing any
    embedded newline/whitespace run in the extracted title into a
    single space, regardless of which branch produced it.

    Note: this only affects the section_title metadata (citation-chip
    display). The reconstructed full_text below always concatenates
    title+body back together, so no content is ever lost either way --
    this heuristic being imperfect doesn't corrupt what gets embedded
    or retrieved, only what a citation chip displays.
    """
    match = re.search(r"\.(?:\s+|[—―⸺]+|_{2,})", heading_and_body)
    if not match:
        title = heading_and_body.strip()
        body = ""
    else:
        title = heading_and_body[: match.start() + 1].strip()
        body = heading_and_body[match.end():].strip()

    title = re.sub(r"\s+", " ", title)
    return title, body


def _slugify_section_number(section_number: str) -> str:
    """Turn a citation-display section number into a clean, space-free
    ID fragment. 'Standing Order 1' -> 'sch1', '16A' stays '16A'."""
    if section_number.startswith("Standing Order "):
        return "sch" + section_number.replace("Standing Order ", "")
    return section_number

def _is_definitions(section_title: str) -> bool:
    lower = section_title.lower()
    return any(kw in lower for kw in DEFINITIONS_KEYWORDS)


def _split_oversized(chunk: Chunk) -> list[Chunk]:
    if len(chunk.text) <= MAX_CHUNK_CHARS:
        return [chunk]

    parts = chunk.text.split("\n\n")
    sub_chunks = []
    current = ""
    idx = 0
    for part in parts:
        if len(current) + len(part) > MAX_CHUNK_CHARS and current:
            sub_chunks.append(current.strip())
            current = ""
            idx += 1
        current += part + "\n\n"
    if current.strip():
        sub_chunks.append(current.strip())

    result = []
    for i, text in enumerate(sub_chunks):
        letter = chr(ord("a") + i)
        result.append(
            Chunk(
                chunk_id=f"{chunk.act_slug}_s{_slugify_section_number(chunk.section_number)}_{letter}",
                act_name=chunk.act_name,
                act_slug=chunk.act_slug,
                section_number=chunk.section_number,
                section_title=chunk.section_title,
                text=text,
                is_definitions_section=chunk.is_definitions_section,
            )
        )
    return result

SCHEDULE_MARKER = re.compile(r"(?m)^SCHEDULE[\s\-IVX]*$")

def _parse_headers_to_chunks(
    text: str,
    act_name: str,
    act_slug: str,
    number_prefix: str = "",
    header_pattern: re.Pattern = SECTION_HEADER,
) -> list[Chunk]:
    """Shared logic: find section headers in `text`, produce Chunks."""
    headers = list(header_pattern.finditer(text))

    chunks: list[Chunk] = []
    for i, match in enumerate(headers):
        raw_number = match.group(1)
        section_number = f"{number_prefix}{raw_number}" if number_prefix else raw_number
        start = match.start()
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        section_text = text[start:end].strip()

        remainder = re.sub(r"^(?:\d{1,3}\[|\[)?[a-z\d]{1,3}[A-Z]{0,2}\.\s*", "", section_text)
        title, _ = _split_title_and_body(remainder)
        full_text = remainder.strip()

        chunk = Chunk(
            chunk_id=f"{act_slug}_s{_slugify_section_number(section_number)}",
            act_name=act_name,
            act_slug=act_slug,
            section_number=section_number,
            section_title=title.rstrip("."),
            text=full_text,
            is_definitions_section=_is_definitions(title) if not number_prefix else False,
        )
        chunks.extend(_split_oversized(chunk))
    return chunks

    
def chunk_act(
    raw_text: str,
    act_name: str,
    act_slug: str,
    schedule_labels: dict[str, str] | None = None,
) -> list[Chunk]:
    """
    schedule_labels maps the exact schedule marker text (e.g. "SCHEDULE",
    "SCHEDULE-I", "SCHEDULE-II") to the citation-label prefix to use for
    that schedule's items (e.g. "Standing Order "). A marker with no
    entry in this dict is found but its content is deliberately
    excluded -- confirmed per-Act by reading the actual content, never
    assumed uniform (e.g. Shops & Establishment's Schedule is a blank
    form, deliberately excluded; Industrial Relations Act has TWO
    real, substantive Schedules, both included with distinct labels).
    """
    text = _strip_page_noise(raw_text)
    text = _strip_front_matter(text)
    text = _fix_known_line_wraps(text)

    schedule_labels = schedule_labels or {}

    matches = list(SCHEDULE_MARKER.finditer(text))
    main_text = text[: matches[0].start()] if matches else text

    chunks = _parse_headers_to_chunks(main_text, act_name, act_slug)
    if not chunks:
        raise ValueError(f"No section headers found for {act_name} -- check raw text formatting.")

    for i, m in enumerate(matches):
        marker_text = m.group(0).strip()
        seg_start = m.end()
        seg_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        seg_text = text[seg_start:seg_end]

        label = schedule_labels.get(marker_text)
        if label:
            style = SCHEDULE_HEADER_STYLES.get(act_slug, {}).get(marker_text, SECTION_HEADER)

            # Special case: Industrial Relations Act Schedule-II contains
            # TWO separate lettered lists (Employers' then Workers'), each
            # restarting at "a." -- confirmed via real duplicate chunk_ids
            # (both lists produced "Item a", "Item b", "Item c"). Split on
            # the sub-heading before parsing, rather than assuming one
            # continuous list like Schedule-I.
            if act_slug == "industrial_relations_2012" and marker_text == "SCHEDULE-II":
                employers_idx = seg_text.find("Employers\u2019 Rights and Duties")
                workers_idx = seg_text.find("Workers\u2019 Rights and Duties")
                if employers_idx != -1 and workers_idx != -1:
                    employers_text = seg_text[employers_idx:workers_idx]
                    workers_text = seg_text[workers_idx:]
                    chunks.extend(
                        _parse_headers_to_chunks(
                            employers_text, act_name, act_slug,
                            number_prefix="Rights and Duties, Employer Item ", header_pattern=style,
                        )
                    )
                    chunks.extend(
                        _parse_headers_to_chunks(
                            workers_text, act_name, act_slug,
                            number_prefix="Rights and Duties, Worker Item ", header_pattern=style,
                        )
                    )
                    continue

            chunks.extend(
                _parse_headers_to_chunks(seg_text, act_name, act_slug, number_prefix=label, header_pattern=style)
            )

    return chunks


# Which header pattern each labeled schedule uses -- confirmed
# individually, never assumed. Missing entries default to digit-style.
SCHEDULE_HEADER_STYLES: dict[str, dict[str, re.Pattern]] = {
    "industrial_relations_2012": {
        "SCHEDULE-I": SECTION_HEADER,
        "SCHEDULE-II": LETTER_HEADER,
    },
}

# Per-Act decision on whether/how to include Schedule content --
# confirmed individually by reading the actual Schedule text, never
# assumed uniform across Acts. Only add an entry here after checking.
SCHEDULE_LABELS: dict[str, dict[str, str]] = {
    "standing_orders_1968": {
        "SCHEDULE": "Standing Order ",
    },
    "industrial_relations_2012": {
        "SCHEDULE-I": "Public Utility Services, Item ",
        "SCHEDULE-II": "Rights and Duties, Item ",
    },
    # shops_establishment_1969: Schedule is a blank registration form,
    # not rights content -- deliberately excluded, no entry here.
}



if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m app.services.chunking <act_slug>")
        print("Available slugs:", ", ".join(a.slug for a in ACTS))
        sys.exit(1)

    slug = sys.argv[1]
    act = get_act_by_slug(slug)

    raw_path = f"../data/processed/{slug}_raw.txt"
    if not os.path.exists(raw_path):
        print(f"ERROR: {raw_path} not found -- run pdf_extract for this Act first.")
        sys.exit(1)

    with open(raw_path, encoding="utf-8") as f:
        raw_text = f.read()

    chunks = chunk_act(raw_text, act.act_name, slug, schedule_labels=SCHEDULE_LABELS.get(slug))
    out_path = f"../data/processed/{slug}_chunks.jsonl"
    with open(out_path, "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(asdict(c)) + "\n")

    print(f"{len(chunks)} chunks written to {out_path}")
    definitions_count = sum(1 for c in chunks if c.is_definitions_section)
    print(f"  ({definitions_count} flagged as definitions section)")




























