"""Generate golden_vectors_v121.json, cross-check at 60 digits, and triage variants."""

from decimal import Decimal, ROUND_HALF_UP, getcontext
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reference_scoring as ref  # noqa: E402

getcontext().prec = 60
NAN = {"special": "NaN"}


def decode(x):
    if isinstance(x, dict) and "special" in x:
        return float("nan")
    if isinstance(x, list):
        return [decode(i) for i in x]
    return x


def profile_vectors():
    triples = [
        (4, 4, 4), (3, 3, 3), (2, 2, 2), (1, 1, 1),
        (4, 2, 2), (2, 4, 2), (2, 2, 4), (4, 1, 2), (1, 4, 3), (3, 4, 1),
    ]
    short = {
        "MECHANISM": "MECH",
        "TRANSLATIONAL": "TRAN",
        "REPLICATION_OR_MEASUREMENT": "REPL",
        "BALANCED": "BAL",
    }
    out = []
    for p in ref.PROFILES:
        for c, r, m in triples:
            out.append({"id": f"W-{short[p]}-{c}{r}{m}", "fn": "score_for_profile",
                        "input": {"C": c, "R": r, "M": m, "profile": p}})
    for p in ref.PROFILES:
        for c, r, m in [(0, 4, 4), (4, 0, 4), (4, 4, 0)]:
            out.append({"id": f"Z-{short[p]}-{c}{r}{m}", "fn": "score_for_profile",
                        "input": {"C": c, "R": r, "M": m, "profile": p}})
    out.append({"id": "Z-BAL-000", "fn": "score_for_profile",
                "input": {"C": 0, "R": 0, "M": 0, "profile": "BALANCED"}})
    return out


def custom_exponent_vectors():
    rows = [
        ("CE-01", 4, 1, 1, 0.8, 0.1, 0.1),
        ("CE-02", 2, 3, 4, 0.6, 0.2, 0.2),
        ("CE-03", 3, 3, 3, 0.2, 0.3, 0.5),
        ("CE-04", 4, 2, 1, 1 / 3, 1 / 3, 1 / 3),
        ("CE-05", 4, 4, 4, 0.5, 0.25, 0.2500000005),
        ("CE-06", 1, 1, 1, 0.9, 0.05, 0.05),
    ]
    return [
        {"id": i, "fn": "score", "input": {"C": c, "R": r, "M": m, "a": a, "b": b, "c": exp_c}}
        for i, c, r, m, a, b, exp_c in rows
    ]


def score_error_vectors():
    base = {"C": 3, "R": 3, "M": 3, "a": 0.34, "b": 0.33, "c": 0.33}

    def v(i, **kw):
        d = dict(base)
        d.update(kw)
        return {"id": i, "fn": "score", "input": d}

    out = [
        v("E-AX-01", C=5), v("E-AX-02", C=-1), v("E-AX-03", R=2.5), v("E-AX-04", M=NAN),
        v("E-AX-05", C=None), v("E-AX-06", C="3"), v("E-AX-07", R="high"), v("E-AX-08", M=True),
        v("E-EX-01", a=0.5, b=0.3, c=0.3), v("E-EX-02", a=0.4, b=0.25, c=0.25),
        v("E-EX-03", a=0.0, b=0.5, c=0.5), v("E-EX-04", a=-0.1, b=0.6, c=0.5),
        v("E-EX-05", a=NAN), v("E-EX-06", a=0.5, b=0.25, c=0.250000002),
        v("E-EX-07", c=None),
    ]
    for i, p in [("E-PR-01", "mechanism"), ("E-PR-02", "UNKNOWN"), ("E-PR-03", ""), ("E-PR-04", None)]:
        out.append({"id": i, "fn": "score_for_profile", "input": {"C": 3, "R": 3, "M": 3, "profile": p}})
    return out


def rounding_vectors():
    xs = [
        ("RD-01", 0.03125), ("RD-02", 0.15625), ("RD-03", 0.28125), ("RD-04", 9.90625),
        ("RD-05", 0.09375), ("RD-06", 0.0), ("RD-07", 10.0), ("RD-08", 2.5),
        ("RD-09", 0.00004), ("RD-10", 7.13974999), ("RD-11", 7.13975001),
    ]
    return [{"id": i, "fn": "round4", "input": {"x": x}} for i, x in xs]


def unit_vectors():
    cases = [
        ("U-01", [8.0593, 7.5]), ("U-02", [7.5, 8.0593, 3.0]), ("U-03", [6.5804]),
        ("U-04", [0.0, 0.0]), ("U-05", [0.0, 2.5]), ("U-06", [5.0, 5.0, 5.0]),
        ("U-07", [10.0, 9.9999]),
    ]
    return [{"id": i, "fn": "unit_weight", "input": {"ws": ws}} for i, ws in cases]


def unit_error_vectors():
    cases = [
        ("UE-01", []), ("UE-02", [-0.0001]), ("UE-03", [10.0001]),
        ("UE-04", [NAN]), ("UE-05", [None]), ("UE-06", ["7.5"]),
    ]
    return [{"id": i, "fn": "unit_weight", "input": {"ws": ws}} for i, ws in cases]


def unit_diag_vectors():
    return [
        {"id": "UD-01", "fn": "unit_sum_diagnostic", "input": {"ws": [8.0593, 7.5]}},
        {"id": "UD-02", "fn": "unit_sum_diagnostic", "input": {"ws": [5.0, 5.0, 5.0]}},
    ]


def st(unit, w):
    return {"unit_id": unit, "w": w}


def side_vectors():
    cases = [
        ("S-01", [st("U1", 8.0593), st("U1", 7.5)]),
        ("S-02", [st("U1", 8.0593), st("U2", 7.5)]),
        ("S-03", [st("U1", 8.0593), st("U2", 7.5), st("U3", 6.5804)]),
        ("S-04", [st("U1", 5.0), st("U1", 5.0), st("U2", 2.5)]),
        ("S-05", []),
        ("S-06", [st("U2", 7.5), st("U1", 8.0593), st("U2", 6.0)]),
    ]
    return [{"id": i, "fn": "side_weight", "input": {"studies": s}} for i, s in cases]


def side_error_vectors():
    return [
        {"id": "SE-01", "fn": "side_weight", "input": {"studies": [st("", 5.0)]}},
        {"id": "SE-02", "fn": "side_weight", "input": {"studies": [st(None, 5.0)]}},
        {"id": "SE-03", "fn": "side_weight", "input": {"studies": [st("U1", 11.0)]}},
    ]


def classify_vectors():
    cases = [
        ("C-01", 5.0, 5.0), ("C-02", 6.5, 5.0), ("C-03", 6.4999, 5.0), ("C-04", 9.0, 5.0),
        ("C-05", 8.9999, 5.0), ("C-06", 5.0, 9.0), ("C-07", 5.0, 6.5), ("C-08", 0.0, 0.0),
        ("C-09", 15.5593, 14.0804), ("C-10", 22.1397, 7.5), ("C-11", 3.0, 3.00004),
    ]
    return [{"id": i, "fn": "classify", "input": {"S_A": a, "S_B": b}} for i, a, b in cases]


def classify_error_vectors():
    return [
        {"id": "CE-E-01", "fn": "classify", "input": {"S_A": -0.1, "S_B": 1.0}},
        {"id": "CE-E-02", "fn": "classify", "input": {"S_A": NAN, "S_B": 1.0}},
        {"id": "CE-E-03", "fn": "classify", "input": {"S_A": None, "S_B": 1.0}},
    ]


def chain_vectors():
    damage_ind = [st("EU_D1", 8.0593), st("EU_D2", 7.5)]
    repair_ind = [st("EU_R1", 7.5), st("EU_R2", 6.5804)]
    damage_dep = [st("EU_DAMAGE", 8.0593), st("EU_DAMAGE", 7.5)]
    repair_dep = [st("EU_REPAIR", 7.5), st("EU_REPAIR", 6.5804)]
    return [
        {"id": "R-ILB-01", "fn": "chain", "input": {"side_a": damage_ind, "side_b": repair_ind},
         "note": "four independent units"},
        {"id": "R-ILB-02", "fn": "chain", "input": {"side_a": damage_dep, "side_b": repair_dep},
         "note": "one unit per side; reproduces the reported delta 0.5593"},
        {"id": "R-SYN-01", "fn": "chain",
         "input": {"side_a": [st("A1", 9.0), st("A2", 8.0)], "side_b": [st("B1", 5.0), st("B1", 4.0)]},
         "note": "two units against one: 17.0 vs 5.0"},
    ]


def evaluate(vec):
    fn, inp = vec["fn"], {k: decode(v) for k, v in vec["input"].items()}
    if fn == "score_for_profile":
        return ref.score_for_profile(inp["C"], inp["R"], inp["M"], inp["profile"])
    if fn == "score":
        return ref.score(inp["C"], inp["R"], inp["M"], inp["a"], inp["b"], inp["c"])
    if fn == "round4":
        return ref.round4(inp["x"])
    if fn == "unit_weight":
        return ref.unit_weight(inp["ws"])
    if fn == "unit_sum_diagnostic":
        return ref.unit_sum_diagnostic(inp["ws"])
    if fn == "side_weight":
        return ref.side_weight([(s["unit_id"], s["w"]) for s in inp["studies"]])
    if fn == "classify":
        return ref.classify(inp["S_A"], inp["S_B"])
    if fn == "chain":
        sa = ref.side_weight([(s["unit_id"], s["w"]) for s in inp["side_a"]])
        sb = ref.side_weight([(s["unit_id"], s["w"]) for s in inp["side_b"]])
        out = ref.classify(sa, sb)
        out.update({"S_A": sa, "S_B": sb})
        return out
    raise ValueError(fn)


def attach_expected(vecs, expect_error=False):
    for v in vecs:
        if expect_error:
            try:
                evaluate(v)
            except ref.V121Error as e:
                v["expected"] = {"error": e.code}
            else:
                raise SystemExit(f"{v['id']}: expected an error but none was raised")
        else:
            v["expected"] = {"value": evaluate(v)}
    return vecs


def hp_score(c, r, m, a, b, exp_c):
    if 0 in (c, r, m):
        return Decimal(0)
    s = (
        Decimal(str(a)) * (Decimal(c) / 4).ln()
        + Decimal(str(b)) * (Decimal(r) / 4).ln()
        + Decimal(str(exp_c)) * (Decimal(m) / 4).ln()
    )
    return 10 * s.exp()


def tie_distance(x):
    scaled = Decimal(str(x)) * 10000
    frac = scaled - scaled.to_integral_value(rounding="ROUND_FLOOR")
    return abs(frac - Decimal("0.5"))


def cross_check(groups):
    problems, checked, tie_checked = [], 0, 0
    for v in groups["weight"]:
        inp = v["input"]
        a, b, c = (
            ref.PROFILES[inp["profile"]]
            if v["fn"] == "score_for_profile"
            else (inp["a"], inp["b"], inp["c"])
        )
        hp = hp_score(inp["C"], inp["R"], inp["M"], a, b, c)
        hp_r = hp.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        if hp_r != Decimal(repr(v["expected"]["value"])):
            problems.append(f"{v['id']}: reference {v['expected']['value']} vs high precision {hp_r}")
        if hp != 0 and tie_distance(hp) < Decimal("1e-6"):
            problems.append(f"{v['id']}: unrounded value too close to a rounding tie ({hp})")
        checked += 1
    for v in groups["rounding"]:
        x = v["input"]["x"]
        if (Decimal(str(x)) * 10000) % 1 == Decimal("0.5"):
            tie_checked += 1
        elif tie_distance(x) < Decimal("1e-6"):
            problems.append(f"{v['id']}: near-tie but not an exact tie")
    return problems, checked, tie_checked


def main(out_dir):
    groups = {
        "weight": attach_expected(profile_vectors() + custom_exponent_vectors()),
        "weight_errors": attach_expected(score_error_vectors(), expect_error=True),
        "rounding": attach_expected(rounding_vectors()),
        "unit": attach_expected(unit_vectors() + unit_diag_vectors()),
        "unit_errors": attach_expected(unit_error_vectors(), expect_error=True),
        "side": attach_expected(side_vectors()),
        "side_errors": attach_expected(side_error_vectors(), expect_error=True),
        "classify": attach_expected(classify_vectors()),
        "classify_errors": attach_expected(classify_error_vectors(), expect_error=True),
        "chain": attach_expected(chain_vectors()),
    }
    problems, checked, ties = cross_check(groups)
    if problems:
        for p in problems:
            print(" ", p)
        raise SystemExit("CROSS-CHECK FAILED")

    doc = {
        "contract": {
            "id": "ScoringContract.V121.Canonical",
            "protocol_version": "1.2.1",
            "formula": "w = 10 * (C/4)^a * (R/4)^b * (M/4)^c",
            "axis_domain": "integer 0..4",
            "zero_axis_rule": "any axis == 0 -> 0.0",
            "rounding": "4 decimals, half away from zero, applied once to the final value",
            "unit_aggregation": "max",
            "side_weight": "sum of unit weights, rounded to 4 decimals",
            "classification": {
                "unresolved": "delta < 1.5",
                "leaning": "1.5 <= delta < 4.0",
                "dominated": "delta >= 4.0",
                "delta": "round4(abs(S_A - S_B))",
            },
            "profiles": {k: {"a": v[0], "b": v[1], "c": v[2]} for k, v in ref.PROFILES.items()},
            "exponent_sum_tolerance": ref.EXPONENT_SUM_TOLERANCE,
            "special_inputs": '{"special":"NaN"} means [double]::NaN; JSON null means $null',
            "status": "provisional: profile exponents and delta cut points are Appendix A defaults",
        },
        "groups": groups,
    }
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "golden_vectors_v121.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(f"OK: {sum(len(v) for v in groups.values())} vectors; 60-digit checks={checked}; ties={ties}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
