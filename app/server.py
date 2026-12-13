"""Local web server for the interactive paper-tutor demo.

Serves the single-page UI and exposes an API that calls the project's *real*
retrieval and generation code. No framework dependency: standard library only.

Security: the API key is read from the environment or app/.env.local and never
appears in any response sent to the browser.
"""

from __future__ import annotations

import base64
import json
import os
import re
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

# Load local env file (gitignored via .env.*) without overriding real env vars.
ENV_FILE = APP_DIR / ".env.local"
if ENV_FILE.exists():
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

from paper_tutor.llm import ChatClient, LLMError  # noqa: E402
from paper_tutor.retrieval import TfidfRetriever, load_chunks  # noqa: E402
from paper_tutor import systems  # noqa: E402
from prepare_corpus import clean_text, split_page_text  # noqa: E402

import pypdfium2 as pdfium  # noqa: E402

CHUNKS_DIR = ROOT / "data" / "processed" / "chunks"
PAGES_DIR = ROOT / "data" / "processed" / "pages"
PAPER_DIR = ROOT / "data" / "papers"
PDF_DIR = PAPER_DIR / "pdf"
METADATA_PATH = PAPER_DIR / "metadata.json"
BENCHMARK_PATH = ROOT / "data" / "benchmark" / "benchmark.jsonl"

MAX_UPLOAD_BYTES = 30 * 1024 * 1024  # 30 MB PDF cap

# The TF-IDF retriever is English-only: a Chinese query produces an all-zero
# score vector, and numpy's argsort then degenerates to the LAST chunks of the
# paper (the reference list). Translate Chinese queries to English first so the
# retriever actually sees the words used in the paper.
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_query_cache: dict[str, str] = {}


def has_chinese(text: str) -> bool:
    return bool(_CJK_RE.search(text or ""))


def translate_query(text: str) -> str:
    """Translate a Chinese question into English for lexical retrieval."""
    if text in _query_cache:
        return _query_cache[text]
    if _client is None or not has_chinese(text):
        return text
    try:
        translated = _client.complete(
            system=(
                "Translate the user's question into English for retrieving passages "
                "from an academic paper. Output only the English translation, no "
                "explanation and no quotes."
            ),
            user=text,
            max_tokens=150,
        ).strip()
    except Exception:  # noqa: BLE001 - retrieval must survive a translation failure
        return text
    if not translated:
        return text
    if len(_query_cache) >= 256:
        _query_cache.clear()
    _query_cache[text] = translated
    return translated


class _RetrievingProxy:
    """Wrap TfidfRetriever so every retrieval translates Chinese input first."""

    def __init__(self, base: Any):
        self._base = base

    def __getattr__(self, name: str) -> Any:
        return getattr(self._base, name)

    def retrieve(self, paper_id: str, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        translated = translate_query(query)
        results = self._base.retrieve(paper_id, translated, top_k=top_k)
        # If everything still scores zero, argsort returns the paper's last
        # chunks (references). Return the leading chunks (title/abstract/intro)
        # instead so the model at least sees the paper's actual subject.
        if results and all(float(r.get("score", 0.0)) == 0.0 for r in results):
            front = [
                dict(record) for record in self._base.chunks
                if record.get("paper_id") == paper_id
            ][:top_k]
            if front:
                return front
        return results

_client: ChatClient | None = None
_retriever: TfidfRetriever | None = None
_papers: list[dict[str, Any]] = []
_first_pages: dict[str, str] = {}
_examples: dict[str, list[dict[str, Any]]] = {}
_executor = ThreadPoolExecutor(max_workers=4)
_state_lock = threading.RLock()


def bootstrap() -> None:
    global _client, _retriever, _papers, _first_pages, _examples
    _client = ChatClient.from_env()
    _retriever = _RetrievingProxy(TfidfRetriever(load_chunks(CHUNKS_DIR)))
    _papers = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    for paper in _papers:
        page_path = PAGES_DIR / f"{paper['paper_id']}.jsonl"
        if page_path.exists():
            rows = [json.loads(line) for line in page_path.read_text(encoding="utf-8").splitlines() if line.strip()]
            first = next((r for r in rows if str(r.get("page")) == "1"), rows[0] if rows else None)
            _first_pages[paper["paper_id"]] = first["text"] if first else ""
    for line in BENCHMARK_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("split") != "dev":
            continue
        _examples.setdefault(row["paper_id"], []).append({
            "id": row["id"],
            "question": row["question"],
            "question_type": row["question_type"],
            "tone": row["tone"],
            "answerable": row["answerable"],
        })


def public_paper(p: dict[str, Any]) -> dict[str, Any]:
    return {
        "paper_id": p["paper_id"],
        "title": p["title"],
        "venue": p.get("venue", ""),
        "year": p.get("year", ""),
        "pages": p.get("pages", 0),
        "examples": _examples.get(p["paper_id"], []),
        "source": p.get("source", "project"),
    }


def public_papers() -> list[dict[str, Any]]:
    with _state_lock:
        return [public_paper(p) for p in _papers]


def find_paper(paper_id: str) -> dict[str, Any]:
    with _state_lock:
        for p in _papers:
            if p["paper_id"] == paper_id:
                return p
    raise KeyError(f"Unknown paper_id: {paper_id}")


def paper_pdf_path(paper_id: str) -> Path:
    """Resolve the on-disk original PDF for a paper, preferring the metadata path.

    Third-party PDFs are not committed to the repo; they are downloaded locally
    via scripts/download_papers.py. Uploads are saved as pdf/<paper_id>.pdf.
    """
    paper = find_paper(paper_id)
    candidates: list[Path] = []
    rel = paper.get("file")
    if rel:
        candidates.append((PAPER_DIR / rel).resolve())
    candidates.append((PDF_DIR / f"{paper_id}.pdf").resolve())
    for path in candidates:
        if path.is_file() and path.stat().st_size > 0:
            return path
    raise FileNotFoundError(f"no local PDF for {paper_id}")


def paper_text(paper_id: str) -> dict[str, Any]:
    """Return the extracted page-by-page text of a paper for the file viewer."""
    paper = find_paper(paper_id)
    path = PAGES_DIR / f"{paper_id}.jsonl"
    pages: list[dict[str, Any]] = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            pages.append({"page": row.get("page"), "text": row.get("text", "")})
    return {
        "paper_id": paper_id,
        "title": paper["title"],
        "venue": paper.get("venue", ""),
        "year": paper.get("year", ""),
        "pages": pages,
    }


def add_paper(filename: str, data_b64: str, title: str, venue: str, year: str) -> dict[str, Any]:
    """Ingest a user-uploaded PDF into the live retrieval corpus.

    Reuses the project's own text cleaning and chunking logic, persists pages /
    chunks / metadata to disk, then rebuilds the TF-IDF retriever so the new
    paper is immediately queryable by all three systems.
    """
    global _retriever
    if not data_b64:
        raise ValueError("empty file")
    try:
        raw = base64.b64decode(data_b64, validate=True)
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"invalid base64: {exc}") from exc
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("PDF too large (max 30 MB)")
    if not raw.startswith(b"%PDF"):
        raise ValueError("file is not a PDF")

    with _state_lock:
        used = {
            int(p["paper_id"].split("_")[1])
            for p in _papers
            if p["paper_id"].startswith("paper_") and p["paper_id"].split("_")[1].isdigit()
        }
        next_num = max(used, default=0) + 1
        paper_id = f"paper_{next_num:02d}"

    tmp_path = APP_DIR / f".upload_{paper_id}.pdf"
    tmp_path.write_bytes(raw)
    page_records: list[dict[str, Any]] = []
    chunk_records: list[dict[str, Any]] = []
    pages_count = 0
    try:
        document = pdfium.PdfDocument(str(tmp_path))
        try:
            pages_count = len(document)
            if pages_count == 0:
                raise ValueError("PDF has no pages")
            for page_index in range(pages_count):
                text = clean_text(document[page_index].get_textpage().get_text_range())
                page_number = page_index + 1
                page_records.append({"paper_id": paper_id, "page": page_number, "text": text})
                for chunk_index, chunk_text in enumerate(split_page_text(text), start=1):
                    chunk_records.append({
                        "chunk_id": f"{paper_id}_p{page_number:03d}_c{chunk_index:02d}",
                        "paper_id": paper_id,
                        "page_start": page_number,
                        "page_end": page_number,
                        "text": chunk_text,
                    })
        finally:
            document.close()
    finally:
        tmp_path.unlink(missing_ok=True)

    if not any(r["text"] for r in page_records):
        raise ValueError("no extractable text (scanned PDFs are not supported)")

    # Persist artifacts. Files are named by generated paper_id, never by user input.
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    (PDF_DIR / f"{paper_id}.pdf").write_bytes(raw)
    with (PAGES_DIR / f"{paper_id}.jsonl").open("w", encoding="utf-8") as stream:
        for record in page_records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    with (CHUNKS_DIR / f"{paper_id}.jsonl").open("w", encoding="utf-8") as stream:
        for record in chunk_records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")

    stem = Path(filename or "uploaded.pdf").stem[:200]
    entry = {
        "paper_id": paper_id,
        "file": f"pdf/{paper_id}.pdf",
        "title": (title or stem)[:300] or stem,
        "authors": [],
        "year": year[:32],
        "venue": venue[:120],
        "source": "user_upload",
        "pages": pages_count,
        "selection_reason": "Uploaded through the interactive UI.",
    }
    with _state_lock:
        metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
        metadata.append(entry)
        METADATA_PATH.write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        _papers.append(entry)
        first = next((r for r in page_records if r["page"] == 1), page_records[0])
        _first_pages[paper_id] = first["text"]
        _retriever = _RetrievingProxy(TfidfRetriever(load_chunks(CHUNKS_DIR)))
    return {
        **public_paper(entry),
        "chunks": len(chunk_records),
    }


RESULTS_DIR = ROOT / "data" / "system_runs"
# Per-question judge verdicts of the locked test set (30 questions, 5 papers).
# s2 is the misconception-aware gated system; its runs were recorded under s3.
RESULT_RUNS = {
    "s0": "s0_test_deepseek-flash_top5_judged_evidencefix.jsonl",
    "s1": "s1_test_deepseek-flash_top5_judged_evidencefix.jsonl",
    "s2": "s3_test_deepseek-flash_top5_judged_evidencefix.jsonl",
}
_results_cache: dict[str, Any] | None = None

# Recorded per-question outputs of the locked test set. Used as a replay source
# for the demo when the live model is unavailable (PAPER_TUTOR_REPLAY=1 or an
# LLM error), so the interface always shows outputs the systems really produced.
RECORDED_RUNS = {
    "s0": "s0_test_deepseek-flash_top5.jsonl",
    "s1": "s1_test_deepseek-flash_top5.jsonl",
    "s2": "s3_test_deepseek-flash_top5.jsonl",
}
_replay_enabled = os.getenv("PAPER_TUTOR_REPLAY", "0") == "1"
_recorded: dict[tuple[str, str, str], dict[str, Any]] = {}


def bootstrap_recorded() -> None:
    for key, filename in RECORDED_RUNS.items():
        path = RESULTS_DIR / filename
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            _recorded[(row.get("paper_id", ""), row.get("question", ""), key)] = row


def replay_answer(paper_id: str, question: str, system: str) -> dict[str, Any]:
    """Replay the recorded output of a system for this exact question."""
    row = _recorded.get((paper_id, question, system))
    if row is None:
        raise KeyError("no recorded run for this question")
    if system == "s1":
        # S1's prompt is a fixed TF-IDF top-5; re-run the lexical retriever so the
        # evidence panel shows the same passages the system was given.
        evidence = evidence_payload(_retriever.retrieve(paper_id, question, top_k=5))
    else:
        evidence = [
            {
                "label": f"E{index}",
                "chunk_id": item.get("chunk_id", ""),
                "page_start": item.get("page_start"),
                "page_end": item.get("page_end"),
                "text": item.get("text", ""),
                "score": round(float(item.get("score", 0.0) or 0.0), 4),
            }
            for index, item in enumerate(row.get("evidence") or [], start=1)
        ]
    return {
        "system": system,
        "paper_id": paper_id,
        "question": question,
        "answer": row.get("response", ""),
        "evidence": evidence,
        "claims": row.get("claims") or [],
        "claim_verdicts": row.get("claim_verdicts") or [],
        "elapsed_ms": 0,
        "model": row.get("model", ""),
        "replay": True,
    }


def build_results() -> dict[str, Any]:
    """Aggregate the locked-test judge verdicts into per-system success rates."""
    global _results_cache
    with _state_lock:
        if _results_cache is not None:
            return _results_cache
        titles = {p["paper_id"]: p["title"] for p in _papers}

    overall = {key: {"ok": 0, "n": 0} for key in RESULT_RUNS}
    per_paper: dict[str, dict[str, dict[str, int]]] = {}
    for key, filename in RESULT_RUNS.items():
        path = RESULTS_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"missing judged run: {filename}")
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            paper_id = row.get("paper_id", "")
            ok = 1 if (row.get("judgment") or {}).get("success") else 0
            overall[key]["ok"] += ok
            overall[key]["n"] += 1
            cell = per_paper.setdefault(paper_id, {}).setdefault(key, {"ok": 0, "n": 0})
            cell["ok"] += ok
            cell["n"] += 1

    def with_rate(cell: dict[str, int]) -> dict[str, Any]:
        n = cell["n"] or 1
        return {"ok": cell["ok"], "n": cell["n"], "rate": round(cell["ok"] / n, 4)}

    payload = {
        "source": "Locked test set · 30 questions · 5 papers · deepseek-flash · single judge",
        "overall": {key: with_rate(cell) for key, cell in overall.items()},
        "papers": [
            {
                "paper_id": paper_id,
                "title": titles.get(paper_id, paper_id),
                "systems": {key: with_rate(cell) for key, cell in systems.items()},
            }
            for paper_id, systems in sorted(per_paper.items())
        ],
    }
    with _state_lock:
        _results_cache = payload
    return payload


def evidence_payload(chunks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Attach the same [E1..En] labels used in the prompt to each chunk.

    This is the core evidence-alignment fix of the project: the labels rendered in
    the UI are generated from the exact same retrieval list the model saw.
    """
    return [
        {
            "label": f"E{index}",
            "chunk_id": c.get("chunk_id", ""),
            "page_start": c.get("page_start"),
            "page_end": c.get("page_end"),
            "text": c.get("text", ""),
            "score": round(float(c.get("score", 0.0)), 4),
        }
        for index, c in enumerate(chunks, start=1)
    ]


def run_one(paper_id: str, question: str, system: str) -> dict[str, Any]:
    started = time.time()
    with _state_lock:
        if _client is None or _retriever is None:
            raise RuntimeError("Server not initialized")
        client, retriever = _client, _retriever
        first_page = _first_pages.get(paper_id, "")
    paper = find_paper(paper_id)
    title = paper["title"]
    retrieved = retriever.retrieve(paper_id, question, top_k=5)

    if system == "s0":
        result = systems.direct_answer(
            client,
            question=question,
            paper_title=title,
            first_page_text=first_page,
        )
        evidence = []
        claims = []
        verdicts = []
    elif system == "s1":
        result = systems.ragging_answer(
            client, question=question, paper_title=title, retrieved=retrieved, beginner=False
        )
        evidence = evidence_payload(retrieved)
        claims = []
        verdicts = []
    elif system == "s2":
        result = systems.misconception_agent(
            client,
            retriever,
            paper_id=paper_id,
            question=question,
            paper_title=title,
            initial_retrieved=retrieved,
        )
        evidence = evidence_payload(result.get("evidence", retrieved))
        claims = result.get("claims", [])
        verdicts = result.get("claim_verdicts", [])
    else:
        raise ValueError(f"Unknown system: {system}")

    return {
        "system": system,
        "paper_id": paper_id,
        "question": question,
        "answer": result.get("response", ""),
        "evidence": evidence,
        "claims": claims,
        "claim_verdicts": verdicts,
        "elapsed_ms": int((time.time() - started) * 1000),
        "model": client.model,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "PaperTutorUI/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[ui] {self.address_string()} {fmt % args}", flush=True)

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, content_type: str) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self) -> None:  # noqa: N802
        """Lightweight existence probe used by the viewer before embedding a PDF."""
        parsed = urlparse(self.path)
        if parsed.path == "/api/paper-pdf":
            paper_id = (parse_qs(parsed.query).get("paper_id") or [""])[0]
            try:
                path = paper_pdf_path(paper_id)
                self.send_response(200)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Length", str(path.stat().st_size))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
            except (KeyError, FileNotFoundError):
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()
            return
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        route = parsed.path
        if route in {"/", "/index.html"}:
            self._send_file(APP_DIR / "index.html", "text/html; charset=utf-8")
        elif route == "/api/papers":
            self._send_json({"papers": public_papers()})
        elif route == "/api/paper-text":
            paper_id = (parse_qs(parsed.query).get("paper_id") or [""])[0]
            try:
                self._send_json(paper_text(paper_id))
            except KeyError as exc:
                self._send_json({"error": str(exc)}, 404)
        elif route == "/api/paper-pdf":
            paper_id = (parse_qs(parsed.query).get("paper_id") or [""])[0]
            try:
                path = paper_pdf_path(paper_id)
                self._send_file(path, "application/pdf")
            except (KeyError, FileNotFoundError) as exc:
                self._send_json({"error": str(exc)}, 404)
        elif route == "/api/results":
            try:
                self._send_json(build_results())
            except Exception as exc:  # noqa: BLE001
                self._send_json({"error": f"{type(exc).__name__}: {exc}"}, 500)
        elif route == "/api/health":
            with _state_lock:
                model = _client.model if _client else None
                chunks = len(_retriever.chunks) if _retriever else 0
                papers = len(_papers)
            self._send_json({"ok": True, "model": model, "chunks": chunks, "papers": papers})
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        route = urlparse(self.path).path
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > MAX_UPLOAD_BYTES + 2_000_000:
                self._send_json({"error": "request too large"}, 413)
                return
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            self._send_json({"error": f"bad request: {exc}"}, 400)
            return

        if route == "/api/papers/add":
            try:
                added = add_paper(
                    filename=str(payload.get("filename", "")),
                    data_b64=str(payload.get("data", "")),
                    title=str(payload.get("title", "")),
                    venue=str(payload.get("venue", "")),
                    year=str(payload.get("year", "")),
                )
                self._send_json({"paper": added})
            except ValueError as exc:
                self._send_json({"error": str(exc)}, 400)
            except Exception as exc:  # noqa: BLE001
                traceback.print_exc()
                self._send_json({"error": f"{type(exc).__name__}: {exc}"}, 500)
            return

        if route != "/api/ask":
            self._send_json({"error": "not found"}, 404)
            return

        try:
            paper_id = str(payload.get("paper_id", "")).strip()
            question = str(payload.get("question", "")).strip()
            system = str(payload.get("system", "")).strip()
            if not paper_id or not question or system not in {"s0", "s1", "s2"}:
                self._send_json({"error": "paper_id, question and valid system are required"}, 400)
                return
            if len(question) > 1000:
                self._send_json({"error": "question too long"}, 400)
                return
            if _replay_enabled:
                try:
                    result = replay_answer(paper_id, question, system)
                except KeyError:
                    result = _executor.submit(run_one, paper_id, question, system).result(timeout=180)
            else:
                try:
                    result = _executor.submit(run_one, paper_id, question, system).result(timeout=180)
                except LLMError:
                    result = replay_answer(paper_id, question, system)
            self._send_json(result)
        except KeyError as exc:
            self._send_json({"error": str(exc)}, 400)
        except LLMError as exc:
            self._send_json({"error": f"LLM error: {exc}"}, 502)
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            self._send_json({"error": f"{type(exc).__name__}: {exc}"}, 500)


def main() -> None:
    bootstrap()
    bootstrap_recorded()
    port = int(os.getenv("PAPER_TUTOR_UI_PORT", "8765"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Paper Tutor UI ready at http://127.0.0.1:{port}/", flush=True)
    with _state_lock:
        print(f"Model: {_client.model} | Chunks: {len(_retriever.chunks)} | Papers: {len(_papers)}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        _executor.shutdown(wait=False)


if __name__ == "__main__":
    main()
