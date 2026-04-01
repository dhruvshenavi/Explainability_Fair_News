from fastapi import APIRouter
import os

router = APIRouter()

@router.get("/")
def health_check():
    return {
        "status": "ok",
        "service": "FairNews Explainability",
        "model": "gemini-1.5-flash"
    }