# test_generated.py
from ho2_rules_generated import evaluate as eval1
from output.ho2_sc import evaluate as eval2

SUBMISSION = {
  "applicant": {"age": 54, "prior_losses": 0, "credit_tier": "A"},
  "property": {
    "address": "123 Beach Rd, Charleston, SC",
    "year_built": 1999,
    "construction": "Masonry",
    "roof": {"type":"shingle","year_replaced": 2012},
    "distance_to_coast_mi": 2.4,
    "protection_class": 4,
    "primary_heat": "electric"
  },
  "coverages": {"deductible_all_peril": 1000, "cov_a": 350000, "loss_of_use": "20%"},
  "policy": {"form": "HO2", "state": "SC", "producer_code": "LMKT-123"}
}

if __name__ == "__main__":
    result = eval1(SUBMISSION, year=2025)
    print("Decision:", result.decision)
    print("Rate factor:", result.rate_factor)
    print("Reasons:", result.reasons)
    print("Derived:", result.derived)

    result = eval2(SUBMISSION, year=2025)
    print("Decision:", result.decision)
    print("Rate factor:", result.rate_factor)
    print("Reasons:", result.reasons)
    print("Derived:", result.derived)
