# AUTO-GENERATED explicit rules module for "HO2_SC_eligibility_and_referrals" (version 1.8.0)
# Generated on 2025-09-06T11:18:09
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Any, List, Tuple, Optional

RULESET_NAME = 'HO2_SC_eligibility_and_referrals'
VERSION = '1.8.0'
DEFAULT_DECISION = 'QUOTE'

@dataclass
class DecisionResult:
    ruleset: str
    version: str
    decision: str
    rate_factor: float
    reasons: List[str]
    derived: Dict[str, Any]

def _get(d: Dict[str, Any], *path):
    cur = d
    for p in path:
        if not isinstance(cur, dict):
            return None
        if p not in cur:
            return None
        cur = cur[p]
    return cur

def compute_derived(sub: Dict[str, Any], *, year: Optional[int] = None) -> Dict[str, Any]:
    # Populate sub['submission']['year'] if supplied (or default to now)
    if 'submission' not in sub or not isinstance(sub['submission'], dict):
        sub['submission'] = {}
    if year is not None:
        sub['submission']['year'] = year
    yr = sub['submission'].get('year')
    if yr is None:
        sub['submission']['year'] = datetime.now().year
    _d: Dict[str, Any] = {}
    _d['roof_age'] = ((_get(sub, 'submission', 'year')) - (_get(sub, 'property', 'roof', 'year_replaced')))
    _d['home_age'] = ((_get(sub, 'submission', 'year')) - (_get(sub, 'property', 'year_built')))
    return _d

def eligibility_rule_01(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    """DECLINE if: policy.state != 'SC' or policy.form != 'HO2'"""
    if (((_get(sub, 'policy', 'state') != 'SC')) or ((_get(sub, 'policy', 'form') != 'HO2'))):
        return True, 'Form/state not supported'
    return False, ""

def eligibility_rule_02(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    """DECLINE if: applicant.prior_losses >= 3"""
    if ((_get(sub, 'applicant', 'prior_losses') >= 3)):
        return True, 'Excessive prior losses'
    return False, ""

def eligibility_rule_03(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    """DECLINE if: property.protection_class > 8"""
    if ((_get(sub, 'property', 'protection_class') > 8)):
        return True, 'Protection class too high'
    return False, ""

def referral_rule_01(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    """REFERRAL if: property.distance_to_coast_mi < 1.0"""
    if ((_get(sub, 'property', 'distance_to_coast_mi') < 1.0)):
        return True, 'Coastal exposure'
    return False, ""

def referral_rule_02(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    """REFERRAL if: roof_age > 25"""
    if ((_d['roof_age'] > 25)):
        return True, 'Roof age over 25 years'
    return False, ""

def pricing_rule_01(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, float, str]:
    """Apply 1.08 if: home_age > 30"""
    if ((_d['home_age'] > 30)):
        return True, 1.08, 'Older home surcharge'
    return False, 1.0, ""

def pricing_rule_02(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, float, str]:
    """Apply 0.95 if: coverages.deductible_all_peril >= 2500"""
    if ((_get(sub, 'coverages', 'deductible_all_peril') >= 2500)):
        return True, 0.95, 'High deductible credit'
    return False, 1.0, ""

ELIGIBILITY_RULES = [eligibility_rule_01, eligibility_rule_02, eligibility_rule_03]
REFERRAL_RULES = [referral_rule_01, referral_rule_02]
PRICING_RULES = [pricing_rule_01, pricing_rule_02]

def evaluate(submission: Dict[str, Any], *, year: Optional[int] = None) -> DecisionResult:
    _d = compute_derived(submission, year=year)
    reasons: List[str] = []
    rate_factor: float = 1.0
    decision: Optional[str] = None

    # 1) Eligibility: stop on first decline
    for rule in ELIGIBILITY_RULES:
        hit, reason = rule(submission, _d)
        if hit:
            if reason: reasons.append(reason)
            decision = "DECLINE"
            return DecisionResult(RULESET_NAME, VERSION, decision, round(rate_factor, 6), reasons, _d)

    # 2) Referrals: collect & mark decision
    referral_hit = False
    for rule in REFERRAL_RULES:
        hit, reason = rule(submission, _d)
        if hit:
            referral_hit = True
            if reason: reasons.append(reason)
    if referral_hit:
        decision = "REFERRAL"

    # 3) Pricing: multiplicative
    for rule in PRICING_RULES:
        hit, factor, reason = rule(submission, _d)
        if hit:
            rate_factor *= factor
            if reason: reasons.append(reason)

    if decision is None:
        decision = DEFAULT_DECISION

    return DecisionResult(RULESET_NAME, VERSION, decision, round(rate_factor, 6), reasons, _d)
