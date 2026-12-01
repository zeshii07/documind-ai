
from app.services.vectore_store_service import vector_store_service


# Sample document chunks for testing.
chunks = [
    {
        "chunk_index": 0,
        "page_number": 1,
        "content": (
            "Our company provides emergency AC repair services "
            "24 hours a day. Our technicians are available "
            "for urgent cooling system repairs."
        )
    },
    {
        "chunk_index": 1,
        "page_number": 2,
        "content": (
            "We also provide refrigerator maintenance, "
            "compressor replacement and regular cooling "
            "system inspections."
        )
    }
]


# Step 1: Index document chunks.
result = vector_store_service.index_chunks(
    chunks=chunks,
    document_id="demo_document_001",
    user_id="test_user_001"
)

print("\n--- Document Indexing Test ---")

print("Indexing result:", result)


# Step 2: Verify stored records.
collection = vector_store_service.collection

print("\n--- ChromaDB Verification ---")

stored_data = collection.get(
    where={
        "$and": [
            {"document_id": "demo_document_001"},
            {"user_id": "test_user_001"}
        ]
    },
    include=["documents", "metadatas"]
)

print("Total collection records:", collection.count())

print("Records for demo document:", len(stored_data["ids"]))


# Step 3: Display stored vectors' information.
for index, vector_id in enumerate(stored_data["ids"]):

    print("\nVector ID:", vector_id)

    print(
        "Metadata:",
        stored_data["metadatas"][index]
    )

    print(
        "Stored text:",
        stored_data["documents"][index]
    )


print("\nVector indexing test completed!")
