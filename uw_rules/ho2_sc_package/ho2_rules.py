
# AUTO-GENERATED: do not edit by hand
from typing import Any, Dict, List

class Dot:
    """Recursive attribute access for dicts: d.a.b -> d['a']['b']"""
    __slots__ = ("_v",)
    def __init__(self, v):
        self._v = v if v is not None else {}
    def __getattr__(self, name):
        v = None
        if isinstance(self._v, dict):
            v = self._v.get(name, None)
        return Dot(v) if isinstance(v, dict) else v
    def get(self, k, default=None):
        if isinstance(self._v, dict):
            return self._v.get(k, default)
        return default
    def __repr__(self):
        return f"Dot({self._v!r})"

PARAMETERS = {'distance_tiers_mi': {'exclude_wind_under_mi': 1.0, 'refer_tier_upper_mi': 3.0, 'inland_ok_upper_mi': 10.0}, 'deductibles': {'all_peril_min_inland': 1000, 'all_peril_min_coastal': 2500, 'named_storm_pct_within_3_mi': 0.05, 'named_storm_pct_3_to_10_mi': 0.03, 'named_storm_pct_inland_10_plus': 0.02}, 'roof_age_thresholds_years': {'asphalt_accept': 20, 'asphalt_refer': 25, 'metal_accept': 30}}

RULESET = 'HO2_SC_UW'
VERSION = '1.0.0'


# Derived calculations

def compute_derived(ctx: Dict[str, Any]) -> Dict[str, Any]:

    ctx.setdefault('parameters', PARAMETERS)

    d = {}

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    try:

        roof_age = submission.year - property.roof.year_replaced

    except Exception:

        roof_age = None

    d['roof_age'] = roof_age

    try:

        home_age = submission.year - property.year_built

    except Exception:

        home_age = None

    d['home_age'] = home_age

    try:

        within_1_mi = property.distance_to_coast_mi < parameters.distance_tiers_mi.exclude_wind_under_mi

    except Exception:

        within_1_mi = None

    d['within_1_mi'] = within_1_mi

    try:

        within_3_mi = property.distance_to_coast_mi <= parameters.distance_tiers_mi.refer_tier_upper_mi

    except Exception:

        within_3_mi = None

    d['within_3_mi'] = within_3_mi

    try:

        within_10_mi = property.distance_to_coast_mi <= parameters.distance_tiers_mi.inland_ok_upper_mi

    except Exception:

        within_10_mi = None

    d['within_10_mi'] = within_10_mi

    ctx['derived'] = d

    return d


# Eligibility rules (must-pass)

def eligibility_1(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool(policy.state == 'SC' and policy.form == 'HO2')

def eligibility_2(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool(occupancy.type == 'owner')

def eligibility_3(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool(property.protection_class <= 8)

def eligibility_4(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool(applicant.prior_losses <= 1)

def eligibility_5(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool((property.roof.type in ['asphalt','shingle'] and derived.roof_age <= parameters.roof_age_thresholds_years.asphalt_accept) or (property.roof.type in ['metal','tile'] and derived.roof_age <= parameters.roof_age_thresholds_years.metal_accept)
)


# Referral rules

def referral_1(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool(derived.within_3_mi)

def referral_2(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool((property.roof.type in ['asphalt','shingle'] and
 derived.roof_age > parameters.roof_age_thresholds_years.asphalt_accept and
 derived.roof_age <= parameters.roof_age_thresholds_years.asphalt_refer)
)

def referral_3(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool(property.protection_class >= 9)


# Decline rules

def decline_1(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool(policy.state != 'SC' or policy.form != 'HO2')

def decline_2(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool(occupancy.vacant_days > 60)

def decline_3(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool(occupancy.short_term_rental == True)

def decline_4(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    return bool(applicant.prior_losses > 2)


# Deductible guidance calculators

def deductible_1(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    result = {}

    try:

        ap_min = parameters.deductibles.all_peril_min_inland if property.distance_to_coast_mi > 10.0 else parameters.deductibles.all_peril_min_coastal
        result = {"all_peril_minimum": ap_min}


    except Exception:

        result = {}

    return result

def deductible_2(ctx):

    policy = Dot(ctx.get('policy', {}))
    property = Dot(ctx.get('property', {}))
    applicant = Dot(ctx.get('applicant', {}))
    occupancy = Dot(ctx.get('occupancy', {}))
    coverages = Dot(ctx.get('coverages', {}))
    submission = Dot(ctx.get('submission', {}))
    derived = Dot(ctx.get('derived', {}))
    parameters = Dot(ctx.get('parameters', PARAMETERS))
    result = {}

    try:

        d = property.distance_to_coast_mi
        if d <= 3.0:
            nsd = parameters.deductibles.named_storm_pct_within_3_mi
            tier = "within_3_mi"
        elif d <= 10.0:
            nsd = parameters.deductibles.named_storm_pct_3_to_10_mi
            tier = "3_to_10_mi"
        else:
            nsd = parameters.deductibles.named_storm_pct_inland_10_plus
            tier = "inland_10_plus"
        result = {"named_storm_pct": nsd, "tier": tier}


    except Exception:

        result = {}

    return result


ELIGIBILITY_RULES = [

    ('State & Form', eligibility_1, 'Eligibility: Incorrect state or form'),

    ('Owner-Occupied', eligibility_2, 'Eligibility: Not owner-occupied'),

    ('Protection Class', eligibility_3, 'Eligibility: PPC > 8'),

    ('Loss History', eligibility_4, 'Eligibility: Excessive prior losses'),

    ('Roof Condition (age thresholds)', eligibility_5, 'Eligibility: Roof exceeds age threshold'),

]

REFERRAL_RULES = [

    ('Coastal proximity (<= 3 miles)', referral_1, 'Wind exposure within 3 miles of coast — verify wind handling (HO wind vs SCWHUA) and set NSD'),

    ('Roof borderline age', referral_2, 'Roof near age threshold — require photos/invoice/inspection'),

    ('PPC 9–10', referral_3, 'High protection class — verify water supply, distance to hydrant, and response times'),

]

DECLINE_RULES = [

    ('Out of Appetite State/Form', decline_1, 'Out of state or wrong form for this program'),

    ('Vacant / Not Occupied', decline_2, 'Vacancy exceeds 60 days'),

    ('Short-Term Rental', decline_3, 'Short-term rental/transient lodging is ineligible'),

    ('Severe Prior Losses', decline_4, 'More than 2 prior losses in 36 months'),

]

DEDUCTIBLE_FUNCS = [

    ('All-Peril minimum', deductible_1),

    ('Named-Storm % by tier', deductible_2),

]


def decide(submission: dict) -> dict:
    ctx = {**submission}
    ctx.setdefault('parameters', PARAMETERS)
    compute_derived(ctx)
    reasons = {"refer": [], "decline": []}

    # Hard declines
    for name, fn, reason in DECLINE_RULES:
        try:
            if fn(ctx):
                reasons["decline"].append(f"{name}: {reason}")
        except Exception:
            reasons["refer"].append(f"{name}: evaluation error")

    if reasons["decline"]:
        outcome = "DECLINE"
    else:
        # Eligibility: must-pass
        all_pass = True
        for name, fn, on_fail in ELIGIBILITY_RULES:
            try:
                ok = fn(ctx)
            except Exception:
                ok = False
            if not ok:
                all_pass = False
                reasons["refer"].append(f"{name}: {on_fail}")

        # Referrals
        for name, fn, reason in REFERRAL_RULES:
            try:
                if fn(ctx):
                    reasons["refer"].append(f"{name}: {reason}")
            except Exception:
                reasons["refer"].append(f"{name}: evaluation error")

        outcome = "ELIGIBLE" if (all_pass and not reasons["refer"]) else "REFER"

    ded = {}
    for name, fn in DEDUCTIBLE_FUNCS:
        try:
            part = fn(ctx) or {}
            ded.update(part)
        except Exception:
            pass

    return {
        "ruleset": RULESET,
        "version": VERSION,
        "outcome": outcome,
        "reasons": reasons,
        "derived": ctx.get("derived", {}),
        "deductible_guidance": ded,
    }
