"""Evaluate the RAG pipeline against backend/evals/rag_testset.jsonl."""

import asyncio
import csv
import json
import sys
import time
from pathlib import Path

from sqlalchemy import select

from app.db.models.user import User
from app.db.session import async_session_factory
from app.services.knowledge_service import KnowledgeService

EVAL_PATH = Path(__file__).resolve().parent.parent / "evals" / "rag_testset.jsonl"
OUT_CSV = Path(__file__).resolve().parent.parent / "evals" / "rag_eval_results.csv"


async def run_eval() -> None:
    if not EVAL_PATH.exists():
        print(f"Missing eval set: {EVAL_PATH}")
        sys.exit(1)

    items = [
        json.loads(line)
        for line in EVAL_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    async with async_session_factory() as db:
        user = (await db.execute(select(User).limit(1))).scalar_one_or_none()
        service = KnowledgeService(db)

        rows = []
        latencies = []
        refusal_total = 0
        refusal_correct = 0
        answerable_total = 0
        fact_hits = 0

        for item in items:
            t0 = time.perf_counter()
            res = await service.answer_with_rag(question=item["question"], user=user)
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
            latencies.append(elapsed_ms)

            if item.get("answerable", True):
                answerable_total += 1
                expected = [f.lower() for f in item.get("expected_facts", [])]
                ans_lower = res.answer.lower()
                matched = all(f in ans_lower for f in expected) if expected else res.sufficient_context
                if matched:
                    fact_hits += 1
            else:
                refusal_total += 1
                if not res.sufficient_context:
                    refusal_correct += 1

            rows.append(
                {
                    "question": item["question"],
                    "answerable": item.get("answerable", True),
                    "sufficient_context": res.sufficient_context,
                    "source_count": len(res.sources),
                    "latency_ms": elapsed_ms,
                    "trace_id": res.trace_id,
                }
            )

    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"Evaluated {len(items)} questions -> {OUT_CSV}")
    if answerable_total:
        print(f"Answerable fact hit rate: {fact_hits}/{answerable_total}")
    if refusal_total:
        print(f"Correct refusal rate: {refusal_correct}/{refusal_total}")
    if latencies:
        latencies.sort()
        p50 = latencies[len(latencies) // 2]
        print(f"Latency p50: {p50} ms")


if __name__ == "__main__":
    asyncio.run(run_eval())
