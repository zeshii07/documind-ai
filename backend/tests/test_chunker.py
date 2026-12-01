from app.processors.chunker import chunk_text


sample_text = """
Machine learning is a branch of artificial intelligence.
Supervised learning uses labeled training data.
Unsupervised learning finds patterns in data.
Reinforcement learning uses rewards and penalties.
""" * 30


chunks = chunk_text(
    sample_text,
    chunk_size=300,
    overlap=50
)

for index, chunk in enumerate(chunks):
    print(f"\nChunk {index + 1}")
    print(chunk)

print("\nTotal chunks:", len(chunks))