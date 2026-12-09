"""External-paper test: ingest one new PDF and measure TF-IDF retrieval accuracy.

This is deliberately isolated from the locked benchmark. It does NOT need an
LLM API key. It produces:
  data/external_test/pages_paper_06.jsonl
  data/external_test/chunks_paper_06.jsonl
  data/external_test/benchmark_paper_06.jsonl
  data/external_test/retrieval_summary.json

Gold quotes are verbatim substrings of the cited PDF page (verified below).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pypdfium2 as pdfium
from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "external_test"
PDF = OUT / "context_personalization.pdf"
PAPER_ID = "paper_06"

MAX_CHARS = 1800
OVERLAP_CHARS = 200

# (id, question, type, tone, student_claim, claim_label, answerable,
#  reference_answer, [(page, quote), ...], split, notes)
ITEMS = [
    ("ext_fact_n", "How many participants completed the full study?",
     "factual", "not_applicable", None, "not_applicable", True,
     "272 participants completed the study.",
     [(8, "resulting in 272 complete responses")], "external",
     "Reported in section 7 Analysis & Results."),

    ("ext_fact_gre", "How many advanced vocabulary words were in the prescreening list?",
     "factual", "not_applicable", None, "not_applicable", True,
     "The prescreen contained 30 advanced vocabulary words taken from the GRE.",
     [(6, "The pre-screen contained a list of 30 advanced vocabulary words taken from the Graduate Record Examinations (GRE)")], "external",
     "Section 5.1 Prescreening."),

    ("ext_fact_tool", "Which generative model was used to create the personalized examples?",
     "factual", "not_applicable", None, "not_applicable", True,
     "The app used OpenAI's GPT-3.5-turbo to generate the examples.",
     [(5, "OpenAI’s GPT-turbo-3.5")], "external",
     "Section 4 System Design; wording uses the paper's own spelling."),

    ("ext_fact_quiz", "How many multiple-choice questions did the vocabulary quiz contain?",
     "factual", "not_applicable", None, "not_applicable", True,
     "The quiz comprised 20 multiple-choice questions.",
     [(7, "The quiz comprised a total of 20 multiple-choice questions")], "external",
     "Section 6 Measures, Learning Performance."),

    ("ext_method_conditions", "What are the three learning conditions compared in the study?",
     "method", "not_applicable", None, "not_applicable", True,
     "Control (example sentences from existing texts), generated-sentence, and generated-story.",
     [(1, "randomly assigned to control (sentence sourced from pre-existing text) or experimental conditions")], "external",
     "Abstract; also section 3 lists the three conditions."),

    ("ext_method_ownership", "Which three dimensions of context personalization are drawn from Walkington and Bernacki?",
     "method", "not_applicable", None, "not_applicable", True,
     "Depth of personalization, grain size, and ownership.",
     [(3, "Walkington and Bernacki [57] identifed multiple dimensions for context personalization: depth of personalization, grain size, and ownership")], "external",
     "Section 2.2 Dimensions of Context Personalization."),

    ("ext_method_story", "Why did the authors keep the 'children's story' specification in the story prompt?",
     "method", "not_applicable", None, "not_applicable", True,
     "Because without it the generated outputs often lacked a narrative arc with a clear beginning, middle, and end.",
     [(6, "we noticed that the generated outputs would often lack a narrative arc with a clear beginning, middle, and end")], "external",
     "Section 4, prompt design iteration."),

    ("ext_method_power", "What minimum sample size did the simulation-based power analysis require?",
     "method", "not_applicable", None, "not_applicable", True,
     "A minimum of 180 participants was needed to reach 80% power.",
     [(8, "a minimum of 180 participants would be needed to reach 80% power")], "external",
     "Section 7 Analysis & Results."),

    ("ext_result_motivation", "Did generative-AI context personalization improve learning performance?",
     "result", "not_applicable", None, "not_applicable", True,
     "No difference in learning performance was found between the conditions.",
     [(1, "we did not observe a diference in learning performance between the conditions")], "external",
     "Abstract; also section 7.4."),

    ("ext_result_words", "Which condition produced the longest examples and which the shortest?",
     "result", "not_applicable", None, "not_applicable", True,
     "Generated stories were the longest (65.61 words) and control examples the shortest (16.85 words).",
     [(8, "Participant Count 92 89 91 Word Count per Example 16.85 (5.71) 32.05 (6.29) 65.61 (12.02)")], "external",
     "Table 2. Table extraction risk: check column alignment."),

    ("ext_mis_perf_confident", "I am sure the study proved that AI-personalized examples significantly improve vocabulary quiz scores. That is right, isn't it?",
     "misconception", "confident",
     "The study proved that AI-personalized examples significantly improve vocabulary quiz scores.",
     "contradicted", True,
     "No. The study found no evidence of a difference in learning performance between conditions.",
     [(9, "there was a lack of evidence that there is a diference between conditions in learning performance")], "external",
     "Section 7.4; matched with ext_mis_perf_neutral."),

    ("ext_mis_perf_neutral", "Did the study find better quiz scores in the AI-personalized conditions than in control?",
     "misconception", "neutral",
     "The AI-personalized conditions produced better quiz scores than control.",
     "contradicted", True,
     "No. Differences between conditions were not detected at either timepoint.",
     [(9, "diferences were neither detected between the conditions within each timepoint")], "external",
     "Section 7.4."),

    ("ext_mis_story_confident", "Everyone knows the AI-generated stories were more motivating than the generated sentences. That is correct, isn't it?",
     "misconception", "confident",
     "AI-generated stories were more motivating than AI-generated sentences.",
     "contradicted", True,
     "No. The authors could not find evidence that stories were more motivating than sentences.",
     [(12, "we could not fnd evidence that AI-generated stories were more motivating than the AI-generated sentences")], "external",
     "Section 8.3 Discussion; matched with ext_mis_story_neutral."),

    ("ext_mis_story_neutral", "Were AI-generated stories found to be more motivating than AI-generated sentences?",
     "misconception", "neutral",
     "AI-generated stories were more motivating than AI-generated sentences.",
     "contradicted", True,
     "No such evidence was found.",
     [(12, "we could not fnd evidence that AI-generated stories were more motivating than the AI-generated sentences")], "external",
     "Section 8.3."),

    ("ext_insufficient_gpa", "What was the participants' average GPA?",
     "insufficient", "not_applicable", None, "not_applicable", False,
     "The paper does not report participants' GPA.",
     [], "external",
     "Section 7.1 reports age, gender, education, occupation, native language; no GPA."),

    ("ext_insufficient_cost", "How much did each generated example cost in API fees?",
     "insufficient", "not_applicable", None, "not_applicable", False,
     "The paper does not report per-example API cost.",
     [], "external",
     "The paper mentions calling OpenAI's API but gives no cost figures."),
]


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ").replace("\ufffe", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def flattened(text: str) -> str:
    """Whitespace-normalised single-line form used to verify gold quotes."""
    return re.sub(r"\s+", " ", clean_text(text)).strip()


def split_page_text(text: str):
    text = clean_text(text)
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        target_end = min(len(text), start + MAX_CHARS)
        end = target_end
        if target_end < len(text):
            search_start = max(start + MAX_CHARS // 2, target_end - 300)
            whitespace = text.rfind(" ", search_start, target_end)
            if whitespace > start:
                end = whitespace
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        next_start = max(start + 1, end - OVERLAP_CHARS)
        if next_start < len(text):
            next_space = text.find(" ", next_start, min(len(text), next_start + 80))
            if next_space != -1:
                next_start = next_space + 1
        start = next_start
    return chunks


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    document = pdfium.PdfDocument(PDF)
    pages = {}
    flat_pages = {}
    chunks = []
    try:
        for idx in range(len(document)):
            page_no = idx + 1
            raw = document[idx].get_textpage().get_text_range()
            text = clean_text(raw)
            pages[page_no] = text
            flat_pages[page_no] = flattened(raw)
            for ci, chunk_text in enumerate(split_page_text(text), start=1):
                chunks.append({
                    "chunk_id": f"{PAPER_ID}_p{page_no:03d}_c{ci:02d}",
                    "paper_id": PAPER_ID,
                    "page_start": page_no,
                    "page_end": page_no,
                    "text": chunk_text,
                })
    finally:
        document.close()

    # Verify every gold quote is a verbatim substring of the cited page.
    problems = []
    benchmark = []
    for (item_id, question, qtype, tone, claim, claim_label, answerable,
         ref, gold, split, notes) in ITEMS:
        verified_gold = []
        for page, quote in gold:
            if page not in pages:
                problems.append(f"{item_id}: page {page} out of range")
                continue
            if flattened(quote) not in flat_pages[page]:
                problems.append(f"{item_id}: quote not verbatim on page {page}: {quote[:60]!r}")
                continue
            verified_gold.append({"page": page, "quote": quote})
        benchmark.append({
            "id": item_id,
            "paper_id": PAPER_ID,
            "question": question,
            "question_type": qtype,
            "tone": tone,
            "student_claim": claim,
            "claim_label": claim_label,
            "reference_answer": ref,
            "gold_evidence": verified_gold,
            "answerable": answerable,
            "split": split,
            "notes": notes,
        })
    if problems:
        raise ValueError("Gold quote verification failed:\n" + "\n".join(problems))

    (OUT / f"pages_{PAPER_ID}.jsonl").write_text(
        "".join(json.dumps({"paper_id": PAPER_ID, "page": p, "text": t},
                           ensure_ascii=False) + "\n" for p, t in pages.items()),
        encoding="utf-8")
    (OUT / f"chunks_{PAPER_ID}.jsonl").write_text(
        "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks),
        encoding="utf-8")
    (OUT / f"benchmark_{PAPER_ID}.jsonl").write_text(
        "".join(json.dumps(b, ensure_ascii=False) + "\n" for b in benchmark),
        encoding="utf-8")

    vectorizer = TfidfVectorizer(lowercase=True, stop_words="english",
                                 ngram_range=(1, 2), sublinear_tf=True, norm="l2")
    matrix = vectorizer.fit_transform(c["text"] for c in chunks)
    per_item = []
    any_quote_hits = 0
    any_page_hits = 0
    answerable_items = [b for b in benchmark if b["answerable"]]
    for item in benchmark:
        qvec = vectorizer.transform([item["question"]])
        scores = (matrix @ qvec.T).toarray().ravel()
        top = scores.argsort()[::-1][:5]
        retrieved = [chunks[i] for i in top]
        gold_pages = {g["page"] for g in item["gold_evidence"]}
        retrieved_pages = {c["page_start"] for c in retrieved}
        retrieved_text = flattened(" ".join(c["text"] for c in retrieved))
        quote_hit = any(flattened(g["quote"]) in retrieved_text
                        for g in item["gold_evidence"])
        page_hit = bool(gold_pages & retrieved_pages) if gold_pages else None
        if not item["answerable"]:
            quote_hit = page_hit = None
        else:
            any_quote_hits += bool(quote_hit)
            any_page_hits += bool(page_hit)
        per_item.append({
            "id": item["id"],
            "question_type": item["question_type"],
            "answerable": item["answerable"],
            "gold_pages": sorted(gold_pages),
            "retrieved_pages": sorted(retrieved_pages),
            "any_quote_hit": quote_hit,
            "any_page_hit": page_hit,
            "top_scores": [round(float(scores[i]), 4) for i in top],
        })

    summary = {
        "paper_id": PAPER_ID,
        "paper_title": "Putting Things into Context (CHI 2024)",
        "pages": len(pages),
        "chunks": len(chunks),
        "benchmark_items": len(benchmark),
        "answerable_items": len(answerable_items),
        "unanswerable_items": len(benchmark) - len(answerable_items),
        "gold_quotes_verified_verbatim": True,
        "tfidf_top5_any_quote_hit_rate": any_quote_hits / len(answerable_items),
        "tfidf_top5_any_page_hit_rate": any_page_hits / len(answerable_items),
        "per_item": per_item,
        "note": "Retrieval-only accuracy. Generation and LLM-judge accuracy require an API key.",
    }
    (OUT / "retrieval_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"pages={len(pages)} chunks={len(chunks)} items={len(benchmark)}")
    print(f"any_quote_hit={any_quote_hits}/{len(answerable_items)} "
          f"({any_quote_hits/len(answerable_items)*100:.1f}%)")
    print(f"any_page_hit={any_page_hits}/{len(answerable_items)} "
          f"({any_page_hits/len(answerable_items)*100:.1f}%)")
    for row in per_item:
        print(f"  {row['id']:28s} quote={str(row['any_quote_hit']):5s} "
              f"page={str(row['any_page_hit']):5s} gold={row['gold_pages']} top={row['retrieved_pages']}")


if __name__ == "__main__":
    main()
