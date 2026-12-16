"""Turn user input (JSON, plain text, form fields) into documents and add them.

Every parser returns a list of normalised documents in the dataset format:
title, body, tags, score, views, answer_count, date, year, answers, images, links.
Missing metadata gets a default: score 0, views 0, answer_count = number
of answers, date = today.
"""

import json
import re
import time
from datetime import date

# One request adds at most this many documents (each add rewrites the small delta file).
# Bigger loads belong in the offline build / merge.
MAX_BATCH = 200


def to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def clean_tags(tags):
    """Accept a list or a string like "plumbing, water-heater"; return a clean list."""

    if tags is None:
        return []

    if isinstance(tags, str):
        tags = re.split(r"[,\s]+", tags)

    cleaned = []

    for tag in tags:
        tag = str(tag).strip().strip("<>#").lower()

        if tag and tag not in cleaned:
            cleaned.append(tag)

    return cleaned


def clean_answers(answers):
    """Keep only answers that have text. A plain string counts as an answer."""

    cleaned = []

    for answer in answers or []:
        if isinstance(answer, str):
            answer = {"text": answer}

        if not isinstance(answer, dict):
            continue

        text = str(answer.get("text") or "").strip()

        if text:
            cleaned.append({
                "text": text,
                "score": to_int(answer.get("score")),
                "images": list(answer.get("images") or []),
                "links": list(answer.get("links") or []),
            })

    return cleaned


def normalise(raw):
    """Check one raw document and fill in defaults. Raises ValueError if unusable."""

    title = str(raw.get("title") or "").strip()
    body = str(raw.get("body") or "").strip()

    if not title:
        raise ValueError("title is required")

    if not body:
        raise ValueError("body is required")

    answers = clean_answers(raw.get("answers"))
    today = date.today()
    day = str(raw.get("date") or today.isoformat())[:10]

    # doc_id is never taken from the input: the index hands out the next free one.
    return {
        "se_id": raw.get("se_id"),
        "title": title,
        "body": body,
        "tags": clean_tags(raw.get("tags")),
        "score": to_int(raw.get("score")),
        "views": to_int(raw.get("views")),
        "answer_count": to_int(raw.get("answer_count"), len(answers)),
        "date": day,
        "year": to_int(day[:4], today.year),
        "answers": answers,
        "images": list(raw.get("images") or []),
        "links": list(raw.get("links") or []),
    }


def parse_json(text):
    """One JSON object, a JSON list of objects, or JSON lines (like questions.jsonl)."""

    text = text.strip()

    if not text:
        raise ValueError("the JSON input is empty")

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Several lines, one object each.
        data = [json.loads(line) for line in text.splitlines() if line.strip()]

    if isinstance(data, dict):
        data = [data]

    if not isinstance(data, list) or not all(isinstance(d, dict) for d in data):
        raise ValueError("JSON must be an object, a list of objects or JSON lines")

    return [normalise(item) for item in data]


def parse_text(text):
    """Plain text file: the first line is the title, the rest is the body."""

    lines = text.lstrip("\ufeff").strip().splitlines()

    if not lines:
        raise ValueError("the text file is empty")

    title = lines[0].strip()
    body = "\n".join(lines[1:]).strip()

    if not body:
        raise ValueError("the text file needs a title line and then a body")

    return [normalise({"title": title, "body": body})]


def parse_manual(title, body, tags=None):
    """Fields typed into the form."""

    return [normalise({"title": title, "body": body, "tags": tags})]


def add_documents(engine, docs):
    """Add normalised documents to the engine. Returns the new ids and the time taken."""

    if not docs:
        raise ValueError("no documents found")

    if len(docs) > MAX_BATCH:
        raise ValueError(f"at most {MAX_BATCH} documents per request")

    start = time.perf_counter()
    doc_ids = [engine.add_document(doc) for doc in docs]

    return {
        "doc_id": doc_ids[0],
        "doc_ids": doc_ids,
        "count": len(doc_ids),
        "seconds": round(time.perf_counter() - start, 4),
    }
