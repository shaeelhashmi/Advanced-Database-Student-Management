"""Application configuration loaded from environment variables."""

import os
from pathlib import Path
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

MONGODB_URI: str = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME: str = os.getenv("DATABASE_NAME", "UniversityDB")
COLLECTION_NAME: str = os.getenv("COLLECTION_NAME", "students")
PORT: int = int(os.getenv("PORT", "8000"))

