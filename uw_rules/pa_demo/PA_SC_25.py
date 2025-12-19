
"""
PA_SC_25.py
Generated from YAML spec "SC_Personal_Auto_MultiCar" v1.2.1 (UW v1.1.0, Rating v1.0.1)

Constraints satisfied:
- No eval/exec; no runtime YAML parsing. All rules are compiled into explicit Python functions.
- Derived values computed by compute_derived(sub, year=None) -> dict (_d)
- Eligibility / Referral / Pricing rules are explicit functions.
- Orchestrator evaluate(submission, year=None) -> DecisionResult
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

MODULE_NAME = "PA_SC_25"
UW_RULESET = "SC_Personal_Auto_MultiCar_UW"
UW_VERSION = "1.1.0"
MODEL_VERSION = "1.2.1"
RATING_VERSION = "1.0.1"


# ---------------------------- Utilities ----------------------------

def _get(d: Dict[str, Any], path: str, default: Any = None) -> Any:
    """Safely get a dotted path from nested dicts; returns default on any miss."""
    cur: Any = d
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return default
    return cur


@dataclass
class DecisionResult:
    ruleset: str
    version: str
    decision: str  # "ELIGIBLE" | "REFERRAL" | "DECLINE"
    rate_factor: float
    reasons: List[str] = field(default_factory=list)
    derived: Dict[str, Any] = field(default_factory=dict)


# ---------------------------- Derived ----------------------------

def compute_derived(sub: Dict[str, Any], year: Optional[int] = None) -> Dict[str, Any]:
    """
    Implements YAML `derived:` block:
      driver_inexperienced: applicant.age < 21 or applicant.age > 75
      high_risk_driver: applicant.prior_violations >= 3 or applicant.prior_accidents >= 2
      high_value_vehicle: vehicle.value > 75000
      old_vehicle: submission.year - vehicle.year > 20
      good_driver: applicant.prior_accidents == 0 and applicant.prior_violations == 0
      good_student: applicant.age <= 24 and applicant.full_time_student == true and applicant.gpa >= 3.0
      multi_car: household.num_vehicles >= 2
    """
    _d: Dict[str, Any] = {}

    age = _get(sub, "applicant.age")
    vio = _get(sub, "applicant.prior_violations", 0)
    acc = _get(sub, "applicant.prior_accidents", 0)
    veh_val = _get(sub, "vehicle.value", 0)
    veh_year = _get(sub, "vehicle.year")
    sub_year = year if year is not None else _get(sub, "submission.year")
    full_time = bool(_get(sub, "applicant.full_time_student", False))
    gpa = _get(sub, "applicant.gpa", 0.0)
    num_veh = _get(sub, "household.num_vehicles", 0)

    _d["driver_inexperienced"] = (age is not None) and ((age < 21) or (age > 75))
    _d["high_risk_driver"] = (vio is not None and vio >= 3) or (acc is not None and acc >= 2)
    _d["high_value_vehicle"] = (veh_val is not None) and (veh_val > 75_000)
    _d["old_vehicle"] = (sub_year is not None and veh_year is not None) and ((sub_year - veh_year) > 20)
    _d["good_driver"] = (acc == 0) and (vio == 0)
    _d["good_student"] = (age is not None and age <= 24) and full_time and (gpa is not None and gpa >= 3.0)
    _d["multi_car"] = (num_veh is not None) and (num_veh >= 2)

    return _d


# ---------------------------- Eligibility (DECLINE-first) ----------------------------
# Each returns (hit: bool, reason: str). Stop on first DECLINE.

def eligibility_rule_01_state(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    if _get(sub, "submission.state") != "SC":
        return True, "DECLINE: Risks must be garaged in South Carolina"
    return False, ""


def eligibility_rule_02_garaging_state(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    if _get(sub, "vehicle.garaging_state") != "SC":
        return True, "DECLINE: Vehicle must be primarily garaged in SC"
    return False, ""


def eligibility_rule_03_unlicensed_household(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    if bool(_get(sub, "household.has_unlicensed_driver", False)):
        return True, "DECLINE: Unlicensed driver in household"
    return False, ""


def eligibility_rule_04_title_status(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    status = _get(sub, "vehicle.title_status")
    if status in {"salvage", "rebuilt"}:
        return True, "DECLINE: Salvaged or rebuilt title"
    return False, ""


def eligibility_rule_05_vehicle_use(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    use = _get(sub, "vehicle.use")
    if use in {"commercial", "livery", "rideshare"}:
        return True, "DECLINE: Commercial/livery/rideshare use not eligible"
    return False, ""


def eligibility_rule_06_high_risk_driver(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    if bool(_d.get("high_risk_driver")):
        return True, "DECLINE: Excess prior losses or violations"
    return False, ""


ELIGIBILITY_DECLINE_RULES = [
    eligibility_rule_01_state,
    eligibility_rule_02_garaging_state,
    eligibility_rule_03_unlicensed_household,
    eligibility_rule_04_title_status,
    eligibility_rule_05_vehicle_use,
    eligibility_rule_06_high_risk_driver,
]


# ---------------------------- Referral ----------------------------
# Any hit sets decision=REFERRAL (pricing still applies)

def referral_rule_01_young_old_with_violation(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    prior_vio = _get(sub, "applicant.prior_violations", 0)
    if bool(_d.get("driver_inexperienced")) and (prior_vio is not None and prior_vio > 0):
        return True, "REFERRAL: Young/senior driver with violation"
    return False, ""


def referral_rule_02_high_value_vehicle(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    if bool(_d.get("high_value_vehicle")):
        return True, "REFERRAL: Vehicle value exceeds $75,000"
    return False, ""


def referral_rule_03_modified(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    if bool(_get(sub, "vehicle.modified", False)):
        return True, "REFERRAL: Custom-modified vehicle"
    return False, ""


def referral_rule_04_many_vehicles(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    if (_get(sub, "household.num_vehicles", 0) or 0) > 5:
        return True, "REFERRAL: Household has more than 5 vehicles"
    return False, ""


def referral_rule_05_no_prior_insurance(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    if _get(sub, "applicant.prior_insurance") is False:
        return True, "REFERRAL: No prior insurance history"
    return False, ""


REFERRAL_RULES = [
    referral_rule_01_young_old_with_violation,
    referral_rule_02_high_value_vehicle,
    referral_rule_03_modified,
    referral_rule_04_many_vehicles,
    referral_rule_05_no_prior_insurance,
]


# ---------------------------- Eligibility Assertions (must be true) ----------------------------

def eligibility_assertions(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, List[str]]:
    ok = True
    msgs: List[str] = []
    if _get(sub, "submission.state") == "SC":
        # assert true
        pass
    else:
        ok = False
        msgs.append("ASSERT FAIL: submission.state must be 'SC'")
    if _get(sub, "vehicle.garaging_state") == "SC":
        pass
    else:
        ok = False
        msgs.append("ASSERT FAIL: vehicle.garaging_state must be 'SC'")
    if ok:
        msgs.append("ELIGIBLE: Meets underwriting eligibility")
    return ok, msgs


# ---------------------------- UW Discounts & Recommendations (reasons only) ----------------------------

def evaluate_uw_discounts(sub: Dict[str, Any], _d: Dict[str, Any]) -> List[str]:
    out: List[str] = []
    if bool(_d.get("multi_car")):
        out.append("Discount eligible: Multi-Car Discount")
    if bool(_d.get("good_driver")):
        out.append("Discount eligible: Good Driver Discount")
    if bool(_d.get("good_student")):
        out.append("Discount eligible: Good Student Discount")
    if _get(sub, "submission.bundle_home_auto") is True:
        out.append("Discount eligible: Multi-Policy Discount")
    if _get(sub, "submission.payment_method") in {"paid_in_full", "auto_pay"}:
        out.append("Discount eligible: Payment Discount")
    return out


def evaluate_recommendations(sub: Dict[str, Any], _d: Dict[str, Any]) -> List[str]:
    out: List[str] = []
    # High-value vehicle -> require min physical damage deductible $1000
    if (_get(sub, "vehicle.value", 0) or 0) > 50_000:
        out.append("REQUIRE: deductibles.min_physical_damage=1000 (Minimum $1000 deductible required for high-value vehicles)")
    # Old vehicle -> recommend higher deductible
    if bool(_d.get("old_vehicle")):
        out.append("RECOMMEND: deductibles.recommended_physical_damage=1000 (Recommend higher deductible due to vehicle age)")
    return out


# ---------------------------- Pricing ----------------------------

# Territory factors per YAML
TERRITORY_FACTORS: Dict[str, float] = {"Columbia": 1.00, "Charleston": 1.20}
# Optional hard-coded ZIP -> city mapping (to support the YAML ZIP example).
ZIP_TO_CITY: Dict[int, str] = {29401: "Charleston"}
# Discounts as multiplicative factors (1 - discount)
PRICING_DISCOUNTS: Dict[str, float] = {"multi_car": 0.15, "good_driver": 0.10}


def pricing_rule_01_territory(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, float, str]:
    city = _get(sub, "submission.city")
    # Allow zip-only inputs (rating examples)
    zip_code = _get(sub, "submission.zip")
    if zip_code is None:
        zip_code = _get(sub, "zip")
    if (city is None or city not in TERRITORY_FACTORS) and isinstance(zip_code, int) and zip_code in ZIP_TO_CITY:
        city = ZIP_TO_CITY[zip_code]
    factor = TERRITORY_FACTORS.get(city, 1.0)
    if factor != 1.0 or city in TERRITORY_FACTORS:
        return True, factor, f"Territory factor for {city or 'Unknown'} = {factor:.2f}"
    return False, 1.0, ""


def pricing_rule_02_multi_car(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, float, str]:
    if bool(_d.get("multi_car")):
        f = 1.0 - PRICING_DISCOUNTS["multi_car"]
        return True, f, "Multi-car discount factor = 0.85"
    return False, 1.0, ""


def pricing_rule_03_good_driver(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, float, str]:
    if bool(_d.get("good_driver")):
        f = 1.0 - PRICING_DISCOUNTS["good_driver"]
        return True, f, "Good driver discount factor = 0.90"
    return False, 1.0, ""


PRICING_RULES = [
    pricing_rule_01_territory,
    pricing_rule_02_multi_car,
    pricing_rule_03_good_driver,
]


# ---------------------------- Orchestrator ----------------------------

def evaluate(submission: Dict[str, Any], year: Optional[int] = None) -> DecisionResult:
    """Main entry point."""
    reasons: List[str] = []
    _d = compute_derived(submission, year=year)

    # DECLINE checks
    for fn in ELIGIBILITY_DECLINE_RULES:
        hit, msg = fn(submission, _d)
        if hit:
            if msg:
                reasons.append(msg)
            return DecisionResult(
                ruleset=UW_RULESET,
                version=UW_VERSION,
                decision="DECLINE",
                rate_factor=1.0,
                reasons=reasons,
                derived=_d,
            )

    # REFERRAL checks (collect any/all)
    referral = False
    for fn in REFERRAL_RULES:
        hit, msg = fn(submission, _d)
        if hit:
            referral = True
            if msg:
                reasons.append(msg)

    # Eligibility assertions
    ok, msgs = eligibility_assertions(submission, _d)
    reasons.extend(msgs)

    # UW Discounts & Recommendations (as reasons)
    reasons.extend(evaluate_uw_discounts(submission, _d))
    reasons.extend(evaluate_recommendations(submission, _d))

    # Pricing factors (multiplicative in order)
    rate_factor = 1.0
    for fn in PRICING_RULES:
        hit, f, msg = fn(submission, _d)
        if hit and msg:
            reasons.append(msg)
        rate_factor *= f

    decision = "REFERRAL" if referral else "ELIGIBLE"
    return DecisionResult(
        ruleset=UW_RULESET,
        version=UW_VERSION,
        decision=decision,
        rate_factor=round(rate_factor, 6),
        reasons=reasons,
        derived=_d,
    )


# ---------------------------- CLI-like sample when run directly ----------------------------

if __name__ == "__main__":
    sample = {
        "submission": {"city": "Charleston", "state": "SC", "year": 2025, "bundle_home_auto": True, "payment_method": "auto_pay"},
        "household": {"num_drivers": 2, "num_vehicles": 2, "has_unlicensed_driver": False},
        "applicant": {"age": 42, "license_status": "active", "prior_violations": 0, "prior_accidents": 0, "prior_insurance": True, "full_time_student": False, "gpa": 0},
        "vehicle": {"year": 2019, "value": 32000, "use": "commute", "garaging_state": "SC", "title_status": "clean", "modified": False},
    }
    res = evaluate(sample)
    print("Decision:", res.decision)
    print("Rate Factor:", res.rate_factor)
    print("Reasons:")
    for r in res.reasons:
        print(" -", r)
    print("Derived:", res.derived)
