"""Evaluate the RAG pipeline across all surfaces against backend/evals/rag_testset.jsonl."""

import argparse
import asyncio
import json
import logging
import math
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel
from sqlalchemy import select

from app.ai.adk_agents import has_adk_credentials, run_adk_agent
from app.ai.telemetry import RAG_STAGES
from app.db.models.user import User
from app.db.session import async_session_factory
from app.schemas.knowledge import ChatTurn
from app.schemas.public import PublicChatTurn
from app.services.knowledge_service import KnowledgeService
from app.services.public_service import PublicService

EVAL_PATH = Path(__file__).resolve().parent.parent / "evals" / "rag_testset.jsonl"
RESULTS_DIR = Path(__file__).resolve().parent.parent / "evals" / "results"


class _FaithfulnessJudge(BaseModel):
    score: float  # 0.0 to 1.0
    reason: str


class _TimingsCaptureHandler(logging.Handler):
    """Captures rag_timings structured JSON log lines emitted during eval."""

    def __init__(self) -> None:
        super().__init__()
        self.by_trace_id: Dict[str, Dict[str, float]] = {}

    def emit(self, record: logging.LogRecord) -> None:
        try:
            data = json.loads(record.getMessage())
            if isinstance(data, dict) and data.get("event") == "rag_timings":
                tid = data.get("trace_id")
                if tid:
                    self.by_trace_id[tid] = data.get("timings_ms", {})
        except Exception:
            pass


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, math.ceil(pct * len(s)) - 1))
    return round(s[idx], 2)


def _normalize_source_id(src: Any) -> str:
    if isinstance(src, dict):
        return (src.get("slug") or src.get("title") or "").lower()
    slug = getattr(src, "slug", "") or ""
    title = getattr(src, "title", "") or ""
    return f"{slug} {title}".lower()


def _source_matches(expected: str, actual_text: str) -> bool:
    exp = expected.lower().replace(".html", "").replace("-", " ").strip()
    act = actual_text.lower().replace("-", " ")
    return exp in act


async def _judge_faithfulness(
    question: str, answer: str, excerpts: List[str]
) -> float:
    if not excerpts:
        return 1.0 if not answer else 0.0
    if has_adk_credentials():
        try:
            context = "\n\n".join(f"[{i+1}] {ex}" for i, ex in enumerate(excerpts))
            raw, _ = await run_adk_agent(
                name="rag_faithfulness_judge",
                instruction=(
                    "You are a strict RAG faithfulness judge. Score from 0.0 to 1.0 how "
                    "faithfully the Answer is supported ONLY by the Context Passages without "
                    "unsupported claims. Return JSON {score, reason}."
                ),
                prompt=f"Context:\n{context}\n\nQuestion: {question}\nAnswer: {answer}",
                output_schema=_FaithfulnessJudge,
                temperature=0.0,
                max_output_tokens=150,
                timeout=8.0,
            )
            parsed = _FaithfulnessJudge.model_validate(json.loads(raw))
            return max(0.0, min(1.0, float(parsed.score)))
        except Exception:
            pass
    # Deterministic lexical grounding fallback (offline/mock mode)
    ctx_tokens = set(re.findall(r"[a-z0-9]{3,}", " ".join(excerpts).lower()))
    ans_tokens = [
        t for t in re.findall(r"[a-z0-9]{3,}", answer.lower())
        if t not in {"the", "and", "for", "with", "that", "this", "from", "based", "are", "was"}
    ]
    if not ans_tokens:
        return 1.0
    overlap = sum(1 for t in ans_tokens if t in ctx_tokens) / len(ans_tokens)
    return round(min(1.0, overlap * 1.35), 3)


def _print_comparison_table(current: Dict[str, Any], baseline: Optional[Dict[str, Any]]) -> None:
    print("\n" + "=" * 78)
    print("RAG EVALUATION SUMMARY")
    print("=" * 78)
    header = f"{'Metric':<30} | {'Baseline':>14} | {'Current':>14} | {'Delta':>10}"
    print(header)
    print("-" * 78)

    metrics = [
        ("recall@k", "Recall@k", False),
        ("mrr", "MRR", False),
        ("refusal_accuracy", "Refusal Accuracy", False),
        ("citation_validity", "Citation Validity", False),
        ("faithfulness", "Faithfulness", False),
        ("answer_point_hit_rate", "Answer Point Hit Rate", False),
        ("p50_total_ms", "Total Latency p50 (ms)", True),
        ("p95_total_ms", "Total Latency p95 (ms)", True),
    ]
    cur_m = current["metrics"]
    base_m = baseline["metrics"] if baseline else {}
    for key, label, lower_better in metrics:
        cval = cur_m.get(key, 0.0)
        bval = base_m.get(key)
        bstr = f"{bval:.3f}" if isinstance(bval, float) else (str(bval) if bval is not None else "N/A")
        cstr = f"{cval:.3f}" if isinstance(cval, float) else str(cval)
        if isinstance(bval, (int, float)) and isinstance(cval, (int, float)):
            diff = cval - bval
            sign = "+" if diff > 0 else ""
            dstr = f"{sign}{diff:.3f}"
        else:
            dstr = "-"
        print(f"{label:<30} | {bstr:>14} | {cstr:>14} | {dstr:>10}")

    print("\nPer-Stage Latency (ms):")
    print(f"{'Stage':<20} | {'p50 (ms)':>12} | {'p95 (ms)':>12}")
    print("-" * 50)
    for stage, vals in current["stage_latency_ms"].items():
        print(f"{stage:<20} | {vals['p50']:>12.2f} | {vals['p95']:>12.2f}")
    print("=" * 78 + "\n")


async def run_eval(save_baseline: bool = False) -> None:
    if not EVAL_PATH.exists():
        print(f"Missing eval set: {EVAL_PATH}")
        sys.exit(1)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    items = [
        json.loads(line)
        for line in EVAL_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    capture = _TimingsCaptureHandler()
    tel_logger = logging.getLogger("aicms.rag.telemetry")
    tel_logger.setLevel(logging.INFO)
    tel_logger.addHandler(capture)

    recall_hits = 0
    recall_total = 0
    mrr_sum = 0.0
    refusal_correct = 0
    refusal_total = 0
    citation_valid_count = 0
    citation_total = 0
    faithfulness_scores: List[float] = []
    point_hits = 0
    point_total = 0
    stage_samples: Dict[str, List[float]] = defaultdict(list)
    total_latencies: List[float] = []
    per_case_results: List[Dict[str, Any]] = []

    async with async_session_factory() as db:
        user = (await db.execute(select(User).limit(1))).scalar_one_or_none()
        k_service = KnowledgeService(db)
        p_service = PublicService(db)

        for idx, item in enumerate(items, start=1):
            surface = item["surface"]
            question = item["question"]
            should_refuse = bool(item.get("should_refuse", False))
            expected_sources = item.get("expected_sources", [])
            expected_points = [p.lower() for p in item.get("expected_answer_points", [])]

            t0 = time.perf_counter()
            trace_id: Optional[str] = None
            sources: List[Any] = []
            sufficient = False
            answer = ""

            if surface == "knowledge":
                hist = [
                    ChatTurn(role=h["role"], content=h["content"])
                    for h in item.get("history", [])
                ]
                res = await k_service.answer_with_rag(
                    question=question, user=user, history=hist or None
                )
                trace_id = res.trace_id
                sources = res.sources
                sufficient = res.sufficient_context
                answer = res.answer
            elif surface == "public_chat":
                hist = [
                    PublicChatTurn(role=h["role"], content=h["content"])
                    for h in item.get("history", [])
                ]
                res = await p_service.chat(
                    message=question,
                    history=hist,
                    role=item.get("role", "visitor"),
                )
                trace_id = res.trace_id
                sources = res.sources
                sufficient = res.sufficient_context
                answer = res.answer
            elif surface == "scoped_article":
                res = await p_service.ask_article(
                    slug=item["article_slug"], question=question
                )
                trace_id = res.trace_id
                sources = res.sources
                sufficient = res.sufficient_context
                answer = res.answer
            else:
                raise ValueError(f"Unknown surface: {surface}")

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            total_latencies.append(elapsed_ms)

            timings = capture.by_trace_id.get(trace_id or "", {})
            for st in (*RAG_STAGES, "total"):
                if st in timings:
                    stage_samples[st].append(float(timings[st]))

            # Recall@k & MRR
            if expected_sources and not should_refuse:
                recall_total += 1
                actual_strs = [_normalize_source_id(s) for s in sources]
                hit_rank: Optional[int] = None
                for rank, act in enumerate(actual_strs, start=1):
                    if any(_source_matches(exp, act) for exp in expected_sources):
                        hit_rank = rank
                        break
                if hit_rank is not None:
                    recall_hits += 1
                    mrr_sum += 1.0 / hit_rank

            # Refusal accuracy
            if should_refuse:
                refusal_total += 1
                if not sufficient:
                    refusal_correct += 1
            else:
                # Citation validity: non-refusal with expected sources has valid sources
                if expected_sources:
                    citation_total += 1
                    if sufficient and len(sources) > 0:
                        citation_valid_count += 1
                # Answer point check
                if expected_points:
                    point_total += 1
                    ans_l = answer.lower()
                    if any(pt in ans_l for pt in expected_points):
                        point_hits += 1
                # Faithfulness
                excerpts = [
                    getattr(s, "snippet", None) or getattr(s, "excerpt", "")
                    for s in sources
                ]
                if excerpts:
                    f_score = await _judge_faithfulness(question, answer, excerpts)
                    faithfulness_scores.append(f_score)

            per_case_results.append(
                {
                    "idx": idx,
                    "surface": surface,
                    "category": item.get("category"),
                    "should_refuse": should_refuse,
                    "sufficient_context": sufficient,
                    "source_count": len(sources),
                    "latency_ms": elapsed_ms,
                    "trace_id": trace_id,
                }
            )

    tel_logger.removeHandler(capture)

    stage_latency_ms = {}
    for st in (*RAG_STAGES, "total"):
        vals = stage_samples.get(st, total_latencies if st == "total" else [])
        stage_latency_ms[st] = {
            "p50": _percentile(vals, 0.50),
            "p95": _percentile(vals, 0.95),
        }

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_cases": len(items),
        "metrics": {
            "recall@k": round(recall_hits / recall_total, 4) if recall_total else 1.0,
            "mrr": round(mrr_sum / recall_total, 4) if recall_total else 1.0,
            "refusal_accuracy": round(refusal_correct / refusal_total, 4) if refusal_total else 1.0,
            "citation_validity": round(citation_valid_count / citation_total, 4) if citation_total else 1.0,
            "faithfulness": round(sum(faithfulness_scores) / len(faithfulness_scores), 4) if faithfulness_scores else 1.0,
            "answer_point_hit_rate": round(point_hits / point_total, 4) if point_total else 1.0,
            "p50_total_ms": _percentile(total_latencies, 0.50),
            "p95_total_ms": _percentile(total_latencies, 0.95),
        },
        "stage_latency_ms": stage_latency_ms,
        "cases": per_case_results,
    }

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_file = RESULTS_DIR / f"{date_str}.json"
    baseline_file = RESULTS_DIR / "baseline.json"

    baseline_data: Optional[Dict[str, Any]] = None
    if baseline_file.exists() and not save_baseline:
        baseline_data = json.loads(baseline_file.read_text(encoding="utf-8"))

    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if save_baseline or not baseline_file.exists():
        baseline_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Saved baseline -> {baseline_file}")

    print(f"Saved eval report ({len(items)} cases) -> {out_file}")
    _print_comparison_table(report, baseline_data)

    from scripts.eval_media import run_media_eval

    media_eval = await run_media_eval()
    docs_dir = Path(__file__).resolve().parent.parent.parent / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    failing = [
        c for c in per_case_results
        if (not c["sufficient_context"] and not c["should_refuse"])
        or (c["sufficient_context"] and c["should_refuse"])
        or c.get("faithfulness", 1.0) < 0.5
    ]
    md_lines = [
        "# AI Evaluation Report",
        "",
        f"Generated: `{report['timestamp']}` · Cases: `{len(items)}`",
        "",
        "## 1. RAG Metrics",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Recall@k | {report['metrics']['recall@k']} |",
        f"| MRR | {report['metrics']['mrr']} |",
        f"| Refusal Accuracy | {report['metrics']['refusal_accuracy']} |",
        f"| Citation Validity | {report['metrics']['citation_validity']} |",
        f"| Faithfulness | {report['metrics']['faithfulness']} |",
        f"| Answer Point Hit Rate | {report['metrics']['answer_point_hit_rate']} |",
        f"| Latency p50 (ms) | {report['metrics']['p50_total_ms']} |",
        f"| Latency p95 (ms) | {report['metrics']['p95_total_ms']} |",
        "",
        "## 2. Media Intelligence Evaluation (20 Labeled Images)",
        "",
        f"- **Cases:** {media_eval['cases']}",
        f"- **Average Tag Overlap:** {media_eval['avg_tag_overlap']}",
        f"- **Description Quality Pass Rate (<=40 words):** {media_eval['description_quality_pass_rate']}",
        "",
        "## 3. Hallucination & Retrieval Error Analysis",
        "",
    ]
    if not failing:
        md_lines.append("No failing cases in this run.")
    else:
        for fc in failing[:15]:
            cause = (
                "False refusal / retrieval miss (low vector similarity or offline 128-dim mismatch)"
                if not fc["sufficient_context"] and not fc["should_refuse"]
                else (
                    "False acceptance on out-of-scope query"
                    if fc["should_refuse"]
                    else "Low faithfulness overlap with retrieved passages"
                )
            )
            md_lines.append(
                f"- **{fc.get('id', 'case')}** (`{fc.get('surface', '')}`): {fc.get('question', '')} — *Cause:* {cause}"
            )
    (docs_dir / "AI_EVALUATION_REPORT.md").write_text(
        "\n".join(md_lines) + "\n", encoding="utf-8"
    )
    print(f"Saved markdown report -> {docs_dir / 'AI_EVALUATION_REPORT.md'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--save-baseline", action="store_true")
    args = parser.parse_args()
    asyncio.run(run_eval(save_baseline=args.save_baseline))
