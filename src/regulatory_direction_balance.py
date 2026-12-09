def compute_direction_balance(activating: int, inhibiting: int) -> float:
    if isinstance(activating, bool) or isinstance(inhibiting, bool):
        raise TypeError("counts must not be bool")
    if not isinstance(activating, int) or not isinstance(inhibiting, int):
        raise TypeError("counts must be int")
    if activating < 0 or inhibiting < 0:
        raise ValueError("counts cannot be negative")
    total = activating + inhibiting
    if total == 0:
        return 0.0
    return round((activating - inhibiting) / total, 6)
