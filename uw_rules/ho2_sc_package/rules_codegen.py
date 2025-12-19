
import yaml, textwrap, pathlib
from typing import Any, Dict

HEADER = '''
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
'''

def compile_spec_to_module(spec_path: str, out_module_path: str):
    spec = yaml.safe_load(open(spec_path, "r", encoding="utf-8"))
    rs = spec.get("ruleset", "RULESET")
    version = spec.get("version", "0.0.0")
    params = spec.get("parameters", {}) or {}

    lines = []
    ap = lines.append
    ap(HEADER)
    ap(f'PARAMETERS = {params!r}\n')
    ap(f'RULESET = {rs!r}\nVERSION = {version!r}\n')

    def locals_block(indent="    "):
        block = """
policy = Dot(ctx.get('policy', {}))
property = Dot(ctx.get('property', {}))
applicant = Dot(ctx.get('applicant', {}))
occupancy = Dot(ctx.get('occupancy', {}))
coverages = Dot(ctx.get('coverages', {}))
submission = Dot(ctx.get('submission', {}))
derived = Dot(ctx.get('derived', {}))
parameters = Dot(ctx.get('parameters', PARAMETERS))
"""
        return textwrap.indent(block.strip("\n"), indent)

    # Derived
    ap("\n# Derived calculations\n")
    ap("def compute_derived(ctx: Dict[str, Any]) -> Dict[str, Any]:\n")
    ap("    ctx.setdefault('parameters', PARAMETERS)\n")
    ap("    d = {}\n")
    ap(locals_block("    "))
    for name, expr in (spec.get("derived", {}) or {}).items():
        ap(f"    try:\n")
        ap(f"        {name} = {expr}\n")
        ap(f"    except Exception:\n")
        ap(f"        {name} = None\n")
        ap(f"    d['{name}'] = {name}\n")
    ap("    ctx['derived'] = d\n")
    ap("    return d\n")

    # Eligibility
    elig = spec.get("eligibility", []) or []
    ap("\n# Eligibility rules (must-pass)\n")
    for idx, rule in enumerate(elig, 1):
        cond = rule.get("when", "True")
        ap(f"def eligibility_{idx}(ctx):\n")
        ap(locals_block("    "))
        ap(f"    return bool({cond})\n")

    # Referrals
    refs = spec.get("referrals", []) or []
    ap("\n# Referral rules\n")
    for idx, rule in enumerate(refs, 1):
        cond = rule.get("when", "False")
        ap(f"def referral_{idx}(ctx):\n")
        ap(locals_block("    "))
        ap(f"    return bool({cond})\n")

    # Declines
    decs = spec.get("declines", []) or []
    ap("\n# Decline rules\n")
    for idx, rule in enumerate(decs, 1):
        cond = rule.get("when", "False")
        ap(f"def decline_{idx}(ctx):\n")
        ap(locals_block("    "))
        ap(f"    return bool({cond})\n")

    # Deductibles
    dg = spec.get("deductible_guidance", []) or []
    ap("\n# Deductible guidance calculators\n")
    for idx, rule in enumerate(dg, 1):
        nm = rule.get("name", f"Deductible {idx}")
        block = rule.get("compute", "result = {}")
        ap(f"def deductible_{idx}(ctx):\n")
        ap(locals_block("    "))
        ap("    result = {}\n")
        ap("    try:\n")
        ap(textwrap.indent(block, "        "))
        ap("\n    except Exception:\n")
        ap("        result = {}\n")
        ap("    return result\n")

    # Tables
    ap("\nELIGIBILITY_RULES = [\n")
    for idx, rule in enumerate(elig, 1):
        ap(f"    ({rule.get('name', f'Eligibility {idx}')!r}, eligibility_{idx}, {rule.get('on_fail','Eligibility failed')!r}),\n")
    ap("]\n")
    ap("REFERRAL_RULES = [\n")
    for idx, rule in enumerate(refs, 1):
        ap(f"    ({rule.get('name', f'Referral {idx}')!r}, referral_{idx}, {rule.get('reason','Refer')!r}),\n")
    ap("]\n")
    ap("DECLINE_RULES = [\n")
    for idx, rule in enumerate(decs, 1):
        ap(f"    ({rule.get('name', f'Decline {idx}')!r}, decline_{idx}, {rule.get('reason','Decline')!r}),\n")
    ap("]\n")
    ap("DEDUCTIBLE_FUNCS = [\n")
    for idx, rule in enumerate(dg, 1):
        ap(f"    ({rule.get('name', f'Deductible {idx}')!r}, deductible_{idx}),\n")
    ap("]\n")

    # Orchestrator
    ap("""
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
""")

    pathlib.Path(out_module_path).write_text("\n".join(lines), encoding="utf-8")
