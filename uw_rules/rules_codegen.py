# rules_codegen.py
# Code generator: turn YAML rules into an explicit Python module with named functions.
from __future__ import annotations
import sys, ast
from datetime import datetime
from typing import Dict, Any, List, Tuple, Optional
import yaml
from pathlib import Path

def build_expr_code(expr_src: str, derived_names):
    tree = ast.parse(expr_src, mode="eval")

    def path_from(node):
        parts = []
        cur = node
        while True:
            if isinstance(cur, ast.Attribute):
                parts.append(cur.attr); cur = cur.value
            elif isinstance(cur, ast.Subscript):
                # Support Python 3.8-3.12 slice node shapes
                sl = getattr(cur, "slice", None)
                if isinstance(sl, ast.Constant):
                    parts.append(sl.value)
                elif hasattr(ast, "Index") and isinstance(sl, ast.Index) and isinstance(sl.value, ast.Constant):
                    parts.append(sl.value.value)
                else:
                    raise ValueError("Only constant subscripts are supported")
                cur = cur.value
            elif isinstance(cur, ast.Name):
                root = cur.id; break
            else:
                raise ValueError("Not a path-like node")
        parts.reverse()
        return root, parts

    def is_path_node(n):
        return isinstance(n, (ast.Attribute, ast.Subscript, ast.Name))

    def emit(node):
        if isinstance(node, ast.Constant):
            return repr(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return f"(-({emit(node.operand)}))"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return f"(not ({emit(node.operand)}))"
        if isinstance(node, ast.BinOp):
            opmap = {ast.Add:"+", ast.Sub:"-", ast.Mult:"*", ast.Div:"/", ast.Mod:"%"}
            op = opmap.get(type(node.op))
            if not op: raise ValueError(f"Unsupported binary op: {type(node.op).__name__}")
            return f"(({emit(node.left)}) {op} ({emit(node.right)}))"
        if isinstance(node, ast.BoolOp):
            op = " and " if isinstance(node.op, ast.And) else (" or " if isinstance(node.op, ast.Or) else None)
            if op is None: raise ValueError("Unsupported boolean operator")
            return "(" + op.join(emit(v) for v in node.values) + ")"
        if isinstance(node, ast.Compare):
            left = emit(node.left)
            parts = []
            cur = left
            for op, comp in zip(node.ops, node.comparators):
                right = emit(comp)
                if isinstance(op, ast.Eq): op_s = "=="
                elif isinstance(op, ast.NotEq): op_s = "!="
                elif isinstance(op, ast.Lt): op_s = "<"
                elif isinstance(op, ast.LtE): op_s = "<="
                elif isinstance(op, ast.Gt): op_s = ">"
                elif isinstance(op, ast.GtE): op_s = ">="
                else: raise ValueError("Unsupported comparison operator")
                parts.append(f"({cur} {op_s} {right})")
                cur = right
            return "(" + " and ".join(parts) + ")"
        if is_path_node(node):
            if isinstance(node, ast.Name) and node.id in derived_names:
                return f"_d[{node.id!r}]"
            root, segs = path_from(node)
            if root in ("applicant", "property", "coverages", "policy", "submission"):
                inner = ", ".join(repr(s) for s in segs) if segs else ""
                return f"_get(sub, {root!r}" + (", " + inner if inner else "") + ")"
            if isinstance(node, ast.Name):
                raise ValueError(f"Unknown name '{node.id}' in expression")
            raise ValueError("Unknown root in path")
        raise ValueError(f"Unsupported node type: {type(node).__name__}")

    return emit(tree.body)

def generate_module_source(data: dict) -> str:
    ruleset = data.get("ruleset", "unknown")
    version = str(data.get("version", "0.0.0"))
    derived = data.get("derived") or {}
    eligibility = data.get("eligibility") or []
    referrals = data.get("referrals") or []
    pricing = data.get("pricing_adjustments") or []
    default_decision = (data.get("decision_logic") or {}).get("default_decision", "QUOTE")

    derived_names = set(derived.keys())

    header = f'''# AUTO-GENERATED explicit rules module for "{ruleset}" (version {version})
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Any, List, Tuple, Optional

RULESET_NAME = {ruleset!r}
VERSION = {version!r}
DEFAULT_DECISION = {default_decision.strip().upper()!r}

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
    if 'submission' not in sub or not isinstance(sub['submission'], dict):
        sub['submission'] = {{}}
    if year is not None:
        sub['submission']['year'] = year
    yr = sub['submission'].get('year')
    if yr is None:
        sub['submission']['year'] = datetime.now().year
    _d: Dict[str, Any] = {{}}
'''
    for name, expr in derived.items():
        expr_code = build_expr_code(expr, derived_names)
        header += f"    _d[{name!r}] = {expr_code}\n"
    header += "    return _d\n\n"

    body = []
    elig_funcs = []
    for idx, rule in enumerate(eligibility, start=1):
        cond_src = rule['when']; reason = rule['reason']
        cond_code = build_expr_code(cond_src, derived_names)
        fname = f"eligibility_rule_{idx:02d}"; elig_funcs.append(fname)
        body.append(f'''def {fname}(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    # DECLINE if: {cond_src}
    if {cond_code}:
        return True, {reason!r}
    return False, ""
''')

    ref_funcs = []
    for idx, rule in enumerate(referrals, start=1):
        cond_src = rule['when']; reason = rule['reason']
        cond_code = build_expr_code(cond_src, derived_names)
        fname = f"referral_rule_{idx:02d}"; ref_funcs.append(fname)
        body.append(f'''def {fname}(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, str]:
    # REFERRAL if: {cond_src}
    if {cond_code}:
        return True, {reason!r}
    return False, ""
''')

    price_funcs = []
    for idx, rule in enumerate(pricing, start=1):
        cond_src = rule['when']; factor = float(rule['factor']); reason = rule['reason']
        cond_code = build_expr_code(cond_src, derived_names)
        fname = f"pricing_rule_{idx:02d}"; price_funcs.append(fname)
        body.append(f'''def {fname}(sub: Dict[str, Any], _d: Dict[str, Any]) -> Tuple[bool, float, str]:
    # Apply {factor} if: {cond_src}
    if {cond_code}:
        return True, {factor}, {reason!r}
    return False, 1.0, ""
''')

    lists_and_engine = f'''ELIGIBILITY_RULES = [{', '.join(elig_funcs)}]
REFERRAL_RULES = [{', '.join(ref_funcs)}]
PRICING_RULES = [{', '.join(price_funcs)}]

def evaluate(submission: Dict[str, Any], *, year: Optional[int] = None) -> DecisionResult:
    _d = compute_derived(submission, year=year)
    reasons: List[str] = []
    rate_factor: float = 1.0
    decision: Optional[str] = None

    for rule in ELIGIBILITY_RULES:
        hit, reason = rule(submission, _d)
        if hit:
            if reason: reasons.append(reason)
            decision = "DECLINE"
            return DecisionResult(RULESET_NAME, VERSION, decision, round(rate_factor, 6), reasons, _d)

    referral_hit = False
    for rule in REFERRAL_RULES:
        hit, reason = rule(submission, _d)
        if hit:
            referral_hit = True
            if reason: reasons.append(reason)
    if referral_hit:
        decision = "REFERRAL"

    for rule in PRICING_RULES:
        hit, factor, reason = rule(submission, _d)
        if hit:
            rate_factor *= factor
            if reason: reasons.append(reason)

    if decision is None:
        decision = DEFAULT_DECISION

    return DecisionResult(RULESET_NAME, VERSION, decision, round(rate_factor, 6), reasons, _d)
'''

    return header + ''.join(body) + lists_and_engine

def main():
    if len(sys.argv) < 3:
        print("Usage: python rules_codegen.py <rules.yaml> <output_module.py>")
        sys.exit(2)
    rules_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    with open(rules_path, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)
    src = generate_module_source(data)
    out_path.write_text(src, encoding='utf-8')
    print(f"Wrote {out_path}")

if __name__ == "__main__":
    main()
