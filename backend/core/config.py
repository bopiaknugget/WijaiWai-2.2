from pathlib import Path
from pydantic_settings import BaseSettings

_ENV_FILE = Path(__file__).parent.parent / ".env"


class Settings(BaseSettings):
    PINECONE_API_KEY: str
    OPENTHAIGPT_API_KEY: str
    PINECONE_INDEX_NAME: str = "wijaiwai"
    OPENTHAIGPT_URL: str = "http://thaillm.or.th/api/openthaigpt/v1/chat/completions"
    CORS_ORIGINS: str = "http://localhost:3000"
    MAX_FILE_SIZE_MB: int = 20
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 150

    model_config = {"env_file": str(_ENV_FILE), "env_file_encoding": "utf-8"}


settings = Settings()
