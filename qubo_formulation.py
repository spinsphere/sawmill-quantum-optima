"""
QUBO formulation and Ising Hamiltonian construction for sawmill optimization.

Translates the board-packing problem into a Quadratic Unconstrained Binary
Optimization (QUBO) matrix, then maps it to an Ising Hamiltonian suitable
for QAOA.
"""

import numpy as np
from data_generator import BoardCandidate, Log, _board_intersects_defect


def _boards_overlap(a: BoardCandidate, b: BoardCandidate, kerf=0.125):
    """Check if two board candidates have spatial overlap in cross-section."""
    a_left = a.cx - a.width / 2.0
    a_right = a.cx + a.width / 2.0
    a_bottom = a.cy - a.height / 2.0
    a_top = a.cy + a.height / 2.0

    b_left = b.cx - b.width / 2.0
    b_right = b.cx + b.width / 2.0
    b_bottom = b.cy - b.height / 2.0
    b_top = b.cy + b.height / 2.0

    overlap_x = max(0, min(a_right, b_right) - max(a_left, b_left))
    overlap_y = max(0, min(a_top, b_top) - max(a_bottom, b_bottom))
    return overlap_x * overlap_y


def build_qubo(log: Log, lambda1=None, lambda2=50.0, lambda3=None):
    """
    Build the QUBO matrix for a log's board candidates.

    Q[i,i] = -value_i + boundary_penalty_i + defect_penalty_i
    Q[i,j] = lambda1 * overlap_area(i,j)   for i < j

    Returns: (Q, candidates) where Q is an n×n numpy array.
    """
    candidates = log.board_candidates
    n = len(candidates)
    if n == 0:
        return np.zeros((0, 0)), candidates

    max_value = max(c.value for c in candidates) if candidates else 1.0
    if lambda1 is None:
        lambda1 = 2.0 * max_value
    if lambda3 is None:
        lambda3 = 1.5 * max_value

    Q = np.zeros((n, n))

    # Linear terms (diagonal)
    for i, ci in enumerate(candidates):
        # reward (negative = minimize → maximize value)
        Q[i, i] -= ci.value

        # defect penalty
        grade_mult = {'premium': 3.0, 'standard': 1.5, 'economy': 0.5}
        for d in log.defects:
            if _board_intersects_defect(ci, d):
                Q[i, i] += lambda3 * grade_mult.get(ci.grade, 1.0)

    # Quadratic terms (overlap penalty)
    for i in range(n):
        for j in range(i + 1, n):
            area = _boards_overlap(candidates[i], candidates[j])
            if area > 0:
                penalty = lambda1 * area / (candidates[i].width * candidates[i].height)
                Q[i, j] += penalty
                Q[j, i] += penalty

    return Q, candidates


def qubo_to_ising(Q):
    """
    Convert QUBO matrix to Ising model coefficients.

    Substitution: x_i = (1 - Z_i) / 2

    Returns: (h, J, offset)
        h: dict of linear coefficients {i: h_i}
        J: dict of coupling coefficients {(i,j): J_ij}
        offset: constant energy offset
    """
    n = Q.shape[0]
    h = {}
    J = {}
    offset = 0.0

    for i in range(n):
        offset += Q[i, i] / 2.0
        h[i] = -Q[i, i] / 2.0

    for i in range(n):
        for j in range(i + 1, n):
            q_ij = Q[i, j] + Q[j, i]
            if abs(q_ij) > 1e-12:
                offset += q_ij / 4.0
                h[i] -= q_ij / 4.0
                h[j] -= q_ij / 4.0
                J[(i, j)] = q_ij / 4.0

    return h, J, offset


def build_qubo_for_remaining(log: Log, excluded_indices: set,
                              revealed_defects: list = None):
    """
    Rebuild QUBO after defect discovery, excluding already-cut boards.

    Used for the dynamic re-optimization step.
    """
    if revealed_defects:
        log.defects.extend(revealed_defects)

    # filter out excluded candidates
    remaining = [c for c in log.board_candidates if c.index not in excluded_indices]
    filtered_log = Log(
        diameter_large=log.diameter_large,
        diameter_small=log.diameter_small,
        length=log.length,
        taper_rate=log.taper_rate,
        defects=log.defects,
        board_candidates=remaining,
    )
    return build_qubo(filtered_log)
