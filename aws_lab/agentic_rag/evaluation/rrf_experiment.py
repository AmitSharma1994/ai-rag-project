"""Offline rank-fusion exercise. The input rankings are illustrative, not model output."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict


def reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> list[dict]:
    """Fuse 1-based ranks; count a document only once within each input list."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer")
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        seen: set[str] = set()
        unique_rank = 0
        for document_id in ranking:
            if not isinstance(document_id, str) or not document_id.strip():
                raise ValueError("Document IDs must be nonempty strings")
            if document_id in seen:
                continue
            seen.add(document_id)
            unique_rank += 1
            scores[document_id] += 1 / (k + unique_rank)
    return [
        {"document_id": document_id, "rrf_score": round(score, 8)}
        for document_id, score in sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k", type=int, default=60)
    args = parser.parse_args()
    rankings = {
        "illustrative_sparse_ranking": ["travel-policy", "invoice-4821", "leave-policy"],
        "illustrative_dense_ranking": ["spend-guide", "travel-policy", "leave-policy"],
    }
    print(json.dumps({
        "question": "What rules apply to hotel invoice 4821?",
        "notice": "Handwritten rankings only: no BM25, embeddings, AWS, or model was run.",
        "formula": "sum(1 / (k + rank)); ranks start at 1",
        "k": args.k,
        "inputs": rankings,
        "fused": reciprocal_rank_fusion(list(rankings.values()), args.k),
        "interpretation": "RRF combines ranks, not raw scores. Its score is not a correctness probability.",
    }, indent=2))


if __name__ == "__main__":
    main()
