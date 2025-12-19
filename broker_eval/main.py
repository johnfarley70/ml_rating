from typing import Optional, List, Dict, Any, Literal
from dataclasses import dataclass
import os

from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing_extensions import TypedDict  # for precise response typing (optional)

# ---------- (Optional) YAML loading ----------
# If you want to load rules from YAML, install pyyaml and uncomment.
# import yaml
# def load_rules_from_yaml(path: str) -> Dict[str, Any]:
#     with open(path, "r", encoding="utf-8") as f:
#         return yaml.safe_load(f)

# ---------- Default rules (same logic we agreed on) ----------
DEFAULT_RULES: Dict[str, Any] = {
    "weights": {
        "class_eligibility": 0.20,
        "coverage": 0.25,
        "sublimits": 0.15,
        "deductibles": 0.15,
        "wordings": 0.10,
        "premium": 0.15,
    },
    "coverage": {
        "general_liability": {
            "bands": [
                {"min_occ": 1_000_000, "min_agg": 2_000_000, "points": 5},
                {"min_occ": 1_000_000, "min_agg": 1_000_000, "points": 3},
                {"min_occ": 500_000, "min_agg": 500_000, "points": 2},
                {"min_occ": 0, "min_agg": 0, "points": 1},
            ]
        },
        "business_income": {
            "scale": [
                {"type": "als_months", "min_months": 12, "points": 5},
                {"type": "als_months", "min_months": 1, "points": 4},
                {"type": "months_cap", "min_months": 6, "points": 3},
                {"type": "excluded", "points": 1},
            ]
        },
        "liquor_liability": {
            "bands": [
                {"min_occ": 1_000_000, "min_agg": 2_000_000, "points": 5},
                {"min_occ": 1_000_000, "min_agg": 1_000_000, "points": 3},
                {"min_occ": 0, "min_agg": 0, "points": 1},
            ]
        },
        "required_endorsements": ["hnoa", "spoilage", "equipment_breakdown", "cyber"],
    },
    "deductibles": {
        "property_all_perils": {"bands": [
            {"max_amount": 1_000, "points": 5},
            {"max_amount": 2_500, "points": 3},
            {"max_amount": 5_000, "points": 2},
            {"max_amount": 999_999_999, "points": 1},
        ]},
        "wind_hail_percent": {"bands": [
            {"max_percent": 2.0, "points": 5},
            {"max_percent": 5.0, "points": 3},
            {"max_percent": 100.0, "points": 1},
        ]},
        "spoilage": {"bands": [
            {"max_amount": 500, "points": 5},
            {"max_amount": 1_000, "points": 3},
            {"max_amount": 999_999_999, "points": 1},
        ]},
    },
    "sublimits": {
        "spoilage": {"bands": [
            {"min_amount": 50_000, "points": 5},
            {"min_amount": 25_000, "points": 3},
            {"min_amount": 1, "points": 2},
            {"min_amount": 0, "points": 1},
        ]},
        "money_securities": {"bands": [
            {"min_amount": 15_000, "points": 5},
            {"min_amount": 10_000, "points": 3},
            {"min_amount": 1, "points": 2},
            {"min_amount": 0, "points": 1},
        ]},
        "outdoor_signs": {"bands": [
            {"min_amount": 10_000, "points": 5},
            {"min_amount": 5_000, "points": 3},
            {"min_amount": 1, "points": 2},
            {"min_amount": 0, "points": 1},
        ]},
        "accounts_receivable": {"bands": [
            {"min_amount": 25_000, "points": 5},
            {"min_amount": 10_000, "points": 3},
            {"min_amount": 1, "points": 2},
            {"min_amount": 0, "points": 1},
        ]},
    },
    "wordings": {"mapping": {"broad": 5, "standard": 3, "restrictive": 1}},
    "class_eligibility": {
        "eligible_points": 5,
        "borderline_points": 3,
        "ineligible_points": 1,
    },
    "premium": {
        "relative_to_lowest": [
            {"max_ratio": 1.00, "points": 5},
            {"max_ratio": 1.10, "points": 4},
            {"max_ratio": 1.20, "points": 3},
            {"max_ratio": 9.99, "points": 1},
        ]
    },
}

# ---------- Pydantic request models ----------

WordingsLevel = Literal["broad", "standard", "restrictive"]
EligibilityLevel = Literal["eligible", "borderline", "ineligible"]
BIType = Literal["als", "months_cap", "excluded"]

class ClassInfoModel(BaseModel):
    code: str
    description: str
    eligibility: EligibilityLevel = "eligible"

class CoverageModel(BaseModel):
    general_liability_occ: int = Field(ge=0)
    general_liability_agg: int = Field(ge=0)
    business_income_type: BIType = "als"
    business_income_months: Optional[int] = Field(default=None, ge=0)
    liquor_liability_occ: Optional[int] = Field(default=None, ge=0)
    liquor_liability_agg: Optional[int] = Field(default=None, ge=0)
    hnoa: bool = False
    spoilage: bool = False
    equipment_breakdown: bool = False
    cyber: bool = False

class DeductiblesModel(BaseModel):
    property_all_perils_amount: int = Field(ge=0)
    wind_hail_percent_of_building: float = Field(ge=0)
    spoilage_amount: int = Field(ge=0)

class SublimitsModel(BaseModel):
    spoilage_amount: int = Field(ge=0)
    money_securities_amount: int = Field(ge=0)
    outdoor_signs_amount: int = Field(ge=0)
    accounts_receivable_amount: int = Field(ge=0)

class QuoteModel(BaseModel):
    carrier: str
    class_info: ClassInfoModel
    coverage: CoverageModel
    deductibles: DeductiblesModel
    sublimits: SublimitsModel
    wordings: WordingsLevel = "standard"
    annual_premium: float = Field(gt=0)

class MarketRequest(BaseModel):
    quotes: List[QuoteModel]

# ---------- Scoring helpers (ported from previous module) ----------

def _band_points_by_min(bands: List[Dict[str, Any]], value: int, min_key="min_amount") -> int:
    best = 1
    for b in bands:
        if value >= b[min_key]:
            best = max(best, b["points"])
    return best

def _band_points_by_max(bands: List[Dict[str, Any]], value: float, max_key="max_amount") -> int:
    for b in bands:
        if value <= b[max_key]:
            return b["points"]
    return bands[-1]["points"]

def _gl_points(rules: Dict[str, Any], occ: int, agg: int) -> int:
    pts = 1
    for b in rules["bands"]:
        if occ >= b["min_occ"] and agg >= b["min_agg"]:
            pts = max(pts, b["points"])
    return pts

def _bi_points(rules: Dict[str, Any], bi_type: str, months: Optional[int]) -> int:
    for item in rules["scale"]:
        t = item["type"]
        if t == "excluded" and bi_type == "excluded":
            return item["points"]
        if t == "als_months" and bi_type == "als" and months is not None and months >= item["min_months"]:
            return item["points"]
        if t == "months_cap" and bi_type == "months_cap" and months is not None and months >= item["min_months"]:
            return item["points"]
    return 1

def _liquor_points(rules: Dict[str, Any], occ: Optional[int], agg: Optional[int]) -> int:
    if not occ or not agg:
        return 1
    return _gl_points(rules, occ, agg)

def _avg(values: List[float]) -> float:
    clean = [v for v in values if v is not None]
    return sum(clean) / len(clean) if clean else 1.0

def _apply_missing_endorsement_penalties(avg_points: float, required: List[str], cov: CoverageModel) -> float:
    missing = 0
    for key in required:
        if not getattr(cov, key, False):
            missing += 1
    return max(1.0, avg_points - missing)

def score_single_quote(q: QuoteModel, rules: Dict[str, Any], lowest_premium: Optional[float]) -> Dict[str, Any]:
    w = rules["weights"]

    # Class eligibility
    ce_rules = rules["class_eligibility"]
    if q.class_info.eligibility == "eligible":
        class_pts = ce_rules["eligible_points"]
    elif q.class_info.eligibility == "borderline":
        class_pts = ce_rules["borderline_points"]
    else:
        class_pts = ce_rules["ineligible_points"]

    # Coverage
    cov_rules = rules["coverage"]
    gl_pts = _gl_points(cov_rules["general_liability"], q.coverage.general_liability_occ, q.coverage.general_liability_agg)
    bi_pts = _bi_points(cov_rules["business_income"], q.coverage.business_income_type, q.coverage.business_income_months)
    liq_pts = _liquor_points(cov_rules["liquor_liability"], q.coverage.liquor_liability_occ, q.coverage.liquor_liability_agg)
    cov_raw_avg = _avg([gl_pts, bi_pts, liq_pts])
    cov_final = _apply_missing_endorsement_penalties(cov_raw_avg, cov_rules["required_endorsements"], q.coverage)

    # Deductibles
    ded_rules = rules["deductibles"]
    prop_ded_pts = _band_points_by_max(ded_rules["property_all_perils"]["bands"], q.deductibles.property_all_perils_amount, "max_amount")
    wh_pts = _band_points_by_max(ded_rules["wind_hail_percent"]["bands"], q.deductibles.wind_hail_percent_of_building, "max_percent")
    spoil_ded_pts = _band_points_by_max(ded_rules["spoilage"]["bands"], q.deductibles.spoilage_amount, "max_amount")
    ded_avg = _avg([prop_ded_pts, wh_pts, spoil_ded_pts])

    # Sublimits
    sub_rules = rules["sublimits"]
    sub_spoil_pts = _band_points_by_min(sub_rules["spoilage"]["bands"], q.sublimits.spoilage_amount)
    sub_money_pts = _band_points_by_min(sub_rules["money_securities"]["bands"], q.sublimits.money_securities_amount)
    sub_signs_pts = _band_points_by_min(sub_rules["outdoor_signs"]["bands"], q.sublimits.outdoor_signs_amount)
    sub_ar_pts = _band_points_by_min(sub_rules["accounts_receivable"]["bands"], q.sublimits.accounts_receivable_amount)
    sub_avg = _avg([sub_spoil_pts, sub_money_pts, sub_signs_pts, sub_ar_pts])

    # Wordings
    word_pts = rules["wordings"]["mapping"].get(q.wordings, 1)

    # Premium (relative to market lowest)
    prem_pts = 3
    if lowest_premium and lowest_premium > 0:
        ratio = q.annual_premium / lowest_premium
        for band in rules["premium"]["relative_to_lowest"]:
            if ratio <= band["max_ratio"]:
                prem_pts = band["points"]
                break

    # Convert 1–5 subscores to 0–100 via *20, then apply weights
    subs = {
        "class_eligibility": class_pts,
        "coverage": cov_final,
        "sublimits": sub_avg,
        "deductibles": ded_avg,
        "wordings": word_pts,
        "premium": prem_pts,
    }
    total = 0.0
    components: Dict[str, float] = {}
    for k, pts in subs.items():
        comp = (pts * 20.0) * float(w[k])
        components[k] = round(comp, 2)
        total += comp

    return {
        "carrier": q.carrier,
        "annual_premium": q.annual_premium,
        "premium_ratio_vs_lowest": None if not lowest_premium else round(q.annual_premium / lowest_premium, 4),
        "raw_subscores_1_to_5": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in subs.items()},
        "components": components,
        "total_score": round(total, 2),
    }

def score_market(quotes: List[QuoteModel], rules: Dict[str, Any]) -> Dict[str, Any]:
    if not quotes:
        return {"market_summary": {"count": 0}, "results": []}

    lowest = min(q.annual_premium for q in quotes if q.annual_premium is not None)
    results = []
    for q in quotes:
        r = score_single_quote(q, rules, lowest)
        results.append(r)

    # rank: best score desc, tie -> cheaper premium
    results.sort(key=lambda x: (-x["total_score"], x["annual_premium"]))

    market_summary = {
        "count": len(results),
        "lowest_premium": lowest,
        "best_score": results[0]["total_score"],
        "best_carrier": results[0]["carrier"],
        "scores_min": min(r["total_score"] for r in results),
        "scores_max": max(r["total_score"] for r in results),
        "scores_avg": round(sum(r["total_score"] for r in results) / len(results), 2),
    }

    return {"market_summary": market_summary, "results": results}

# ---------- FastAPI app ----------

app = FastAPI(title="BOP Quote Scoring API", version="1.0.0")

@app.post("/score/market")
def score_market_endpoint(req: MarketRequest) -> Dict[str, Any]:
    # Load rules from YAML if path provided; otherwise use defaults.
    # rules_path = os.getenv("RULES_YAML")
    # rules = load_rules_from_yaml(rules_path) if rules_path else DEFAULT_RULES
    rules = DEFAULT_RULES  # using built-in unless you uncomment YAML loading
    return score_market(req.quotes, rules)
