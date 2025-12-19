# Quick test
# Simple test harness: prints decision, rate_factor, reasons, derived for a sample

import json
from PA_SC_25 import evaluate

submission = {
    "submission": {"city": "Charleston", "state": "SC", "year": 2025, "bundle_home_auto": True, "payment_method": "auto_pay"},
    "household": {"num_drivers": 2, "num_vehicles": 2, "has_unlicensed_driver": False},
    "applicant": {"age": 42, "license_status": "active", "prior_violations": 0, "prior_accidents": 0, "prior_insurance": True},
    "vehicle": {"year": 2019, "value": 32000, "use": "commute", "garaging_state": "SC", "title_status": "clean", "modified": False},
}

res = evaluate(submission)
print("decision:", res.decision)
print("rate_factor:", res.rate_factor)
print("reasons:")
for r in res.reasons:
    print(" -", r)
print("derived:", json.dumps(res.derived, sort_keys=True))
print("*****")
