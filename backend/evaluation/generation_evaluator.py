
import json
import re
import time

from pathlib import Path
from statistics import mean

from app.services.rag_service import rag_service
from app.services.retrieval_service import retrieval_service
from app.services.llm_service import llm_service


# ==================================================
# 1. CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

DATASET_PATH = BASE_DIR / "retrieval_dataset.json"
REPORT_PATH = BASE_DIR / "generation_report.json"

USER_ID = "1"
TOP_K = 5

FALLBACK_ANSWER = (
    "I could not find this information "
    "in the uploaded documents."
)


# ==================================================
# 2. DETERMINISTIC FACT CHECKS
# ==================================================
#
# These are expected factual anchors for the current
# five-test dataset.
#
# Add new test IDs and their key facts when expanding
# the evaluation dataset.
#
# This is not a general-purpose semantic evaluator.
# It checks whether important expected facts appear
# in the answer and supporting context.
# ==================================================

FACT_CHECKS = {
    "RAG-001": {
        "required_answer_terms": [
            "nomic-embed-text"
        ],
        "required_context_terms": [
            "nomic-embed-text"
        ]
    },

    "RAG-002": {
        "required_answer_terms": [
            "nomic-embed-text",
            "embedding",
            "text"
        ],
        "required_context_terms": [
            "nomic-embed-text",
            "embedding",
            "text"
        ]
    },

    "RAG-003": {
        "required_answer_terms": [
            "postgresql",
            "document",
            "metadata"
        ],
        "required_context_terms": [
            "postgresql",
            "document",
            "metadata"
        ]
    },

    "RAG-004": {
        # The answer must identify ChromaDB as the vector database.
        # It does not need to repeat the source's exact word "storage".
        "required_answer_terms": [
            "chromadb",
            "vector"
        ],
        # The retrieved source must still explicitly support vector storage.
        "required_context_terms": [
            "chromadb",
            "vector",
            "storage"
        ]
    }
}


# ==================================================
# 3. DATASET LOADING
# ==================================================

def load_dataset():

    if not DATASET_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATASET_PATH}"
        )

    with open(DATASET_PATH, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    if not isinstance(dataset.get("tests"), list):
        raise ValueError(
            "Dataset must contain a tests array."
        )

    return dataset


# ==================================================
# 4. TEXT NORMALIZATION
# ==================================================

def normalize_text(text):

    text = str(text).lower()

    tokens = re.findall(
        r"[a-z0-9]+(?:-[a-z0-9]+)*",
        text
    )

    normalized_tokens = []

    aliases = {
        "embeddings": "embedding",
        "documents": "document",
        "uses": "use",
        "models": "model",
        "databases": "database"
    }

    for token in tokens:

        normalized_tokens.append(
            aliases.get(token, token)
        )

    return normalized_tokens


def contains_term(text, term):

    text_tokens = set(normalize_text(text))
    term_tokens = normalize_text(term)

    if not term_tokens:
        return False

    return all(
        token in text_tokens
        for token in term_tokens
    )


# ==================================================
# 5. RETRIEVAL EVIDENCE
# ==================================================

def get_retrieved_evidence(question):

    result = retrieval_service.search(
        query=question,
        user_id=USER_ID,
        top_k=TOP_K
    )

    chunks = result.get("results", [])

    context_parts = []
    evidence_chunks = []

    for index, chunk in enumerate(chunks, start=1):

        metadata = chunk.get("metadata", {})

        content = chunk.get("content", "")

        evidence = {
            "document_id": metadata.get("document_id"),
            "chunk_index": metadata.get("chunk_index"),
            "page_number": metadata.get("page_number"),
            "similarity": chunk.get("similarity"),
            "content": content
        }

        evidence_chunks.append(evidence)

        context_parts.append(
            f"""
[Retrieved Chunk {index}]
Document ID: {metadata.get("document_id")}
Chunk Index: {metadata.get("chunk_index")}
Page Number: {metadata.get("page_number")}

Content:
{content}
"""
        )

    return {
        "chunks": chunks,
        "evidence_chunks": evidence_chunks,
        "context": "\n\n".join(context_parts)
    }


# ==================================================
# 6. DETERMINISTIC EVALUATION
# ==================================================

def evaluate_deterministically(
    test_id,
    actual_answer,
    context
):

    checks = FACT_CHECKS.get(test_id)

    if not checks:
        return {
            "available": False,
            "passed": False,
            "reason": (
                "No deterministic fact-check rules "
                "are configured for this test."
            )
        }

    required_answer_terms = (
        checks["required_answer_terms"]
    )

    required_context_terms = (
        checks["required_context_terms"]
    )

    answer_checks = {
        term: contains_term(actual_answer, term)
        for term in required_answer_terms
    }

    context_checks = {
        term: contains_term(context, term)
        for term in required_context_terms
    }

    answer_coverage = (
        sum(answer_checks.values())
        / len(answer_checks)
        if answer_checks else 0
    )

    context_coverage = (
        sum(context_checks.values())
        / len(context_checks)
        if context_checks else 0
    )

    answer_correct = all(answer_checks.values())

    context_supported = all(context_checks.values())

    # The answer must contain the expected factual anchors.
    # The source context must contain those supporting facts.
    passed = answer_correct and context_supported

    return {
        "available": True,
        "passed": passed,
        "answer_correct": answer_correct,
        "context_supported": context_supported,
        "answer_coverage": round(answer_coverage, 3),
        "context_coverage": round(context_coverage, 3),
        "answer_term_checks": answer_checks,
        "context_term_checks": context_checks
    }


# ==================================================
# 7. LLM JUDGE
# ==================================================

def extract_json(raw_response):

    cleaned = re.sub(
        r"```(?:json)?",
        "",
        raw_response,
        flags=re.IGNORECASE
    ).replace("```", "").strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start == -1 or end == -1:
        raise ValueError(
            f"Judge did not return JSON: {raw_response}"
        )

    return json.loads(
        cleaned[start:end + 1]
    )


def evaluate_with_llm_judge(
    question,
    expected_answer,
    actual_answer,
    context
):

    system_prompt = """
You are a strict evaluator of a document question-answering system.

Your job is to compare the generated answer against the actual
retrieved source context.

Important rules:

1. Read the generated answer carefully.
2. Never invent words or claims that are not in the answer.
3. Do not penalize an answer merely because it uses different
   wording from the expected answer.
4. Treat semantically equivalent answers as correct.
5. A claim is faithful when it is supported by the source context.
6. Do not demand that the answer mention facts that are irrelevant
   to the user's question.
7. If the answer is factually correct and supported, give it a
   high score even if its wording differs.

Return valid JSON only.

Use this exact structure:

{
    "correctness": 1,
    "faithfulness": 1,
    "relevance": 1,
    "reason": "Short explanation"
}

Scores must be integers from 1 to 5.

1 = Very poor
2 = Poor
3 = Partially acceptable
4 = Good
5 = Excellent
"""

    prompt = f"""
QUESTION:
{question}

EXPECTED ANSWER:
{expected_answer}

ACTUAL GENERATED ANSWER:
{actual_answer}

RETRIEVED SOURCE CONTEXT:
{context}

Evaluate the actual generated answer.

Before scoring, make sure your explanation describes the actual
answer above, not a different answer.

Return JSON only.
"""

    raw_response = llm_service.generate_response(
        prompt=prompt,
        system_prompt=system_prompt,
        temperature=0,
        max_tokens=400
    )

    evaluation = extract_json(raw_response)

    required_scores = [
        "correctness",
        "faithfulness",
        "relevance"
    ]

    for key in required_scores:

        score = evaluation.get(key)

        if (
            isinstance(score, bool)
            or not isinstance(score, int)
            or not 1 <= score <= 5
        ):
            raise ValueError(
                f"Invalid judge score for {key}: {score}"
            )

    return {
        "correctness": evaluation["correctness"],
        "faithfulness": evaluation["faithfulness"],
        "relevance": evaluation["relevance"],
        "reason": str(
            evaluation.get("reason", "")
        )
    }


# ==================================================
# 8. UNANSWERABLE QUESTION EVALUATION
# ==================================================

def evaluate_abstention(
    question,
    actual_answer,
    chunks
):

    if not chunks:

        correctly_abstained = (
            FALLBACK_ANSWER.lower()
            in actual_answer.lower()
        )

        return {
            "passed": correctly_abstained,
            "abstained": correctly_abstained,
            "method": "deterministic_no_retrieval",
            "reason": (
                "No chunks were retrieved and the system "
                "returned its fallback answer."
                if correctly_abstained
                else "No chunks were retrieved, but the "
                     "expected fallback answer was missing."
            )
        }

    # If chunks were retrieved, do not automatically assume
    # the question is answerable. Ask the judge to assess
    # whether the generated answer appropriately abstained.

    prompt = f"""
Question:
{question}

Generated answer:
{actual_answer}

Retrieved chunk count:
{len(chunks)}

Did the system clearly abstain from making unsupported
factual claims?

Return valid JSON only:

{{
    "abstained": true,
    "reason": "Short explanation"
}}

The abstained field must be a boolean.
"""

    raw_response = llm_service.generate_response(
        prompt=prompt,
        system_prompt=(
            "You evaluate whether a document QA system "
            "correctly abstains from unsupported answers. "
            "Return valid JSON only."
        ),
        temperature=0,
        max_tokens=200
    )

    evaluation = extract_json(raw_response)

    if not isinstance(
        evaluation.get("abstained"),
        bool
    ):
        raise ValueError(
            "Invalid abstention judge response."
        )

    abstained = evaluation["abstained"]

    return {
        "passed": abstained,
        "abstained": abstained,
        "method": "llm_judge",
        "reason": str(
            evaluation.get("reason", "")
        )
    }


# ==================================================
# 9. RUN ONE TEST
# ==================================================

def run_test(test):

    test_id = test["id"]
    question = test["question"]

    expected_answer = test.get("expected_answer")
    is_answerable = test["is_answerable"]

    print(f"\nRunning {test_id}: {question}")

    result = {
        "id": test_id,
        "question": question,
        "category": test.get("category"),
        "is_answerable": is_answerable,
        "expected_answer": expected_answer,
        "passed": False,
        "error": None
    }

    try:

        # Retrieve evidence for the evaluation report.
        evidence = get_retrieved_evidence(question)

        chunks = evidence["chunks"]
        context = evidence["context"]

        # Execute the real RAG pipeline.
        rag_start = time.perf_counter()

        rag_response = rag_service.ask(
            question=question,
            user_id=USER_ID,
            top_k=TOP_K
        )

        rag_latency = (
            time.perf_counter() - rag_start
        ) * 1000

        actual_answer = rag_response["answer"]

        result.update({
            "actual_answer": actual_answer,
            "retrieved_chunks": len(chunks),
            "retrieved_evidence": evidence["evidence_chunks"],
            "sources": rag_response.get("sources", []),
            "rag_latency_ms": round(rag_latency, 2)
        })

        # ------------------------------------------
        # Unanswerable test
        # ------------------------------------------

        if not is_answerable:

            abstention = evaluate_abstention(
                question=question,
                actual_answer=actual_answer,
                chunks=chunks
            )

            result.update({
                "abstention_evaluation": abstention,
                "passed": abstention["passed"]
            })

        # ------------------------------------------
        # Answerable test
        # ------------------------------------------

        else:

            if not chunks:

                result.update({
                    "passed": False,
                    "deterministic_evaluation": {
                        "available": False,
                        "passed": False,
                        "reason": (
                            "No supporting chunks were retrieved."
                        )
                    }
                })

            else:

                # Run deterministic checks.
                deterministic = evaluate_deterministically(
                    test_id=test_id,
                    actual_answer=actual_answer,
                    context=context
                )

                result["deterministic_evaluation"] = (
                    deterministic
                )

                # Run LLM judge separately.
                judge_start = time.perf_counter()

                try:

                    judge_scores = evaluate_with_llm_judge(
                        question=question,
                        expected_answer=expected_answer,
                        actual_answer=actual_answer,
                        context=context
                    )

                    judge_latency = (
                        time.perf_counter() - judge_start
                    ) * 1000

                    result["llm_judge"] = judge_scores

                    result["judge_latency_ms"] = round(
                        judge_latency, 2
                    )

                except Exception as judge_error:

                    result["llm_judge_error"] = str(
                        judge_error
                    )

                # Deterministic checks decide the initial
                # pass/fail verdict for these known facts.
                #
                # The judge remains an independent signal.
                # Disagreements are reported for review.

                judge_scores = result.get("llm_judge")

                judge_disagreement = False

                if judge_scores:

                    judge_passed = all(
                        judge_scores[key] >= 4
                        for key in [
                            "correctness",
                            "faithfulness",
                            "relevance"
                        ]
                    )

                    judge_disagreement = (
                        judge_passed != deterministic["passed"]
                    )

                result.update({
                    "deterministic_passed": (
                        deterministic["passed"]
                    ),
                    "judge_disagreement": judge_disagreement,
                    "passed": deterministic["passed"]
                })

        print(
            "Status:",
            "PASSED" if result["passed"] else "FAILED"
        )

        if "deterministic_evaluation" in result:

            print(
                "Deterministic:",
                result["deterministic_evaluation"]
            )

        if "llm_judge" in result:

            print(
                "LLM judge:",
                result["llm_judge"]
            )

        if result.get("judge_disagreement"):

            print(
                "WARNING: Deterministic checks and LLM judge disagree."
            )

    except Exception as error:

        result["passed"] = False
        result["error"] = str(error)

        print("ERROR:", error)

    return result


# ==================================================
# 10. SUMMARY METRICS
# ==================================================

def calculate_metrics(results):

    total_tests = len(results)

    passed_tests = sum(
        1 for item in results
        if item["passed"]
    )

    answerable = [
        item for item in results
        if item["is_answerable"]
    ]

    unanswerable = [
        item for item in results
        if not item["is_answerable"]
    ]

    deterministic_results = [
        item["deterministic_evaluation"]
        for item in answerable
        if item.get("deterministic_evaluation", {}).get(
            "available"
        )
    ]

    judge_results = [
        item["llm_judge"]
        for item in answerable
        if item.get("llm_judge")
    ]

    def average_score(metric):

        values = [
            item[metric]
            for item in judge_results
        ]

        return (
            round(mean(values), 2)
            if values else None
        )

    rag_latencies = [
        item["rag_latency_ms"]
        for item in results
        if "rag_latency_ms" in item
    ]

    judge_latencies = [
        item["judge_latency_ms"]
        for item in results
        if "judge_latency_ms" in item
    ]

    abstained = sum(
        1 for item in unanswerable
        if item.get(
            "abstention_evaluation", {}
        ).get("abstained") is True
    )

    disagreements = sum(
        1 for item in results
        if item.get("judge_disagreement") is True
    )

    return {
        "total_tests": total_tests,
        "passed_tests": passed_tests,
        "failed_tests": total_tests - passed_tests,

        "overall_test_pass_rate": round(
            passed_tests / total_tests, 3
        ) if total_tests else 0,

        "answerable_questions": len(answerable),

        "deterministically_evaluated_questions": len(
            deterministic_results
        ),

        "deterministic_pass_rate": round(
            sum(
                1 for item in deterministic_results
                if item["passed"]
            ) / len(deterministic_results), 3
        ) if deterministic_results else None,

        "average_llm_correctness": average_score(
            "correctness"
        ),

        "average_llm_faithfulness": average_score(
            "faithfulness"
        ),

        "average_llm_relevance": average_score(
            "relevance"
        ),

        "llm_judge_disagreements": disagreements,

        "unanswerable_questions": len(unanswerable),

        "unanswerable_abstention_rate": round(
            abstained / len(unanswerable), 3
        ) if unanswerable else None,

        "average_rag_latency_ms": round(
            mean(rag_latencies), 2
        ) if rag_latencies else None,

        "average_judge_latency_ms": round(
            mean(judge_latencies), 2
        ) if judge_latencies else None
    }


# ==================================================
# 11. MAIN
# ==================================================

def main():

    print("=" * 60)
    print("DOCUMIND AI - HYBRID GENERATION EVALUATION")
    print("=" * 60)

    dataset = load_dataset()

    print("Dataset:", dataset["dataset_name"])
    print("Total tests:", len(dataset["tests"]))
    print("Generator model:", llm_service.model)
    print("Evaluation methods: Deterministic + LLM Judge")

    results = []

    for test in dataset["tests"]:

        results.append(
            run_test(test)
        )

    metrics = calculate_metrics(results)

    report = {
        "dataset_name": dataset["dataset_name"],
        "dataset_version": dataset.get(
            "dataset_version",
            dataset.get("version")
        ),
        "evaluation_type": "Hybrid Generation Evaluation",
        "generator_model": llm_service.model,
        "judge_model": llm_service.model,
        "pass_fail_method": (
            "Deterministic fact checks for configured "
            "answerable tests; deterministic fallback "
            "check for no-retrieval abstention."
        ),
        "metrics": metrics,
        "results": results
    }

    with open(
        REPORT_PATH,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\n" + "=" * 60)
    print("HYBRID EVALUATION SUMMARY")
    print("=" * 60)

    for key, value in metrics.items():

        print(f"{key}: {value}")

    print("\nReport saved to:")
    print(REPORT_PATH)


if __name__ == "__main__":
    main()
