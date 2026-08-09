import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from app.logging_config import configure_logging
from app.rag.curriculum_index import get_curriculum_index
from app.routes.interview import router as interview_router
from app.routes.debug import router as debug_router
from app.routes.chat import router as chat_router

# Load environment variables from .env file if it exists
load_dotenv()

# Configure app logging (question day/topic per turn; answers are never logged)
configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Warm the in-memory curriculum RAG index on startup.
    get_curriculum_index()
    yield


# Create FastAPI Application instance
app = FastAPI(
    title="AI Interview Agent API",
    version="1.0.0",
    description="A FastAPI scaffold for the AI Interview Agent project.",
    lifespan=lifespan,
)

# CORS: comma-separated CORS_ORIGINS (e.g. Person B's frontend). When unset,
# all origins are allowed so any hackathon frontend can call the API.
cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]
allow_all_origins = not cors_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allow_all_origins else cors_origins,
    allow_credentials=not allow_all_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the interview router endpoints
app.include_router(interview_router)

# Include dev-only debug endpoints (not part of the submission surface)
app.include_router(debug_router)

# Include the frontend chat adapter (bridges Person B's React app to this API)
app.include_router(chat_router)
