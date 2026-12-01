
from app.database.chroma import chroma_db


collection = chroma_db.get_collection()

print("\n--- ChromaDB Verification ---")

print("Total stored vectors:", collection.count())

# Display stored records.
records = collection.get(
    include=["documents", "metadatas"]
)

for index, vector_id in enumerate(records["ids"]):

    print("\nVector ID:", vector_id)

    print("Metadata:", records["metadatas"][index])

    print("Text:", records["documents"][index])

print("\nVerification completed!")
