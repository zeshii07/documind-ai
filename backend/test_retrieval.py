
from app.services.retrieval_service import retrieval_service


USER_ID = "YOUR_USER_ID"
DOCUMENT_ID = "3"


def run_test(question: str):

    print("\n" + "=" * 65)
    print("QUESTION:", question)
    print("=" * 65)

    result = retrieval_service.search(
        query=question,
        user_id=USER_ID,
        document_id=DOCUMENT_ID,
        top_k=5,
        min_similarity=0.65
    )

    print("Candidates:", result["candidate_count"])
    print("Accepted:", result["total_results"])
    print("Threshold:", result["min_similarity"])

    if not result["results"]:
        print("No sufficiently relevant chunks found.")
        return

    for index, chunk in enumerate(result["results"], start=1):

        print(f"\nChunk {index}")
        print("Similarity:", chunk["similarity"])
        print("Page:", chunk["metadata"].get("page_number"))
        print("Content:", chunk["content"][:300])


if __name__ == "__main__":

    # Test 1: Relevant question
    run_test(
        "What skills does this document describe?"
    )

    # Test 2: Unrelated question
    run_test(
        "What Python programming frameworks does this person know?"
    )

    # Test 3: Another unrelated question
    run_test(
        "What is the company's cybersecurity policy?"
    )
