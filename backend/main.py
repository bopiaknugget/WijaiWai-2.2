from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from core.config import settings
from core.pinecone_client import get_index, verify_index
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: verify Pinecone index
    logger.info("Verifying Pinecone index...")
    index = get_index()
    verify_index(index)
    logger.info("Pinecone index verified: dimension=1024, metric=cosine")
    yield
    # Shutdown: nothing to clean up


app = FastAPI(title="Wijaiwai API", version="0.1.0", lifespan=lifespan)

# CORS
origins = [origin.strip() for origin in settings.CORS_ORIGINS.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


from routers.upload import router as upload_router
from routers.note import router as note_router
from routers.documents import router as documents_router

app.include_router(upload_router)
app.include_router(note_router)
app.include_router(documents_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
