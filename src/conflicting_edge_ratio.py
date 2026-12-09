def compute_conflicting_edge_ratio(conflicting_edges: int, total_edges: int) -> float:
    if isinstance(conflicting_edges, bool) or isinstance(total_edges, bool):
        raise TypeError("edge counts must not be bool")
    if not isinstance(conflicting_edges, int) or not isinstance(total_edges, int):
        raise TypeError("edge counts must be int")
    if total_edges < 0:
        raise ValueError("total_edges cannot be negative")
    if conflicting_edges < 0:
        raise ValueError("conflicting_edges cannot be negative")
    if conflicting_edges > total_edges:
        raise ValueError("conflicting_edges cannot exceed total_edges")
    if total_edges == 0:
        return 0.0
    return round(conflicting_edges / total_edges, 6)
