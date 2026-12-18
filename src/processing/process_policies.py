"""Smart Customer Support - PDF Processing stage.

Extracts, cleans and chunks the ZARA Egypt policy PDFs and the FAQ reference
into ``data/processed/policy_chunks.jsonl``.

Design goals:
    * Deterministic (no LLM rewriting, no embeddings, no FAISS).
    * Every chunk is traceable to its source PDF and page.
    * Website chrome is removed, policy substance (numbers, dates, EGP amounts,
      conditions, exceptions) is preserved verbatim.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter

try:
    import fitz  # PyMuPDF
except ImportError:  # pragma: no cover
    sys.exit("PyMuPDF is required: pip install pymupdf")


# src/processing/process_policies.py -> project root
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
POLICY_DIR = os.path.join(PROJECT_ROOT, "data", "policies")
OUT_DIR = os.path.join(PROJECT_ROOT, "data", "processed")
OUT_PATH = os.path.join(OUT_DIR, "policy_chunks.jsonl")

FAQ_CATEGORIES = {"Returns", "Refunds", "Shipping", "Orders", "Payments", "Online Shopping"}

# ---------------------------------------------------------------------------
# Text normalisation / noise removal
# ---------------------------------------------------------------------------

_TIMESTAMP_RE = re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}\s*(?:AM|PM)$", re.I)
_PAGEMARK_RE = re.compile(r"^\d+\s*/\s*\d+$")
_URL_RE = re.compile(r"https?://\S+")
_FAQ_PAGEMARK_RE = re.compile(r"^Page\s+\d+\s+of\s+\d+$", re.I)
_TERMINAL_RE = re.compile(r"[.:!?][\"'\u201d\u2019)]?$")

# Exact UI strings that carry no policy meaning.
_NOISE_EXACT = {
    "SEARCH",
    "BAG",
    "HELP",
    "0",
    "LOG IN",
    "OPEN CHAT",
    "HOW CAN WE HELP YOU?",
    "THIS MAY INTEREST YOU",
    "CONTACT US",
}

_CANT_FIND_RE = re.compile(r"^CAN[\u2019']?T FIND WHAT YOU[\u2019']?RE LOOKING FOR\?$", re.I)


def normalize(line: str) -> str:
    """Minimal, meaning-preserving normalisation."""
    line = line.replace("\u00a0", " ").replace("\t", " ")
    line = re.sub(r"[ ]{2,}", " ", line)
    return line.strip()


def is_noise(line: str) -> bool:
    if not line:
        return True
    if line.upper() in _NOISE_EXACT:
        return True
    if line.startswith("\u0639\u0631\u0628\u064a"):  # "عربي| ENGLISH" language switch
        return True
    if _TIMESTAMP_RE.match(line):
        return True
    if _PAGEMARK_RE.match(line):
        return True
    if line.startswith("http://") or line.startswith("https://"):
        return True
    if "| Help | ZARA Egypt" in line:
        return True
    if re.search(r"\s-\sZARA Egypt$", line):
        return True
    if _CANT_FIND_RE.match(line):
        return True
    return False


def dehyphenate(text: str) -> str:
    """Rejoin words hyphenated across a PDF line break, e.g. 'in- store'."""
    return re.sub(r"([A-Za-z])-\s+([a-z])", r"\1-\2", text)


def is_faq_noise(line: str) -> bool:
    if not line:
        return True
    if line == "ZARA Egypt FAQ Reference":
        return True
    if _FAQ_PAGEMARK_RE.match(line):
        return True
    return False


def is_caps(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    if not letters:
        return False
    return all(c.isupper() for c in letters)


def ends_terminal(line: str) -> bool:
    return bool(_TERMINAL_RE.search(line.rstrip()))


def norm_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "doc"


def derive_title(filename: str) -> str:
    base = re.sub(r"\.pdf$", "", filename, flags=re.I)
    base = re.sub(r"[\s_-]+Help[\s_-]+ZARA\s+Egypt$", "", base, flags=re.I)
    base = re.sub(r"[\s_-]+ZARA\s+Egypt$", "", base, flags=re.I)
    base = base.replace("_", " ")
    base = re.sub(r"\s{2,}", " ", base).strip()
    return base


# ---------------------------------------------------------------------------
# Policy PDF processing
# ---------------------------------------------------------------------------

def extract_policy_lines(doc):
    """Return (lines, page_url, empty_pages, pages_with_text)."""
    lines = []  # list of (page_number, text)
    page_url = {}
    empty_pages = []
    pages_with_text = 0

    for pno in range(doc.page_count):
        page_no = pno + 1
        raw = doc.load_page(pno).get_text("text")
        if raw.strip():
            pages_with_text += 1
        else:
            empty_pages.append(page_no)

        urls = [u for u in _URL_RE.findall(raw) if "zara.com" in u]
        if urls:
            page_url[page_no] = urls[0].split("?")[0]

        for raw_line in raw.splitlines():
            line = normalize(raw_line)
            if is_noise(line):
                continue
            lines.append((page_no, line))

    return lines, page_url, empty_pages, pages_with_text


def _build_tokens(body):
    """Turn cleaned body lines into ('heading'|'line', text, page) tokens,
    dropping the 'IN THIS ARTICLE' table-of-contents list."""
    tokens = []
    i = 0
    n = len(body)
    while i < n:
        page, text = body[i]

        if norm_key(text) == "inthisarticle":
            j = i + 1
            run = []
            while j < n and is_caps(body[j][1]):
                run.append(body[j])
                j += 1
            if run:
                hp, ht = run[-1]  # last caps line is the real first heading
                tokens.append(("heading", ht, hp))
                i = j
            else:
                i += 1
            continue

        if is_caps(text):
            j = i
            caps = []
            while j < n and is_caps(body[j][1]):
                caps.append(body[j])
                j += 1
            # Wrapped headings end with terminal punctuation (e.g. "...ORDER?").
            # A run of short, unpunctuated labels (e.g. VISA / MASTERCARD /
            # PAYMENT ON DELIVERY) is a list of separate labels, not one heading.
            if (
                len(caps) > 1
                and not ends_terminal(caps[-1][1])
                and all(len(c[1].split()) <= 4 for c in caps)
            ):
                for c in caps:
                    tokens.append(("heading", c[1], c[0]))
            else:
                heading = " ".join(c[1] for c in caps).strip()
                tokens.append(("heading", heading, caps[0][0]))
            i = j
            continue

        tokens.append(("line", text, page))
        i += 1

    return tokens


def _segments_from_tokens(tokens, title):
    """Group tokens into sections of joined paragraphs."""
    sections = []
    cur = {"heading": title, "paras": [], "buf": [], "pages": []}

    def flush_buf():
        if cur["buf"]:
            para = " ".join(p.strip() for p in cur["buf"]).strip()
            para = dehyphenate(para)
            if para:
                cur["paras"].append(para)
            cur["buf"] = []

    def close_section():
        flush_buf()
        if cur["paras"]:
            sections.append(
                {"heading": cur["heading"], "paras": cur["paras"], "pages": cur["pages"]}
            )

    for kind, text, page in tokens:
        if kind == "heading":
            close_section()
            cur = {"heading": text, "paras": [], "buf": [], "pages": [page]}
            continue

        if page not in cur["pages"]:
            cur["pages"].append(page)

        if text.startswith(("\u2022", "-", "\u2013")):
            flush_buf()
            cur["buf"] = [text]
            if ends_terminal(text):
                flush_buf()
        else:
            cur["buf"].append(text)
            if ends_terminal(text):
                flush_buf()

    close_section()
    return sections


def process_policy_pdf(path, filename):
    doc = fitz.open(path)
    lines, page_url, empty_pages, pages_with_text = extract_policy_lines(doc)
    page_count = doc.page_count
    doc_url = page_url.get(1) or (next(iter(page_url.values())) if page_url else None)

    title = derive_title(filename)
    title_key = norm_key(title)

    if not lines:
        return {
            "chunks": [],
            "page_count": page_count,
            "pages_with_text": pages_with_text,
            "empty_pages": empty_pages,
            "doc_url": doc_url,
            "title": title,
        }

    n = len(lines)
    run_end = 0
    while run_end < n and is_caps(lines[run_end][1]):
        run_end += 1

    category = lines[0][1] if run_end else "GENERAL"

    block_end = run_end
    for k in range(run_end):
        if norm_key(lines[k][1]) == title_key:
            block_end = k + 1

    body = lines[block_end:]

    # The FAQ block on the policy pages lists unanswered questions. Drop it so
    # that an unanswered question is never treated as evidence.
    for idx, (_, text) in enumerate(body):
        if norm_key(text) == "frequentlyaskedquestions":
            body = body[:idx]
            break

    tokens = _build_tokens(body)
    sections = _segments_from_tokens(tokens, title)

    slug = slugify(title)
    chunks = []
    seq = 0
    for sec in sections:
        body_text = "\n".join(sec["paras"]).strip()
        if not body_text:
            continue
        seq += 1
        page = min(sec["pages"])
        page_end = max(sec["pages"])
        heading = sec["heading"]
        text = (heading + "\n\n" + body_text).strip() if heading else body_text
        embed_text = f"{category}. {title}. {heading}. {body_text}".strip()
        chunks.append(
            {
                "chunk_id": f"{slug}-p{page:02d}-{seq:02d}",
                "source_file": filename,
                "source_url": page_url.get(page, doc_url),
                "page": page,
                "page_end": page_end,
                "category": category,
                "section": heading,
                "question": None,
                "text": text,
                "embed_text": embed_text,
                "indexable": True,
                "_seq_source": slug,
            }
        )

    return {
        "chunks": chunks,
        "page_count": page_count,
        "pages_with_text": pages_with_text,
        "empty_pages": empty_pages,
        "doc_url": doc_url,
        "title": title,
    }


# ---------------------------------------------------------------------------
# FAQ reference processing
# ---------------------------------------------------------------------------

def render_answer(answer_lines):
    paras = []
    buf = []
    for line in answer_lines:
        if line.startswith(("\u2022", "-", "\u2013")):
            if buf:
                paras.append(" ".join(buf))
                buf = []
            buf = [line]
            continue
        buf.append(line)
        if ends_terminal(line):
            paras.append(" ".join(buf))
            buf = []
    if buf:
        paras.append(" ".join(buf))
    paras = [dehyphenate(p.strip()) for p in paras if p.strip()]
    return "\n".join(paras).strip()


def process_faq_pdf(path, filename):
    doc = fitz.open(path)
    page_count = doc.page_count
    pages_with_text = 0
    empty_pages = []
    entries = []
    cur = None
    mode = None
    category = None
    total_questions = 0
    excluded = 0

    for pno in range(doc.page_count):
        page_no = pno + 1
        raw = doc.load_page(pno).get_text("text")
        if raw.strip():
            pages_with_text += 1
        else:
            empty_pages.append(page_no)

        # Pages 1-2 are the cover and the "About this document" research notes.
        if page_no <= 2:
            continue

        lines = []
        for raw_line in raw.splitlines():
            line = normalize(raw_line)
            if is_faq_noise(line):
                continue
            lines.append(line)

        i = 0
        while i < len(lines):
            line = lines[i]

            if (
                line in FAQ_CATEGORIES
                and i + 1 < len(lines)
                and re.match(r"^\d+\s+questions?$", lines[i + 1])
            ):
                category = line
                i += 2
                continue

            m = re.match(r"^Q(\d+)\.\s*(.*)$", line)
            if m:
                if cur is not None:
                    entries.append(cur)
                total_questions += 1
                cur = {
                    "qnum": int(m.group(1)),
                    "question": m.group(2).strip(),
                    "answer_lines": [],
                    "source": None,
                    "page": page_no,
                    "category": category or "General",
                }
                mode = "question"
                i += 1
                continue

            if line == "ANSWER":
                mode = "answer"
                i += 1
                continue
            if line == "SOURCE":
                mode = "source"
                i += 1
                continue

            if cur is None:
                i += 1
                continue

            if mode == "question":
                cur["question"] = (cur["question"] + " " + line).strip()
            elif mode == "answer":
                cur["answer_lines"].append(line)
            elif mode == "source":
                if line.startswith("http"):
                    cur["source"] = line.split("?")[0]
                mode = "after"
            # mode == "after": retrieval notes / explanations are ignored
            i += 1

    if cur is not None:
        entries.append(cur)

    chunks = []
    for entry in entries:
        answer = render_answer(entry["answer_lines"])
        if not answer:
            excluded += 1
            continue
        if answer.strip().lower() == "not available":
            excluded += 1
            continue

        question = entry["question"].strip()
        page = entry["page"]
        cat = entry["category"]
        qnum = entry["qnum"]
        chunks.append(
            {
                "chunk_id": f"zara-egypt-faq-p{page:02d}-q{qnum:02d}",
                "source_file": filename,
                "source_url": entry["source"],
                "page": page,
                "page_end": page,
                "category": cat,
                "section": f"{cat} FAQ",
                "question": question,
                "text": f"{question}\n\n{answer}",
                "embed_text": f"FAQ. {cat}. Question: {question} Answer: {answer}",
                "indexable": True,
            }
        )

    return {
        "chunks": chunks,
        "page_count": page_count,
        "pages_with_text": pages_with_text,
        "empty_pages": empty_pages,
        "total_questions": total_questions,
        "excluded": excluded,
    }


# ---------------------------------------------------------------------------
# Orchestration + validation
# ---------------------------------------------------------------------------

CRITICAL_STRINGS = [
    "30 days",
    "60 EGP",
    "24-48 hours",
    "2-12 working days",
    "89 EGP",
    "69 EGP",
    "3,999 EGP",
    "15 days",
    "7 working days",
    "49 EGP",
    "72 hours",
    "14 days",
    "three years",
    "2 hours",
    "COD/POD",
]


def run():
    if not os.path.isdir(POLICY_DIR):
        sys.exit(f"Policy directory not found: {POLICY_DIR}")

    pdf_files = sorted(
        f for f in os.listdir(POLICY_DIR) if f.lower().endswith(".pdf")
    )
    if not pdf_files:
        sys.exit(f"No PDFs found in {POLICY_DIR}")

    os.makedirs(OUT_DIR, exist_ok=True)

    all_chunks = []
    stats = []
    faq_stat = None

    for filename in pdf_files:
        path = os.path.join(POLICY_DIR, filename)
        is_faq = "faq" in filename.lower()
        if is_faq:
            info = process_faq_pdf(path, filename)
            faq_stat = {"filename": filename, **info}
            for c in info["chunks"]:
                c.pop("_seq_source", None)
        else:
            info = process_policy_pdf(path, filename)
            for c in info["chunks"]:
                c.pop("_seq_source", None)
        stats.append(
            {
                "filename": filename,
                "kind": "faq" if is_faq else "policy",
                "page_count": info["page_count"],
                "pages_with_text": info["pages_with_text"],
                "empty_pages": info["empty_pages"],
                "chunks": len(info["chunks"]),
            }
        )
        all_chunks.extend(info["chunks"])

    # Stable ordering: policy docs first (alphabetical), then FAQ.
    all_chunks.sort(
        key=lambda c: (
            0 if "faq" not in c["source_file"].lower() else 1,
            c["source_file"].lower(),
            c["page"],
            c["chunk_id"],
        )
    )

    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as fh:
        for chunk in all_chunks:
            fh.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    return all_chunks, stats, faq_stat


def validate(all_chunks, stats, faq_stat):
    policy_stats = [s for s in stats if s["kind"] == "policy"]
    faq_stats = [s for s in stats if s["kind"] == "faq"]

    total_pages = sum(s["page_count"] for s in stats)
    pages_with_text = sum(s["pages_with_text"] for s in stats)

    print("=" * 72)
    print("PDF PROCESSING VALIDATION")
    print("=" * 72)

    print(f"\n[1] PDFs processed: {len(stats)} "
          f"(policy={len(policy_stats)}, faq={len(faq_stats)})")
    print(f"    Total pages: {total_pages} | pages with extractable text: {pages_with_text}")

    print("\n[2] Chunks extracted:")
    print(f"    Total chunks: {len(all_chunks)}")
    print(f"    Policy chunks: {sum(1 for c in all_chunks if 'faq' not in c['source_file'].lower())}")
    print(f"    FAQ chunks:    {sum(1 for c in all_chunks if 'faq' in c['source_file'].lower())}")
    if faq_stat:
        print(f"    FAQ questions parsed: {faq_stat['total_questions']} | "
              f"excluded (unanswered/'Not Available'): {faq_stat['excluded']}")

    print("\n[3] Pages / PDFs with no extractable text:")
    no_text_pages = [(s["filename"], s["empty_pages"]) for s in stats if s["empty_pages"]]
    if not no_text_pages:
        print("    None - every page yielded text.")
    else:
        for fname, pages in no_text_pages:
            print(f"    {fname}: pages {pages}")

    print("\n[4] Integrity checks:")
    empty_chunks = [c["chunk_id"] for c in all_chunks if not c["text"].strip()]
    missing_meta = []
    for c in all_chunks:
        required = ("chunk_id", "source_file", "page", "category", "section", "text", "embed_text")
        if any(c.get(k) in (None, "") for k in required):
            missing_meta.append(c["chunk_id"])
    dup_ids = [cid for cid, n in Counter(c["chunk_id"] for c in all_chunks).items() if n > 1]
    print(f"    Empty chunks: {len(empty_chunks)}")
    print(f"    Chunks missing required metadata: {len(missing_meta)}")
    print(f"    Duplicate chunk_ids: {len(dup_ids)}")

    print("\n[5] Critical numbers / conditions preserved:")
    corpus = "\n".join(c["text"] for c in all_chunks)
    missing = []
    for needle in CRITICAL_STRINGS:
        ok = needle in corpus
        if not ok:
            missing.append(needle)
        print(f"    {'OK ' if ok else 'MISS'}  {needle}")
    unavailable_present = "Not Available" in corpus
    print(f"    {'OK ' if not unavailable_present else 'FAIL'}  'Not Available' excluded from indexable text")
    if missing:
        print(f"    WARNING: missing strings -> {missing}")

    print("\n[6] Sample chunks from different documents:")
    seen = set()
    shown = 0
    for c in all_chunks:
        if c["source_file"] in seen:
            continue
        seen.add(c["source_file"])
        print(f"\n    --- {c['source_file']} | page {c['page']} | {c['chunk_id']} ---")
        snippet = c["text"]
        if len(snippet) > 320:
            snippet = snippet[:320].rstrip() + " ..."
        print("    " + snippet.replace("\n", "\n    "))
        shown += 1
        if shown >= 4:
            break

    print("\n" + "=" * 72)
    print(f"Output: {OUT_PATH}")
    print(f"Lines: {len(all_chunks)} | bytes: {os.path.getsize(OUT_PATH)}")
    if no_text_pages or empty_chunks or missing_meta or dup_ids or missing or unavailable_present:
        print("RESULT: COMPLETED WITH WARNINGS")
    else:
        print("RESULT: SUCCESS - all checks passed")
    print("=" * 72)


if __name__ == "__main__":
    chunks, statistics, faq = run()
    validate(chunks, statistics, faq)
