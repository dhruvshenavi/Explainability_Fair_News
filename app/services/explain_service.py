import os
import json
from typing import Dict, Any, List

import google.generativeai as genai

from app.schema.Explain import ExplainRequest, ExplainResponse

#from app.services.search_service import fetch_alternative_sources

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
model = genai.GenerativeModel(MODEL_NAME)


def normalize_interpretation(bjp_axis: float, congress_axis: float) -> str:
    """
    Deterministic fallback for overall_interpretation.
    Priority is based on stronger absolute axis when both are meaningful.
    """
    if abs(bjp_axis) < 2 and abs(congress_axis) < 2:
        return "Mostly neutral framing"

    if abs(bjp_axis) >= 3 and abs(congress_axis) >= 3:
        return "Mixed framing"

    if bjp_axis <= -3:
        return "Anti-BJP framing"
    if bjp_axis >= 3:
        return "Pro-BJP framing"
    if congress_axis <= -3:
        return "Anti-Congress framing"
    if congress_axis >= 3:
        return "Pro-Congress framing"

    return "Mixed framing"


def axis_to_text(axis_value: float, target_name: str) -> str:
    """
    Converts numeric axis score into human-readable target analysis.
    """
    if axis_value <= -6:
        return f"Strong negative sentiment toward {target_name.upper()}"
    if axis_value <= -3:
        return f"Moderate negative sentiment toward {target_name.upper()}"
    if axis_value < 2:
        return f"Minimal sentiment toward {target_name.upper()}"
    if axis_value < 6:
        return f"Moderate positive sentiment toward {target_name.upper()}"
    return f"Strong positive sentiment toward {target_name.upper()}"


def build_fallback_evidence(scored_list) -> List[str]:
    """
    Create deterministic evidence sentences if LLM output is missing/weak.
    """
    evidence = []
    for item in scored_list[:5]:
        sent = item.sent.strip()
        label = item.label.strip().lower()
        target = item.target.strip().upper()

        if label == "anti":
            evidence.append(f'The sentence criticizes {target}: "{sent}"')
        elif label == "pro":
            evidence.append(f'The sentence supports {target}: "{sent}"')
        else:
            evidence.append(f'The sentence is relatively neutral toward {target}: "{sent}"')

    if not evidence:
        evidence.append("Limited sentence-level evidence was available for explanation.")

    return evidence


def build_fallback_bias_explanation(req: ExplainRequest) -> str:
    """
    Deterministic summary if the LLM is inconsistent or returns incomplete output.
    """
    bjp_text = axis_to_text(req.bjp_axis, "bjp")
    congress_text = axis_to_text(req.congress_axis, "congress")

    return (
        f"The article shows {bjp_text.lower()} and {congress_text.lower()}, "
        f"based on the sentence-level outputs produced by the previous bias model."
    )


def build_confidence_note(req: ExplainRequest) -> str:
    """
    Deterministic confidence note based on evidence volume.
    """
    n = len(req.scored_list)
    if n <= 2:
        return "The conclusion is based on limited sentences and may not reflect the entire article tone."
    if n <= 5:
        return "The conclusion is based on a small number of scored sentences and should be interpreted cautiously."
    return "The conclusion is based on multiple scored sentences, but still reflects model-based linguistic analysis rather than factual verification."


def build_prompt(req: ExplainRequest) -> str:
    scored_sentences = [item.model_dump() for item in req.scored_list]

    return f"""
You are an explainability assistant for a political media-bias detection system.

Your job is to explain the EXISTING model outputs.
Do NOT re-classify the article from scratch.
Do NOT invent facts.
Do NOT assume anti-one-party means pro-another-party unless the evidence clearly supports it.

STRICT RULES:
- Use only the provided axis scores and scored sentences
- Be concise and grounded
- Return STRICT JSON only
- Do not include markdown fences

IMPORTANT:
The field "overall_interpretation" MUST be EXACTLY one of:
- "Anti-BJP framing"
- "Pro-BJP framing"
- "Anti-Congress framing"
- "Pro-Congress framing"
- "Mixed framing"
- "Mostly neutral framing"

Interpretation hints:
- Strong negative BJP axis -> Anti-BJP framing
- Strong positive BJP axis -> Pro-BJP framing
- Strong negative Congress axis -> Anti-Congress framing
- Strong positive Congress axis -> Pro-Congress framing
- Both axes weak -> Mostly neutral framing
- Meaningful sentiment across both sides -> Mixed framing

Return JSON with EXACTLY this structure:
{{
  "bias_explanation": "string",
  "overall_interpretation": "one exact allowed value",
  "axis_analysis": {{
    "bjp": "string",
    "congress": "string"
  }},
  "evidence": ["string"],
  "confidence_note": "string"
}}

INPUT DATA:
BJP_AXIS: {req.bjp_axis}
CONGRESS_AXIS: {req.congress_axis}
ARTICLE_SUMMARY: {req.article_summary if req.article_summary else "Not provided"}
SCORED_LIST: {json.dumps(scored_sentences, ensure_ascii=False, indent=2)}
""".strip()


def sanitize_llm_output(data: Dict[str, Any], req: ExplainRequest) -> Dict[str, Any]:
    """
    Repairs missing or inconsistent fields from LLM output.
    """
    repaired: Dict[str, Any] = {}

    repaired["bias_explanation"] = data.get("bias_explanation")
    if not repaired["bias_explanation"] or not isinstance(repaired["bias_explanation"], str):
        repaired["bias_explanation"] = build_fallback_bias_explanation(req)

    repaired["overall_interpretation"] = normalize_interpretation(req.bjp_axis, req.congress_axis)

    axis_analysis = data.get("axis_analysis", {})
    if not isinstance(axis_analysis, dict):
        axis_analysis = {}

    repaired["axis_analysis"] = {
        "bjp": axis_analysis.get("bjp") or axis_to_text(req.bjp_axis, "bjp"),
        "congress": axis_analysis.get("congress") or axis_to_text(req.congress_axis, "congress"),
    }

    evidence = data.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        repaired["evidence"] = build_fallback_evidence(req.scored_list)
    else:
        repaired["evidence"] = [str(item) for item in evidence[:5]]

    confidence_note = data.get("confidence_note")
    if not confidence_note or not isinstance(confidence_note, str):
        repaired["confidence_note"] = build_confidence_note(req)
    else:
        repaired["confidence_note"] = confidence_note

    return repaired


def generate_explanation(req: ExplainRequest) -> Dict[str, Any]:
    """
    Main service entrypoint.
    Calls Gemini, repairs inconsistent output, validates against schema,
    and falls back fully if needed.
    """
    prompt = build_prompt(req)

    try:
        response = model.generate_content(
            prompt,
            generation_config={
                "temperature": 0.2,
                "response_mime_type": "application/json",
            },
        )

        raw_text = response.text.strip()
        raw_data = json.loads(raw_text)
        final_data = sanitize_llm_output(raw_data, req)

        # # inside generate_explanation(req), after final_data is built:
        # final_data["alternative_sources"] = fetch_alternative_sources(
        #                         req.article_summary,
        #                         req.scored_list
        #             )

        validated = ExplainResponse(**final_data)
        return validated.model_dump()

    except Exception:
        fallback_data = {
            "bias_explanation": build_fallback_bias_explanation(req),
            "overall_interpretation": normalize_interpretation(req.bjp_axis, req.congress_axis),
            "axis_analysis": {
                "bjp": axis_to_text(req.bjp_axis, "bjp"),
                "congress": axis_to_text(req.congress_axis, "congress"),
            },
            "evidence": build_fallback_evidence(req.scored_list),
            "confidence_note": build_confidence_note(req),
        }

        fallback_data["alternative_sources"] = []

        validated = ExplainResponse(**fallback_data)
        return validated.model_dump()