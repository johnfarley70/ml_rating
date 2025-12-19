# bop_scorer.py
from dataclasses import dataclass
from typing import Optional, Dict, Any, Tuple, List, Literal
import math

# OPTIONAL: uncomment if you want to load from YAML file; requires PyYAML
# import yaml

# ---------- Data Model ----------

WordingsLevel = Literal["broad", "standard", "restrictive"]

@dataclass
class ClassInfo:
    code: str
    description: str
    eligibility: Literal["eligible", "borderline", "ineligible"] = "eligible"

@dataclass
class Coverage:
    general_liability_occ: int
    general_liability_agg: int
    business_income_type: Literal["als", "months_cap", "excluded"] = "als"
    business_income_months: Optional[int] = None  # required if als or months_cap
    liquor_liability_occ: Optional[int] = None
    liquor_liability_agg: Optional[int] = None
    # Endorsements present?
    hnoa: bool = False
    spoilage: bool = False
    equipment_breakdown: bool = False
    cyber: bool = False

@dataclass
class Deductibles:
    property_all_perils_amount: int            # dollars
    wind_hail_percent_of_building: float       # percent, e.g. 2.0
    spoilage_amount: int                       # dollars

@dataclass
class Sublimits:
    spoilage_amount: int
    money_securities_amount: int
    outdoor_signs_amount: int
    accounts_receivable_amount: int

@dataclass
class Quote:
    carrier: str
    class_info: ClassInfo
    coverage: Coverage
    deductibles: Deductibles
    sublimits: Sublimits
    wordings: WordingsLevel
    annual_premium: float

@dataclass
class MarketContext:
    lowest_premium: Optional[float] = None  # used for premium scoring bands

# ---------- Scoring Logic ----------

def _band_points_by_min(bands: List[Dict[str, Any]], value: int, min_key="min_amount") -> int:
    # Choose the highest points where value >= min
    best = 1
    for b in bands:
        if value >= b[min_key]:
            best = max(best, b["points"])
    return best

def _band_points_by_max(bands: List[Dict[str, Any]], value: float, max_key="max_amount") -> int:
    # Choose the first band where value <= max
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

def _apply_missing_endorsement_penalties(avg_points: float, required: List[str], cov: Coverage) -> float:
    missing = 0
    for key in required:
        if not getattr(cov, key, False):
            missing += 1
    # subtract one per missing, but floor at 1
    penalized = max(1.0, avg_points - missing)
    return penalized

def _avg(values: List[float]) -> float:
    clean = [v for v in values if v is not None]
    return sum(clean) / len(clean) if clean else 1.0

def score_quote(quote: Quote, rules: Dict[str, Any], context: Optional[MarketContext] = None) -> Dict[str, Any]:
    w = rules["weights"]

    # --- Class Eligibility ---
    ce_rules = rules["class_eligibility"]
    if quote.class_info.eligibility == "eligible":
        class_pts = ce_rules["eligible_points"]
    elif quote.class_info.eligibility == "borderline":
        class_pts = ce_rules["borderline_points"]
    else:
        class_pts = ce_rules["ineligible_points"]

    # --- Coverage ---
    cov_rules = rules["coverage"]
    gl_pts = _gl_points(cov_rules["general_liability"], quote.coverage.general_liability_occ, quote.coverage.general_liability_agg)
    bi_pts = _bi_points(cov_rules["business_income"], quote.coverage.business_income_type, quote.coverage.business_income_months)
    liq_pts = _liquor_points(cov_rules["liquor_liability"], quote.coverage.liquor_liability_occ, quote.coverage.liquor_liability_agg)

    cov_raw_avg = _avg([gl_pts, bi_pts, liq_pts])
    cov_final = _apply_missing_endorsement_penalties(cov_raw_avg, cov_rules["required_endorsements"], quote.coverage)

    # --- Deductibles ---
    ded_rules = rules["deductibles"]
    prop_ded_pts = _band_points_by_max(ded_rules["property_all_perils"]["bands"], quote.deductibles.property_all_perils_amount, "max_amount")
    wh_pts = _band_points_by_max(ded_rules["wind_hail_percent"]["bands"], quote.deductibles.wind_hail_percent_of_building, "max_percent")
    spoil_ded_pts = _band_points_by_max(ded_rules["spoilage"]["bands"], quote.deductibles.spoilage_amount, "max_amount")
    ded_avg = _avg([prop_ded_pts, wh_pts, spoil_ded_pts])

    # --- Sublimits ---
    sub_rules = rules["sublimits"]
    sub_spoil_pts = _band_points_by_min(sub_rules["spoilage"]["bands"], quote.sublimits.spoilage_amount)
    sub_money_pts = _band_points_by_min(sub_rules["money_securities"]["bands"], quote.sublimits.money_securities_amount)
    sub_signs_pts = _band_points_by_min(sub_rules["outdoor_signs"]["bands"], quote.sublimits.outdoor_signs_amount)
    sub_ar_pts = _band_points_by_min(sub_rules["accounts_receivable"]["bands"], quote.sublimits.accounts_receivable_amount)
    sub_avg = _avg([sub_spoil_pts, sub_money_pts, sub_signs_pts, sub_ar_pts])

    # --- Wordings ---
    word_map = rules["wordings"]["mapping"]
    word_pts = word_map.get(quote.wordings, 1)

    # --- Premium (needs market context lowest premium) ---
    prem_pts = 3  # neutral default if no context
    prem_rules = rules["premium"]["relative_to_lowest"]
    if context and context.lowest_premium and context.lowest_premium > 0:
        ratio = quote.annual_premium / context.lowest_premium
        for band in prem_rules:
            if ratio <= band["max_ratio"]:
                prem_pts = band["points"]
                break

    # --- Weighted total ---
    breakdown_1_5 = {
        "class_eligibility": class_pts,
        "coverage": cov_final,
        "sublimits": sub_avg,
        "deductibles": ded_avg,
        "wordings": word_pts,
        "premium": prem_pts,
    }

    # Convert 1–5 subscores to 0–100 scale with weights:
    # We multiply each 1–5 by 20 to map to 0–100, then weight.
    total = 0.0
    components: Dict[str, float] = {}
    for k, pts in breakdown_1_5.items():
        comp = (pts * 20.0) * float(w[k])
        components[k] = round(comp, 2)
        total += comp

    result = {
        "carrier": quote.carrier,
        "total_score": round(total, 2),
        "components": components,
        "raw_subscores_1_to_5": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in breakdown_1_5.items()},
    }
    return result

# ---------- Optional: YAML loader ----------

def load_rules_from_yaml(path: str) -> Dict[str, Any]:
    """Load rules dict from a YAML file. Requires PyYAML if you uncomment the import."""
    # with open(path, "r", encoding="utf-8") as f:
    #     return yaml.safe_load(f)
    raise RuntimeError("To use YAML loading, install PyYAML and uncomment the loader code.")


# --- Add below your existing imports / models / score_quote() ---

from typing import Iterable

def score_market(
    quotes: Iterable[Quote],
    rules: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Scores a collection of quotes in one call.
    - Automatically finds the lowest premium across the set.
    - Applies premium bands consistently via the existing score_quote().
    - Returns a market summary + per-quote results (sorted best->worst).
    """
    quotes = list(quotes)
    if not quotes:
        return {"market_summary": {"count": 0}, "results": []}

    # Determine the lowest annual premium across all quotes
    lowest = min(q.annual_premium for q in quotes if q.annual_premium is not None)

    ctx = MarketContext(lowest_premium=lowest)

    results = []
    for q in quotes:
        r = score_quote(q, rules, context=ctx)
        # add useful comparatives
        r["annual_premium"] = q.annual_premium
        r["premium_ratio_vs_lowest"] = round(q.annual_premium / lowest, 4)
        results.append(r)

    # Sort best to worst by total_score (desc). Ties broken by premium (asc)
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


def score_and_rank_with_auto_lowest(
    quotes: Iterable[Quote],
    rules: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Convenience wrapper: returns only the ranked list (best->worst),
    same sorting + extra comparative fields as score_market().
    """
    return score_market(quotes, rules)["results"]


# ---------- Example usage (remove or adapt for your app) ----------

if __name__ == "__main__":
    # Example in-code rules (paste the YAML as dict if you don't want PyYAML)
    # For brevity, this demo assumes you've already parsed YAML into `rules`.
    # Here we just show how to build a Quote and call `score_quote`.

    # Minimal pseudo-rules to avoid PyYAML in this demo run (replace with actual parsed YAML)
    rules = {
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
                    {"min_occ": 1000000, "min_agg": 2000000, "points": 5},
                    {"min_occ": 1000000, "min_agg": 1000000, "points": 3},
                    {"min_occ": 500000, "min_agg": 500000, "points": 2},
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
                    {"min_occ": 1000000, "min_agg": 2000000, "points": 5},
                    {"min_occ": 1000000, "min_agg": 1000000, "points": 3},
                    {"min_occ": 0, "min_agg": 0, "points": 1},
                ]
            },
            "required_endorsements": ["hnoa", "spoilage", "equipment_breakdown", "cyber"],
        },
        "deductibles": {
            "property_all_perils": {"bands": [
                {"max_amount": 1000, "points": 5},
                {"max_amount": 2500, "points": 3},
                {"max_amount": 5000, "points": 2},
                {"max_amount": 999999999, "points": 1},
            ]},
            "wind_hail_percent": {"bands": [
                {"max_percent": 2.0, "points": 5},
                {"max_percent": 5.0, "points": 3},
                {"max_percent": 100.0, "points": 1},
            ]},
            "spoilage": {"bands": [
                {"max_amount": 500, "points": 5},
                {"max_amount": 1000, "points": 3},
                {"max_amount": 999999999, "points": 1},
            ]},
        },
        "sublimits": {
            "spoilage": {"bands": [
                {"min_amount": 50000, "points": 5},
                {"min_amount": 25000, "points": 3},
                {"min_amount": 1, "points": 2},
                {"min_amount": 0, "points": 1},
            ]},
            "money_securities": {"bands": [
                {"min_amount": 15000, "points": 5},
                {"min_amount": 10000, "points": 3},
                {"min_amount": 1, "points": 2},
                {"min_amount": 0, "points": 1},
            ]},
            "outdoor_signs": {"bands": [
                {"min_amount": 10000, "points": 5},
                {"min_amount": 5000, "points": 3},
                {"min_amount": 1, "points": 2},
                {"min_amount": 0, "points": 1},
            ]},
            "accounts_receivable": {"bands": [
                {"min_amount": 25000, "points": 5},
                {"min_amount": 10000, "points": 3},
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

    quote = Quote(
        carrier="Carrier A",
        class_info=ClassInfo(code="5812", description="Restaurant – Full Service", eligibility="eligible"),
        coverage=Coverage(
            general_liability_occ=1_000_000,
            general_liability_agg=2_000_000,
            business_income_type="als",
            business_income_months=12,
            liquor_liability_occ=1_000_000,
            liquor_liability_agg=2_000_000,
            hnoa=True, spoilage=True, equipment_breakdown=True, cyber=True,
        ),
        deductibles=Deductibles(
            property_all_perils_amount=1000,
            wind_hail_percent_of_building=2.0,
            spoilage_amount=500
        ),
        sublimits=Sublimits(
            spoilage_amount=50000,
            money_securities_amount=15000,
            outdoor_signs_amount=10000,
            accounts_receivable_amount=25000
        ),
        wordings="broad",
        annual_premium=12000.0,
    )

    ctx = MarketContext(lowest_premium=11100.0)
    result = score_quote(quote, rules, ctx)
    print(result)

    # ... keep your existing `rules` dict ...

    a = Quote(
        carrier="Carrier A",
        class_info=ClassInfo(code="5812", description="Restaurant – Full Service", eligibility="eligible"),
        coverage=Coverage(
            general_liability_occ=1_000_000, general_liability_agg=2_000_000,
            business_income_type="als", business_income_months=12,
            liquor_liability_occ=1_000_000, liquor_liability_agg=2_000_000,
            hnoa=True, spoilage=True, equipment_breakdown=True, cyber=True
        ),
        deductibles=Deductibles(property_all_perils_amount=1000, wind_hail_percent_of_building=2.0, spoilage_amount=500),
        sublimits=Sublimits(spoilage_amount=50000, money_securities_amount=15000, outdoor_signs_amount=10000, accounts_receivable_amount=25000),
        wordings="broad",
        annual_premium=12000.0,
    )

    b = Quote(
        carrier="Carrier B",
        class_info=ClassInfo(code="5812", description="Restaurant – Full Service", eligibility="eligible"),
        coverage=Coverage(
            general_liability_occ=1_000_000, general_liability_agg=1_000_000,
            business_income_type="als", business_income_months=12,
            liquor_liability_occ=1_000_000, liquor_liability_agg=1_000_000,
            hnoa=False, spoilage=True, equipment_breakdown=True, cyber=False
        ),
        deductibles=Deductibles(property_all_perils_amount=2500, wind_hail_percent_of_building=5.0, spoilage_amount=1000),
        sublimits=Sublimits(spoilage_amount=25000, money_securities_amount=10000, outdoor_signs_amount=5000, accounts_receivable_amount=10000),
        wordings="standard",
        annual_premium=11100.0,
    )

    c = Quote(
        carrier="Carrier C",
        class_info=ClassInfo(code="722511", description="Full-Service Restaurants (NAICS)", eligibility="eligible"),
        coverage=Coverage(
            general_liability_occ=1_000_000, general_liability_agg=2_000_000,
            business_income_type="als", business_income_months=18,
            liquor_liability_occ=1_000_000, liquor_liability_agg=2_000_000,
            hnoa=True, spoilage=True, equipment_breakdown=True, cyber=True
        ),
        deductibles=Deductibles(property_all_perils_amount=1000, wind_hail_percent_of_building=2.0, spoilage_amount=500),
        sublimits=Sublimits(spoilage_amount=50000, money_securities_amount=25000, outdoor_signs_amount=15000, accounts_receivable_amount=25000),
        wordings="broad",
        annual_premium=12400.0,
    )

    market = score_market([a, b, c], rules)
    print(market["market_summary"])
    for r in market["results"]:
        print(r["carrier"], r["total_score"], r["annual_premium"], r["premium_ratio_vs_lowest"], r["components"])

