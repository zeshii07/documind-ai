
from app.services.embedding_service import EmbeddingService

embedding_service = EmbeddingService()

text = "We provide emergency air conditioner repair services."

vector = embedding_service.generate_embedding(text)

print("Original text:")
print(text)

print("\nVector dimensions:")
print(len(vector))

print("\nFirst 10 vector values:")
print(vector[:10])

print("\nEmbedding test successful!")