
from app.services.rag_service import rag_service


def main():

    print("\n====================================")
    print("       DOCUMIND AI - RAG TEST")
    print("====================================")

    user_id = "test_user_001"

    questions = [
        "Does the company provide emergency AC repair?",
        "Is emergency AC repair available 24 hours a day?",
        "Does the company provide laptop repair services?"
    ]

    for question in questions:

        print("\n------------------------------------")
        print("QUESTION:", question)
        print("------------------------------------")

        try:

            response = rag_service.ask(
                question=question,
                user_id=user_id,
                top_k=3
            )

            print("\nGENERATED ANSWER:")
            print(response["answer"])

            print("\nRETRIEVED CHUNKS:")
            print(response["retrieved_chunks"])

            print("\nSOURCES:")

            for source in response["sources"]:
                print(source)

            print("\nMODEL:", response["model"])

        except Exception as error:

            print("\nRAG TEST FAILED:")
            print(error)

            raise

    print("\n====================================")
    print("       RAG TEST COMPLETED")
    print("====================================")


if __name__ == "__main__":
    main()
