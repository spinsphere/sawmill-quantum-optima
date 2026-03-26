"""
Synthetic 3D log and defect generator for sawmill simulation.

Generates cylindrical logs with realistic taper and stochastic internal
defect zones, plus a market price dictionary for board dimensions.
"""

import numpy as np
from dataclasses import dataclass, field


@dataclass
class Defect:
    """A spherical defect zone inside a log."""
    x: float  # center x (cross-section)
    y: float  # center y (cross-section)
    z: float  # center z (along length)
    radius: float
    kind: str  # 'knot', 'rot', 'crack'
    hidden: bool  # not visible on surface — discovered during cutting


@dataclass
class BoardCandidate:
    """A potential board placement within a log cross-section."""
    width: float       # inches
    height: float      # inches
    cx: float          # center x in cross-section
    cy: float          # center y in cross-section
    length: float      # effective board length (feet)
    grade: str         # 'premium', 'standard', 'economy'
    value: float       # market value ($)
    index: int = 0     # unique id


@dataclass
class Log:
    """A 3D cylindrical log with taper and defects."""
    diameter_large: float   # inches (butt end)
    diameter_small: float   # inches (top end)
    length: float           # feet
    taper_rate: float       # inches per foot
    defects: list = field(default_factory=list)
    board_candidates: list = field(default_factory=list)

    @property
    def volume_cubic_feet(self):
        """Huber's formula: V = L * π/4 * D_mid²"""
        d_mid = (self.diameter_large + self.diameter_small) / 2.0
        return self.length * np.pi / 4.0 * (d_mid / 12.0) ** 2

    def radius_at_z(self, z_feet):
        """Radius in inches at position z along the log."""
        frac = z_feet / self.length
        d = self.diameter_large - self.taper_rate * z_feet
        return max(d / 2.0, 0.0)


# ---------------------------------------------------------------------------
# Market prices ($ per board-foot) by nominal dimensions
# ---------------------------------------------------------------------------

MARKET_PRICES = {
    # (width_in, height_in): {grade: price_per_bdft}
    (2, 4):  {'premium': 1.20, 'standard': 0.85, 'economy': 0.50},
    (2, 6):  {'premium': 1.35, 'standard': 0.95, 'economy': 0.55},
    (2, 8):  {'premium': 1.50, 'standard': 1.05, 'economy': 0.60},
    (2, 10): {'premium': 1.65, 'standard': 1.15, 'economy': 0.65},
    (2, 12): {'premium': 1.80, 'standard': 1.25, 'economy': 0.70},
    (4, 4):  {'premium': 1.40, 'standard': 1.00, 'economy': 0.60},
    (4, 6):  {'premium': 1.55, 'standard': 1.10, 'economy': 0.65},
    (6, 6):  {'premium': 1.70, 'standard': 1.20, 'economy': 0.70},
    (1, 4):  {'premium': 1.00, 'standard': 0.70, 'economy': 0.40},
    (1, 6):  {'premium': 1.10, 'standard': 0.78, 'economy': 0.45},
}

BOARD_DIMS = list(MARKET_PRICES.keys())

# Primary board dimensions for quantum-tractable problem sizes.
# Uses a subset of standard lumber sizes to keep candidate count ≤ ~20 per log.
BOARD_DIMS_COMPACT = [(2, 4), (2, 6), (4, 4)]


def _random_defects(rng, diameter, length, n_defects):
    """Generate stochastic defect zones inside a log."""
    defects = []
    max_r = diameter / 2.0
    for _ in range(n_defects):
        # defects more likely near center (heartwood)
        r = rng.exponential(max_r * 0.35)
        r = min(r, max_r * 0.85)
        theta = rng.uniform(0, 2 * np.pi)
        x = r * np.cos(theta)
        y = r * np.sin(theta)
        z = rng.uniform(0.5, length - 0.5)  # feet along log
        radius = rng.uniform(1.0, 3.0)      # inches — larger defects
        kind = rng.choice(['knot', 'rot', 'crack'], p=[0.6, 0.25, 0.15])
        hidden = r < max_r * 0.6            # interior defects are hidden
        defects.append(Defect(x, y, z, radius, kind, hidden))
    return defects


def _board_intersects_defect(board, defect, kerf=0.125):
    """Check if a board candidate overlaps a defect zone (2D cross-section)."""
    half_w = board.width / 2.0 + kerf
    half_h = board.height / 2.0 + kerf
    # closest point on rectangle to defect center
    closest_x = np.clip(defect.x, board.cx - half_w, board.cx + half_w)
    closest_y = np.clip(defect.y, board.cy - half_h, board.cy + half_h)
    dist = np.sqrt((closest_x - defect.x) ** 2 + (closest_y - defect.y) ** 2)
    return dist < defect.radius


def _board_fits_in_log(board, log):
    """Check all 4 corners of the board fit inside the log at the smallest diameter."""
    r_min = log.diameter_small / 2.0
    half_w = board.width / 2.0
    half_h = board.height / 2.0
    corners = [
        (board.cx - half_w, board.cy - half_h),
        (board.cx + half_w, board.cy - half_h),
        (board.cx - half_w, board.cy + half_h),
        (board.cx + half_w, board.cy + half_h),
    ]
    for cx, cy in corners:
        if cx * cx + cy * cy > r_min * r_min:
            return False
    return True


def _enumerate_board_candidates(log, kerf=0.125):
    """
    Place candidate boards using offset grids within the log cross-section.

    Uses two offset grid passes to create overlapping candidates — this
    is crucial for QAOA to find combinations the greedy solver misses.
    """
    candidates = []
    r = log.diameter_small / 2.0
    idx = 0

    for w, h in BOARD_DIMS_COMPACT:
        step_x = w + kerf + 3.5
        step_y = h + kerf + 3.5
        # two grid passes: standard + offset by half-step
        for offset_frac in [0.0, 0.5]:
            nx = int(2 * r / step_x)
            ny = int(2 * r / step_y)
            for ix in range(nx):
                for iy in range(ny):
                    cx = -r + step_x * (ix + 0.5 + offset_frac)
                    cy = -r + step_y * (iy + 0.5 + offset_frac)
                    board = BoardCandidate(
                        width=w, height=h, cx=cx, cy=cy,
                        length=log.length, grade='standard', value=0.0, index=idx
                    )
                    if not _board_fits_in_log(board, log):
                        continue

                    # determine grade based on defect exposure
                    defect_hits = sum(
                        1 for d in log.defects
                        if _board_intersects_defect(board, d)
                    )
                    if defect_hits == 0:
                        board.grade = 'premium'
                    elif defect_hits <= 1:
                        board.grade = 'standard'
                    else:
                        board.grade = 'economy'

                    # calculate value: board-feet * price
                    board_feet = (w * h * log.length) / 12.0
                    price = MARKET_PRICES[(w, h)][board.grade]
                    board.value = board_feet * price
                    board.index = idx
                    candidates.append(board)
                    idx += 1

    return candidates


def generate_log(seed=None):
    """Generate a single synthetic log with defects and board candidates."""
    rng = np.random.default_rng(seed)

    diameter_large = rng.uniform(14, 24)  # inches — moderate size
    taper_rate = rng.uniform(0.1, 0.3)    # inches per foot
    length = rng.uniform(8, 14)           # feet
    diameter_small = max(diameter_large - taper_rate * length, 6.0)
    taper_rate = (diameter_large - diameter_small) / length

    n_defects = rng.poisson(4)  # higher defect density
    defects = _random_defects(rng, diameter_large, length, n_defects)

    log = Log(
        diameter_large=diameter_large,
        diameter_small=diameter_small,
        length=length,
        taper_rate=taper_rate,
        defects=defects,
    )
    log.board_candidates = _enumerate_board_candidates(log)
    return log


def generate_batch(n_logs=50, base_seed=42):
    """Generate a batch of logs for benchmarking."""
    return [generate_log(seed=base_seed + i) for i in range(n_logs)]
