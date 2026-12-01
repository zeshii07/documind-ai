
from app.services.retrieval_service import retrieval_service


def main():

    query = "Can you repair my air conditioner urgently?"

    print("\n--- Semantic Retrieval Test ---")
    print("Query:", query)

    response = retrieval_service.search(
        query=query,
        user_id="test_user_001",
        top_k=5
    )

    print("\nTotal results:", response["total_results"])

    for index, result in enumerate(response["results"], start=1):

        print(f"\n--- Result {index} ---")

        print("Vector ID:", result["vector_id"])
        print("Similarity:", result["similarity"])
        print("Distance:", result["distance"])
        print("Metadata:", result["metadata"])
        print("Content:", result["content"])

    print("\nRetrieval test completed!")


if __name__ == "__main__":
    main()
