
# test_PA_SC_25.py
# Simple test harness: prints decision, rate_factor, reasons, derived for a sample

import json
import sys, os
sys.path.append(os.path.dirname(__file__))
import PA_SC_25 as mod


def run_case(name, sub):
    print("=" * 72)
    print(name)
    res = mod.evaluate(sub)
    print("decision:", res.decision)
    print("rate_factor:", res.rate_factor)
    print("reasons:")
    for r in res.reasons:
        print(" -", r)
    print("derived:", json.dumps(res.derived, sort_keys=True))
    print()


if __name__ == "__main__":
    # UW_Columbia_2_Car_Clean
    sub1 = {
        "submission": {"city": "Columbia", "state": "SC", "year": 2025, "bundle_home_auto": False, "payment_method": "monthly"},
        "household": {"num_drivers": 2, "num_vehicles": 2, "has_unlicensed_driver": False},
        "applicant": {"age": 45, "license_status": "active", "prior_violations": 0, "prior_accidents": 0, "prior_insurance": True, "full_time_student": False, "gpa": 0},
        "vehicle": {"year": 2020, "value": 28000, "use": "commute", "garaging_state": "SC", "title_status": "clean", "modified": False},
    }

    # UW_Charleston_2_Car_Clean
    sub2 = {
        "submission": {"city": "Charleston", "state": "SC", "year": 2025, "bundle_home_auto": True, "payment_method": "auto_pay"},
        "household": {"num_drivers": 2, "num_vehicles": 2, "has_unlicensed_driver": False},
        "applicant": {"age": 42, "license_status": "active", "prior_violations": 0, "prior_accidents": 0, "prior_insurance": True, "full_time_student": False, "gpa": 0},
        "vehicle": {"year": 2019, "value": 32000, "use": "commute", "garaging_state": "SC", "title_status": "clean", "modified": False},
    }

    # UW_Charleston_3_Car_Clean
    sub3 = {
        "submission": {"city": "Charleston", "state": "SC", "year": 2025, "bundle_home_auto": False, "payment_method": "paid_in_full"},
        "household": {"num_drivers": 3, "num_vehicles": 3, "has_unlicensed_driver": False},
        "applicant": {"age": 47, "license_status": "active", "prior_violations": 0, "prior_accidents": 0, "prior_insurance": True, "full_time_student": False, "gpa": 0},
        "vehicle": {"year": 2018, "value": 36000, "use": "pleasure", "garaging_state": "SC", "title_status": "clean", "modified": False},
    }

    # ZIP-driven rating example (Charleston via 29401)
    sub4 = {
        "zip": 29401,
        "submission": {"state": "SC", "year": 2025, "bundle_home_auto": False, "payment_method": "monthly"},
        "household": {"num_drivers": 2, "num_vehicles": 2, "has_unlicensed_driver": False},
        "applicant": {"age": 45, "license_status": "active", "prior_violations": 0, "prior_accidents": 0, "prior_insurance": True},
        "vehicle": {"year": 2020, "value": 28000, "use": "commute", "garaging_state": "SC", "title_status": "clean", "modified": False},
    }

    run_case("UW_Columbia_2_Car_Clean", sub1)
    run_case("UW_Charleston_2_Car_Clean", sub2)
    run_case("UW_Charleston_3_Car_Clean", sub3)
    run_case("ZIP_29401_Charleston_Derived", sub4)
