
from app.database.chroma import chroma_db


# Get our collection.
collection = chroma_db.get_collection()


print("\n--- ChromaDB Connection Test ---")

print("Collection name:", collection.name)

print("Collection count:", collection.count())

print("Database initialized successfully!")

print("\nChromaDB test completed!")
