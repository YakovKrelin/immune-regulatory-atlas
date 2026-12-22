"""Reference implementation of ScoringContract.V121.Canonical (protocol v1.2.1)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
import math

getcontext().prec = 60

PROFILES = {
    "MECHANISM": (0.50, 0.25, 0.25),
    "TRANSLATIONAL": (0.25, 0.50, 0.25),
    "REPLICATION_OR_MEASUREMENT": (0.25, 0.25, 0.50),
    "BALANCED": (0.34, 0.33, 0.33),
}
EXPONENT_SUM_TOLERANCE = 1e-9
DELTA_LEANING_AT = 1.5
DELTA_DOMINATED_AT = 4.0
MAX_WEIGHT = 10.0


class V121Error(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def round4(x) -> float:
    """Half away from zero to 4 decimals, applied once at output."""
    if not _is_number(x) or not math.isfinite(x):
        raise V121Error("V121.WEIGHT_TYPE")
    try:
        dec = Decimal(str(x))
    except InvalidOperation as exc:
        raise V121Error("V121.WEIGHT_TYPE") from exc
    rounded = dec.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    return float(rounded)


def _check_axis(x) -> int:
    if not _is_number(x) or not math.isfinite(x) or x != math.floor(x):
        raise V121Error("V121.AXIS_TYPE")
    if x < 0 or x > 4:
        raise V121Error("V121.AXIS_RANGE")
    return int(x)


def _check_exponents(a, b, c) -> tuple[Decimal, Decimal, Decimal]:
    vals = []
    for e in (a, b, c):
        if not _is_number(e) or not math.isfinite(e):
            raise V121Error("V121.EXPONENT_TYPE")
        vals.append(Decimal(str(e)))
    da, db, dc = vals
    for d in (da, db, dc):
        if d <= Decimal("0") or d > Decimal("1"):
            raise V121Error("V121.EXPONENT_RANGE")
    if abs((da + db + dc) - Decimal("1")) > Decimal(str(EXPONENT_SUM_TOLERANCE)):
        raise V121Error("V121.EXPONENT_SUM")
    return da, db, dc


def score(axis_c, axis_r, axis_m, exp_a, exp_b, exp_c) -> float:
    c = _check_axis(axis_c)
    r = _check_axis(axis_r)
    m = _check_axis(axis_m)
    da, db, dc = _check_exponents(exp_a, exp_b, exp_c)
    if c == 0 or r == 0 or m == 0:
        return 0.0
    val = (
        Decimal("10")
        * (Decimal(c) / Decimal("4")) ** da
        * (Decimal(r) / Decimal("4")) ** db
        * (Decimal(m) / Decimal("4")) ** dc
    )
    return float(val.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def profile_weights(profile: str) -> tuple[float, float, float]:
    if not isinstance(profile, str) or profile not in PROFILES:
        raise V121Error("V121.PROFILE_UNKNOWN")
    return PROFILES[profile]


def score_for_profile(axis_c, axis_r, axis_m, profile: str) -> float:
    a, b, c = profile_weights(profile)
    return score(axis_c, axis_r, axis_m, a, b, c)


def _check_weight(w) -> float:
    if not _is_number(w) or not math.isfinite(w):
        raise V121Error("V121.WEIGHT_TYPE")
    if w < 0 or w > MAX_WEIGHT:
        raise V121Error("V121.WEIGHT_RANGE")
    return float(w)


def unit_weight(study_weights: list) -> float:
    if not isinstance(study_weights, list) or len(study_weights) == 0:
        raise V121Error("V121.EMPTY_UNIT")
    return max(_check_weight(w) for w in study_weights)


def unit_sum_diagnostic(study_weights: list) -> float:
    if not isinstance(study_weights, list) or len(study_weights) == 0:
        raise V121Error("V121.EMPTY_UNIT")
    total = sum(Decimal(str(_check_weight(w))) for w in study_weights)
    return float(total.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def side_weight(studies: list) -> float:
    units: dict[str, list[float]] = {}
    for item in studies:
        unit_id, w = item
        if not isinstance(unit_id, str) or unit_id == "":
            raise V121Error("V121.UNIT_ID")
        units.setdefault(unit_id, []).append(_check_weight(w))
    total = sum((Decimal(str(unit_weight(ws))) for ws in units.values()), Decimal('0'))
    return float(total.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def classify(side_a, side_b) -> dict:
    for s in (side_a, side_b):
        if not _is_number(s) or not math.isfinite(s):
            raise V121Error("V121.WEIGHT_TYPE")
        if s < 0:
            raise V121Error("V121.WEIGHT_RANGE")
    delta_dec = abs(Decimal(str(side_a)) - Decimal(str(side_b))).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )
    delta = float(delta_dec)
    if delta < DELTA_LEANING_AT:
        band = "unresolved"
    elif delta < DELTA_DOMINATED_AT:
        band = "leaning"
    else:
        band = "dominated"
    leader = "none" if delta == 0.0 else ("A" if side_a > side_b else "B")
    return {"band": band, "delta": delta, "leader": leader}

