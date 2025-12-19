"""
Australian Personal Motor - Decision Logic Module
-------------------------------------------------

Implements availability and term resolution for:
- Excess (always available, static $500)
- Liability Limit (always available, static $2,000,000)
- Own Damage (conditional on coverage selection)

Coverage options:
- "Liability"
- "Fire & Theft"
- "Comprehensive"
"""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple, List


COVERAGE_OPTIONS = ["Liability", "Fire & Theft", "Comprehensive"]


@dataclass
class Term:
    name: str
    value: Any = None
    available: bool = False
    editable: bool = False
    notes: Optional[str] = None


@dataclass
class DecisionResult:
    product: str
    coverage: str
    available_terms: Dict[str, Term] = field(default_factory=dict)
    messages: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "product": self.product,
            "coverage": self.coverage,
            "available_terms": {
                k: {
                    "value": v.value,
                    "available": v.available,
                    "editable": v.editable,
                    "notes": v.notes,
                } for k, v in self.available_terms.items()
            },
            "messages": self.messages,
        }


def _add_term(result: DecisionResult, term: Term) -> None:
    result.available_terms[term.name] = term


def evaluate(coverage: str, inputs: Optional[Dict[str, Any]] = None) -> DecisionResult:
    """
    Evaluate availability and default values for terms given a selected coverage and optional inputs.
    :param coverage: One of COVERAGE_OPTIONS
    :param inputs: Optional dict that may include "market_value" (for Comprehensive)
    :return: DecisionResult
    """
    if inputs is None:
        inputs = {}

    product = "Australian Personal Motor"
    result = DecisionResult(product=product, coverage=coverage)

    # Validate coverage
    if coverage not in COVERAGE_OPTIONS:
        result.messages.append(f"Unknown coverage '{coverage}'. Valid options: {COVERAGE_OPTIONS}")
        return result

    # Excess: always available, static 500
    _add_term(result, Term(name="excess", value=500, available=True, editable=False, notes="Static"))

    # Liability Limit: always available, static 2,000,000
    _add_term(result, Term(name="liability_limit", value=2_000_000, available=True, editable=False, notes="Static"))

    # Own Damage: availability depends on coverage
    if coverage in ["Fire & Theft", "Comprehensive"]:
        if coverage == "Fire & Theft":
            # Sum Insured: 10,000 static. Market Value not available.
            _add_term(result, Term(name="own_damage.sum_insured", value=10_000, available=True, editable=False, notes="Static for Fire & Theft"))
            _add_term(result, Term(name="own_damage.market_value", value=None, available=False, editable=False, notes="Not available under Fire & Theft"))
        elif coverage == "Comprehensive":
            # Market Value is available & editable. Sum Insured = Market Value.
            mv = inputs.get("market_value")
            if mv is None:
                # available and required; editable True so the user can set it
                _add_term(result, Term(name="own_damage.market_value", value=None, available=True, editable=True, notes="Required for Comprehensive; enter market value"))
                _add_term(result, Term(name="own_damage.sum_insured", value=None, available=True, editable=False, notes="Equals Market Value"))
                result.messages.append("Market Value is required to finalize Sum Insured for Comprehensive.")
            else:
                try:
                    mv_num = float(mv)
                    if mv_num <= 0:
                        raise ValueError("Market Value must be positive.")
                    _add_term(result, Term(name="own_damage.market_value", value=mv_num, available=True, editable=True, notes="User-provided"))
                    _add_term(result, Term(name="own_damage.sum_insured", value=mv_num, available=True, editable=False, notes="Set to Market Value"))
                except Exception as ex:
                    _add_term(result, Term(name="own_damage.market_value", value=mv, available=True, editable=True, notes=f"Invalid market value: {ex}"))
                    _add_term(result, Term(name="own_damage.sum_insured", value=None, available=True, editable=False, notes="Cannot compute until market value is valid"))
                    result.messages.append(f"Invalid market value: {ex}")
    else:
        # Own Damage not available for Liability
        _add_term(result, Term(name="own_damage.sum_insured", value=None, available=False, editable=False, notes="Not available under Liability"))
        _add_term(result, Term(name="own_damage.market_value", value=None, available=False, editable=False, notes="Not available under Liability"))

    return result


def summarize(coverage: str, inputs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Convenience wrapper returning a plain dict, good for JSON/HTTP use.
    """
    return evaluate(coverage, inputs).to_dict()


def pretty_print(coverage: str, inputs: Optional[Dict[str, Any]] = None) -> str:
    d = summarize(coverage, inputs)
    lines = [
        f"Product: {d['product']}",
        f"Coverage: {d['coverage']}",
        "Terms:"
    ]
    for name, t in d["available_terms"].items():
        lines.append(f"  - {name}: value={t['value']}, available={t['available']}, editable={t['editable']}" + (f" [{t['notes']}]" if t['notes'] else ""))
    if d["messages"]:
        lines.append("Messages:")
        for m in d["messages"]:
            lines.append(f"  * {m}")
    return "\n".join(lines)


if __name__ == "__main__":
    # Example CLI usage
    import argparse, json, sys
    parser = argparse.ArgumentParser(description="Australian Personal Motor decision logic")
    parser.add_argument("--coverage", required=True, choices=COVERAGE_OPTIONS)
    parser.add_argument("--market_value", type=float, default=None, help="Vehicle market value (for Comprehensive)")
    args = parser.parse_args()

    inputs = {}
    if args.market_value is not None:
        inputs["market_value"] = args.market_value

    out = summarize(args.coverage, inputs)
    print(json.dumps(out, indent=2))
