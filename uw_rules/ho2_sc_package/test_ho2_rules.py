
import json, importlib.util, sys, pathlib

BASE = pathlib.Path(__file__).parent
SPEC = BASE / "ho2_sc_decision_spec.yml"
OUT = BASE / "ho2_rules.py"

# Load samples
SAMPLES = json.loads((BASE / "sample_submissions.json").read_text())

def load_module():
    spec = importlib.util.spec_from_file_location("ho2_rules", str(OUT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def test_charleston_referral():
    mod = load_module()
    res = mod.decide(SAMPLES["charleston_near_coast"])
    print(res)
    assert res["outcome"] == "REFER", res
    assert any("Coastal proximity" in r for r in res["reasons"]["refer"])
    # NSD should be 5% within 3mi
    assert abs(res["deductible_guidance"]["named_storm_pct"] - 0.05) < 1e-9

def test_columbia_eligible():
    mod = load_module()
    res = mod.decide(SAMPLES["columbia_inland"])
    assert res["outcome"] == "ELIGIBLE", res
    # NSD should be 2% inland
    assert abs(res["deductible_guidance"]["named_storm_pct"] - 0.02) < 1e-9

if __name__ == "__main__":
    test_charleston_referral()
    test_columbia_eligible()