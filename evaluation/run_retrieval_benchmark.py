"""Evaluate retrieval against the expected legal provision labels in benchmark_40.json.

Run with the backend API online and the three in-scope source PDFs ingested and embedded:
    python evaluation/run_retrieval_benchmark.py
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
DATASET = ROOT / "benchmark_40.json"
API_URL = os.environ.get("LEXSOURCE_API_URL", "http://127.0.0.1:8010").rstrip("/")
TOP_K = int(os.environ.get("LEXSOURCE_BENCHMARK_TOP_K", "5"))
ACCESS_TOKEN = os.environ.get("LEXSOURCE_ACCESS_TOKEN", "").strip()


def get_access_token() -> str:
    """Use a supplied session token or log in with environment credentials."""
    if ACCESS_TOKEN:
        return ACCESS_TOKEN

    email = os.environ.get("LEXSOURCE_EMAIL", "").strip()
    password = os.environ.get("LEXSOURCE_PASSWORD", "")
    if not email or not password:
        raise RuntimeError(
            "Authentication required. Set LEXSOURCE_ACCESS_TOKEN, or set both "
            "LEXSOURCE_EMAIL and LEXSOURCE_PASSWORD."
        )

    body = json.dumps({"email": email, "password": password}).encode("utf-8")
    request = urllib.request.Request(
        f"{API_URL}/api/v1/auth/login",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Login API returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Cannot connect to {API_URL}: {exc.reason}") from exc

    token = payload.get("access_token") if isinstance(payload, dict) else None
    if not isinstance(token, str) or not token.strip():
        raise RuntimeError("Login API did not return an access token.")
    return token.strip()


def search(question: str, access_token: str) -> list[dict[str, Any]]:
    body = json.dumps({"query": question, "limit": TOP_K}).encode("utf-8")
    request = urllib.request.Request(
        f"{API_URL}/api/v1/search",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {access_token}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Search API returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Cannot connect to {API_URL}: {exc.reason}") from exc
    return payload.get("results", [])


def main() -> int:
    try:
        access_token = get_access_token()
    except RuntimeError as exc:
        print(f"\nBenchmark authentication failed: {exc}", file=sys.stderr)
        return 2

    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    if len(dataset) != 40:
        raise ValueError(f"Expected exactly 40 benchmark questions, found {len(dataset)}")

    evaluated: list[dict[str, Any]] = []
    for index, item in enumerate(dataset, start=1):
        try:
            results = search(item["question"], access_token)
        except RuntimeError as exc:
            print(f"\nStopped at {item['id']}: {exc}", file=sys.stderr)
            return 2

        expected = set(item["expected_sections"])
        labels = [str(hit.get("citation_label", "")) for hit in results]
        rank = next((rank for rank, label in enumerate(labels, 1) if label in expected), None)
        evaluated.append({
            "id": item["id"],
            "source_pdf": item["source_pdf"],
            "expected_sections": sorted(expected),
            "retrieved_sections": labels,
            "hit_at_k": rank is not None,
            "reciprocal_rank": 1 / rank if rank else 0.0,
        })
        print(f"[{index:02}/40] {'HIT' if rank else 'MISS'} {item['id']}: "
              f"expected {', '.join(sorted(expected))}; got {', '.join(labels) or 'no results'}")

    hit_count = sum(item["hit_at_k"] for item in evaluated)
    mrr = sum(item["reciprocal_rank"] for item in evaluated) / len(evaluated)
    report = {
        "api_url": API_URL,
        "top_k": TOP_K,
        "question_count": len(evaluated),
        "recall_at_k": hit_count / len(evaluated),
        "mrr_at_k": mrr,
        "results": evaluated,
    }
    output_path = ROOT / "results" / "retrieval_benchmark_latest.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nRecall@{TOP_K}: {hit_count}/{len(evaluated)} ({report['recall_at_k']:.1%})")
    print(f"MRR@{TOP_K}: {mrr:.3f}")
    print(f"Detailed report: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
