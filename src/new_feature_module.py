def clamp_unit_score(score: float) -> float:
    if not isinstance(score, (int, float)) or isinstance(score, bool):
        raise TypeError("score must be numeric")
    if score < 0.0:
        return 0.0
    if score > 1.0:
        return 1.0
    return float(score)
