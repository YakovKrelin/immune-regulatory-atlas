def compute_pathway_coverage(observed_genes: int, total_genes: int) -> float:
    if isinstance(observed_genes, bool) or isinstance(total_genes, bool):
        raise TypeError("counts must not be bool")
    if not isinstance(observed_genes, int) or not isinstance(total_genes, int):
        raise TypeError("counts must be int")
    if total_genes <= 0:
        raise ValueError("total_genes must be positive")
    if observed_genes < 0:
        raise ValueError("observed_genes cannot be negative")
    if observed_genes >= total_genes:
        return 1.0
    return round(observed_genes / total_genes, 6)
