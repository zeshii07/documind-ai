
import json
import sys
import time

from pathlib import Path
from statistics import mean

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.services.retrieval_service import retrieval_service


DATASET_PATH = Path(__file__).parent / "retrieval_dataset.json"
REPORT_PATH = Path(__file__).parent / "retrieval_report.json"

USER_ID = "1"
TOP_K = 5


def load_dataset():
    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATASET_PATH}"
        )

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def get_chunk_key(document_id, chunk_index):
    return str(document_id), int(chunk_index)


def evaluate_test(test):
    question = test["question"]
    expected_chunks = test["expected_relevant_chunks"]
    is_answerable = test["is_answerable"]

    start_time = time.perf_counter()

    response = retrieval_service.search(
        query=question,
        user_id=USER_ID,
        top_k=TOP_K
    )

    latency_ms = (time.perf_counter() - start_time) * 1000

    actual_chunks = response["results"]

    expected_keys = {
        get_chunk_key(
            chunk["document_id"],
            chunk["chunk_index"]
        )
        for chunk in expected_chunks
    }

    actual_keys = [
        get_chunk_key(
            chunk["metadata"]["document_id"],
            chunk["metadata"]["chunk_index"]
        )
        for chunk in actual_chunks
    ]

    relevant_positions = [
        index + 1
        for index, key in enumerate(actual_keys)
        if key in expected_keys
    ]

    relevant_retrieved = len(
        set(actual_keys).intersection(expected_keys)
    )

    if is_answerable:
        hit = int(relevant_retrieved > 0)

        precision = relevant_retrieved / TOP_K

        recall = (
            relevant_retrieved / len(expected_keys)
            if expected_keys else 0.0
        )

        reciprocal_rank = (
            1 / relevant_positions[0]
            if relevant_positions else 0.0
        )

        passed = bool(hit)

        rejected = None

    else:
        rejected = len(actual_chunks) == 0

        # For an unanswerable question, success means
        # that the system retrieved no chunks.
        passed = rejected

        hit = None
        precision = None
        recall = None
        reciprocal_rank = None

    return {
        "id": test["id"],
        "question": question,
        "category": test["category"],
        "is_answerable": is_answerable,
        "passed": passed,
        "expected_chunks": len(expected_keys),
        "retrieved_chunks": len(actual_chunks),
        "relevant_chunks_retrieved": relevant_retrieved,
        "hit": hit,
        "rejected": rejected,
        "precision_at_k": (
            round(precision, 4)
            if precision is not None else None
        ),
        "recall_at_k": (
            round(recall, 4)
            if recall is not None else None
        ),
        "reciprocal_rank": (
            round(reciprocal_rank, 4)
            if reciprocal_rank is not None else None
        ),
        "latency_ms": round(latency_ms, 2),
        "sources": [
            {
                "document_id": chunk["metadata"]["document_id"],
                "chunk_index": chunk["metadata"]["chunk_index"],
                "similarity": chunk["similarity"]
            }
            for chunk in actual_chunks
        ]
    }


def calculate_metrics(results):
    answerable = [
        result for result in results
        if result["is_answerable"]
    ]

    unanswerable = [
        result for result in results
        if not result["is_answerable"]
    ]

    if not results:
        return {}

    def average(values):
        return round(mean(values), 4) if values else 0.0

    return {
        "total_tests": len(results),

        "passed_tests": sum(
            result["passed"] for result in results
        ),

        "failed_tests": sum(
            not result["passed"] for result in results
        ),

        "overall_test_pass_rate": average([
            int(result["passed"]) for result in results
        ]),

        "answerable_questions": len(answerable),

        "hit_rate_at_k": average([
            result["hit"] for result in answerable
        ]),

        "mean_precision_at_k": average([
            result["precision_at_k"] for result in answerable
        ]),

        "mean_recall_at_k": average([
            result["recall_at_k"] for result in answerable
        ]),

        "mean_reciprocal_rank": average([
            result["reciprocal_rank"] for result in answerable
        ]),

        "unanswerable_questions": len(unanswerable),

        "unanswerable_rejection_rate": average([
            int(result["rejected"]) for result in unanswerable
        ]),

        "average_latency_ms": round(
            mean(result["latency_ms"] for result in results), 2
        )
    }


def main():
    dataset = load_dataset()

    print("\n========================================")
    print("       DOCUMIND AI RAG EVALUATION")
    print("========================================")

    print(f"Dataset: {dataset['dataset_name']}")
    print(f"Total tests: {len(dataset['tests'])}")
    print(f"Top K: {TOP_K}")
    print(f"User ID: {USER_ID}")

    results = []

    for test in dataset["tests"]:
        print("\n----------------------------------------")
        print(f"Running: {test['id']}")
        print(f"Question: {test['question']}")

        result = evaluate_test(test)
        results.append(result)

        status = "PASS" if result["passed"] else "FAIL"

        print(f"Status: {status}")
        print(f"Retrieved chunks: {result['retrieved_chunks']}")

        if result["is_answerable"]:
            print(
                "Relevant chunks retrieved: "
                f"{result['relevant_chunks_retrieved']}"
            )
            print(
                f"Precision@{TOP_K}: "
                f"{result['precision_at_k']}"
            )
            print(f"Recall@{TOP_K}: {result['recall_at_k']}")
        else:
            print(f"Correctly rejected: {result['rejected']}")

        print(f"Latency: {result['latency_ms']} ms")

    metrics = calculate_metrics(results)

    report = {
        "dataset": dataset["dataset_name"],
        "dataset_version": dataset["version"],
        "configuration": {
            "user_id": USER_ID,
            "top_k": TOP_K,
            "min_similarity": retrieval_service.DEFAULT_MIN_SIMILARITY
        },
        "metrics": metrics,
        "results": results
    }

    with open(REPORT_PATH, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, ensure_ascii=False)

    print("\n========================================")
    print("             FINAL RESULTS")
    print("========================================")

    for name, value in metrics.items():
        print(f"{name}: {value}")

    print(f"\nReport saved to: {REPORT_PATH}")
    print("========================================")


if __name__ == "__main__":
    main()
