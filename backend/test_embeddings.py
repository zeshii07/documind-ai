
from app.services.embedding_service import EmbeddingService
from math import sqrt


embedding_service = EmbeddingService()


# Calculate actual cosine similarity.
def cosine_similarity(vector_a, vector_b):

    dot_product = sum(
        a * b for a, b in zip(vector_a, vector_b)
    )

    magnitude_a = sqrt(sum(a * a for a in vector_a))
    magnitude_b = sqrt(sum(b * b for b in vector_b))

    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0

    return dot_product / (magnitude_a * magnitude_b)


# Test 1: Single embedding
text = "Our company provides emergency AC repair services."

vector = embedding_service.generate_embedding(text)

print("\n--- Single Embedding Test ---")
print("Vector dimensions:", len(vector))
print("First 10 values:", vector[:10])


# Test 2: Multiple document embeddings
texts = [
    "We provide emergency air conditioner repair.",
    "Our technicians repair cooling systems at night.",
    "The university offers computer science courses."
]

vectors = embedding_service.generate_embeddings(texts)

print("\n--- Batch Embedding Test ---")
print("Input texts:", len(texts))
print("Generated vectors:", len(vectors))

for index, item in enumerate(vectors):
    print(f"Chunk {index}: {len(item)} dimensions")


# Test 3: Semantic similarity
print("\n--- Similarity Test ---")

similarity_1 = cosine_similarity(vectors[0], vectors[1])
similarity_2 = cosine_similarity(vectors[0], vectors[2])

print("AC repair vs cooling repair:", similarity_1)
print("AC repair vs computer science:", similarity_2)


# Test 4: Query embedding
question = "Can I get emergency air conditioner repair?"

query_vector = embedding_service.generate_embedding(
    question,
    task="search_query"
)

print("\n--- Query Embedding Test ---")
print("Query vector dimensions:", len(query_vector))

print("\nAll tests completed!")
