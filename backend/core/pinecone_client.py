from pinecone import Pinecone
from core.config import settings

pc = Pinecone(api_key=settings.PINECONE_API_KEY)


def get_index():
    """Get the Pinecone index, creating it if needed via create_index_for_model."""
    index_name = settings.PINECONE_INDEX_NAME
    existing = pc.list_indexes()
    index_names = [idx.name for idx in existing.indexes] if hasattr(existing, 'indexes') else [idx['name'] for idx in existing]
    if index_name not in index_names:
        from pinecone import ServerlessSpec  # noqa: F401 — imported for context, create_index_for_model uses it internally
        pc.create_index_for_model(
            name=index_name,
            cloud="aws",
            region="us-east-1",
            embed={
                "model": "multilingual-e5-large",
                "field_map": {"text": "text"}
            }
        )
    index = pc.Index(index_name)
    return index


def verify_index(index):
    """Assert index dimension is 1024. Raises ValueError if wrong."""
    index.describe_index_stats()
    # For newly created indexes, dimension is in the index description
    index_desc = pc.describe_index(settings.PINECONE_INDEX_NAME)
    dimension = index_desc.dimension
    if dimension != 1024:
        raise ValueError(
            f"Pinecone index dimension is {dimension}, expected 1024. "
            "Delete and recreate the index."
        )
    return True
