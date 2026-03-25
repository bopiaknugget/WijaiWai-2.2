import logging
from fastapi import APIRouter, HTTPException
from models.schemas import DocumentListResponse, DocumentInfo, DeleteResponse, TitleUpdateRequest
from services.storage import list_documents, delete_document, delete_summary, update_document_title, get_document
from core.pinecone_client import get_index, pc
from core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["documents"])


@router.get("/documents", response_model=DocumentListResponse)
async def get_documents():
    """Return list of all stored documents."""
    docs = list_documents()
    return DocumentListResponse(
        documents=[DocumentInfo(**doc) for doc in docs]
    )


@router.delete("/documents/{doc_id}", response_model=DeleteResponse)
async def remove_document(doc_id: str):
    """
    Delete a document: remove all Pinecone vectors by doc_id filter,
    then remove from documents.json and summaries.json.
    """
    # Check document exists
    doc = get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        # Delete vectors from Pinecone by doc_id metadata filter
        index = get_index()
        index.delete(filter={"doc_id": {"$eq": doc_id}})
        logger.info(f"Deleted Pinecone vectors for doc_id={doc_id}")
    except Exception as e:
        logger.warning(f"Pinecone delete failed for {doc_id}: {e}")
        # Continue with local cleanup even if Pinecone fails

    # Remove from local storage
    delete_document(doc_id)
    delete_summary(doc_id)

    return DeleteResponse(deleted=True, doc_id=doc_id)


@router.put("/documents/{doc_id}/title")
async def edit_document_title(doc_id: str, request: TitleUpdateRequest):
    """Update a document's title."""
    success = update_document_title(doc_id, request.title)
    if not success:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"doc_id": doc_id, "title": request.title}
