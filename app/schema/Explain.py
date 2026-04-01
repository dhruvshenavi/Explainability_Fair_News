# from pydantic import BaseModel, Field
# from typing import List, Optional, Dict


# class ScoredSentence(BaseModel):
#     sent: str = Field(..., description="Sentence from the article")
#     target: str = Field(..., description="Target entity, e.g. bjp or congress")
#     label: str = Field(..., description="Predicted stance label, e.g. pro, anti, neutral")
#     score: float = Field(..., description="Bias score for the sentence with respect to the target")


# class ExplainRequest(BaseModel):
#     bjp_axis: float = Field(..., description="Aggregate axis score for BJP")
#     congress_axis: float = Field(..., description="Aggregate axis score for Congress")
#     scored_list: List[ScoredSentence] = Field(..., description="Sentence-level scored outputs from previous model")
#     article_summary: Optional[str] = Field(
#         default=None,
#         description="Optional summary of the article for better explanation grounding"
#     )


# class ExplainResponse(BaseModel):
#     bias_explanation: str
#     overall_interpretation: str
#     axis_analysis: Dict[str, str]
#     evidence: List[str]
#     confidence_note: str

from pydantic import BaseModel, Field
from typing import List, Dict, Optional


class ScoredSentence(BaseModel):
    sent: str
    target: str
    label: str
    score: float


class AlternativeSource(BaseModel):
    source: str
    title: str
    url: str
    why_suggested: str


class ExplainRequest(BaseModel):
    bjp_axis: float
    congress_axis: float
    scored_list: List[ScoredSentence]
    article_summary: Optional[str] = None


class ExplainResponse(BaseModel):
    bias_explanation: str
    overall_interpretation: str
    axis_analysis: Dict[str, str]
    evidence: List[str]
    confidence_note: str
    alternative_sources: List[AlternativeSource] = Field(default_factory=list)