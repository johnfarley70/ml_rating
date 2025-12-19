# Simple tests/demo for australian_personal_motor module
import json
import australian_personal_motor as apm

def run_case(name, coverage, inputs=None):
    print("="*60)
    print(name)
    print(apm.pretty_print(coverage, inputs))
    print()

def main():
    # Liability: no own damage
    run_case("Liability baseline", "Liability")

    # Fire & Theft: fixed own damage sum insured 10,000
    run_case("Fire & Theft baseline", "Fire & Theft")

    # Comprehensive without market value: should prompt requirement
    run_case("Comprehensive missing MV", "Comprehensive")

    # Comprehensive with market value
    run_case("Comprehensive with MV", "Comprehensive", {"market_value": 27500})

    # Comprehensive with invalid MV
    run_case("Comprehensive invalid MV", "Comprehensive", {"market_value": -1000})

if __name__ == "__main__":
    main()
