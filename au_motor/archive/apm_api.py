from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, validator
from typing import Optional, Any, Dict
from australian_personal_motor import COVERAGE_OPTIONS, evaluate, summarize

app = FastAPI(
    title="Australian Personal Motor Decision API",
    version="1.0.0",
    description=(
        "FastAPI wrapper for the Australian Personal Motor decision logic.\n\n"
        "Endpoints:\n"
        "- GET /health\n"
        "- GET /coverages\n"
        "- POST /evaluate\n"
        "- POST /summarize"
    ),
)

from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace * with your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



class EvaluateRequest(BaseModel):
    coverage: str = Field(..., description=f"One of: {COVERAGE_OPTIONS}")
    market_value: Optional[float] = Field(None, description="Vehicle market value (for Comprehensive)")

    @validator("coverage")
    def validate_coverage(cls, v: str) -> str:
        if v not in COVERAGE_OPTIONS:
            raise ValueError(f"coverage must be one of {COVERAGE_OPTIONS}")
        return v


class EvaluateResponse(BaseModel):
    product: str
    coverage: str
    available_terms: Dict[str, Dict[str, Any]]
    messages: list[str]


    
@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/coverages")
def coverages() -> dict:
    return {"options": COVERAGE_OPTIONS}


@app.post("/evaluate", response_model=EvaluateResponse)
def evaluate_endpoint(req: EvaluateRequest):
    try:
        inputs = {}
        if req.market_value is not None:
            inputs["market_value"] = req.market_value
        result = evaluate(req.coverage, inputs)
        return result.to_dict()
    except Exception as ex:
        raise HTTPException(status_code=400, detail=str(ex))


@app.post("/summarize", response_model=EvaluateResponse)
def summarize_endpoint(req: EvaluateRequest):
    try:
        inputs = {}
        if req.market_value is not None:
            inputs["market_value"] = req.market_value
        return summarize(req.coverage, inputs)
    except Exception as ex:
        raise HTTPException(status_code=400, detail=str(ex))


# Optional: local dev server (uvicorn)
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("apm_api:app", host="0.0.0.0", port=8000, reload=False)
