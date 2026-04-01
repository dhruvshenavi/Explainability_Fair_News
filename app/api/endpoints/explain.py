from fastapi import APIRouter, HTTPException
from app.schema.Explain import ExplainRequest, ExplainResponse
from app.services.explain_service import generate_explanation

router = APIRouter()

@router.post("/", response_model=ExplainResponse)
def explain(req: ExplainRequest):
    try:
        result = generate_explanation(req)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))