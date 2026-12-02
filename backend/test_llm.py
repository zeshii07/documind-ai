
from app.services.llm_service import llm_service


def main():

    print("\n--- DocuMind AI: LLM Generation Test ---")

    prompt = (
        "Explain Retrieval-Augmented Generation (RAG) "
        "in simple words and provide one practical example."
    )

    system_prompt = (
        "You are DocuMind AI, an intelligent document "
        "assistant. Give clear, accurate and concise answers."
    )

    print("\nModel:", llm_service.model)
    print("Sending prompt to Ollama...\n")

    try:

        answer = llm_service.generate_response(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.2,
            max_tokens=500
        )

        print("--- Generated Answer ---\n")
        print(answer)

        print("\n--- Test Successful ---")

    except Exception as error:

        print("\n--- Test Failed ---")
        print("Error:", error)


if __name__ == "__main__":
    main()
