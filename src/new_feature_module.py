def normalize_score(value: float) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise TypeError("value must be numeric")
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return float(value)
