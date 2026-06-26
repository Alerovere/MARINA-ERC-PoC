# =============================================================================
# scripts/grid.py
# -----------------------------------------------------------------------------
# Interpolate the user profile onto a uniform XBeach cross-shore grid and
# write the two files XBeach needs for a 1D run:
#
#   x.grd    — cross-shore coordinates [m], one row
#   bed.dep  — bathymetry [m], positive DOWN (XBeach default: posdwn = 1)
#
# XBeach grid conventions (1D):
#   • x[0]  = OFFSHORE boundary (where waves enter)
#   • x[-1] = LANDWARD boundary (beach / dune crest)
#   • nx    = number of grid INTERVALS = len(x) - 1
#   • ny    = 0  → strictly 1D
#   • bed.dep positive downward:
#       depth below MSL → positive  (e.g. 10 m water = +10)
#       elevation above MSL → negative (e.g. 3 m dune = -3)
# =============================================================================

import os
import numpy as np
import matplotlib.pyplot as plt


def build_grid(x_profile, z_profile, dx, output_dir):
    """
    Build a uniform XBeach grid by interpolating the raw profile.

    Parameters
    ----------
    x_profile  : ndarray  raw cross-shore coordinates [m]
    z_profile  : ndarray  raw bed elevation [m MSL, positive up]
    dx         : float    uniform grid spacing [m]
    output_dir : str      directory where x.grd and bed.dep are written

    Returns
    -------
    x_grid : ndarray  uniform grid x-coordinates [m]
    z_grid : ndarray  interpolated bed elevation [m MSL, positive up]
    nx     : int      number of grid intervals (len(x_grid) - 1)
    """
    _validate_inputs(dx, x_profile)

    x_grid = np.arange(x_profile[0], x_profile[-1] + dx * 0.01, dx)
    z_grid = np.interp(x_grid, x_profile, z_profile)
    nx     = len(x_grid) - 1

    h_max   = max(-z_grid.min(), 0.1)
    c_max   = np.sqrt(9.81 * h_max)
    dt_cfl  = 0.7 * dx / c_max

    print(f"\n  --- Grid summary ---")
    print(f"  dx              : {dx:.2f} m")
    print(f"  Grid nodes      : {len(x_grid)}  (nx = {nx} intervals)")
    print(f"  x range         : {x_grid[0]:.2f} – {x_grid[-1]:.2f} m")
    print(f"  z range         : {z_grid.min():.2f} – {z_grid.max():.2f} m (MSL, +up)")
    print(f"  CFL dt estimate : {dt_cfl:.3f} s  (h_max={h_max:.1f} m, CFL=0.7)")

    _write_grid_files(x_grid, z_grid, output_dir)
    plot_grid(x_grid, z_grid, dx, output_dir)

    return x_grid, z_grid, nx


def _write_grid_files(x_grid, z_grid, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    x_path = os.path.join(output_dir, "x.grd")
    np.savetxt(x_path, x_grid.reshape(1, -1), fmt="%.4f")
    print(f"\n  [OK] x.grd   written → {x_path}")

    z_down   = -z_grid          # convert positive-up to positive-down
    dep_path = os.path.join(output_dir, "bed.dep")
    np.savetxt(dep_path, z_down.reshape(1, -1), fmt="%.4f")
    print(f"  [OK] bed.dep written → {dep_path}")
    print(f"       (positive-down range: {z_down.min():.2f} to {z_down.max():.2f} m)")


def _validate_inputs(dx, x_profile):
    profile_length = x_profile[-1] - x_profile[0]
    if dx <= 0:
        raise ValueError(f"dx must be positive, got {dx}.")
    if dx > profile_length / 10:
        raise ValueError(
            f"dx = {dx} m is too coarse for a {profile_length:.1f} m profile.\n"
            f"Use dx ≤ {profile_length / 10:.1f} m to have at least 10 grid cells."
        )
    print(f"  Note: for non-hydrostatic mode, dx ≤ L_wave/10 is recommended.")
    print(f"        For Tp=10 s in h=10 m: L ≈ 99 m → dx ≤ ~10 m")


def plot_grid(x_grid, z_grid, dx, output_dir=None):
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.fill_between(x_grid, z_grid, z_grid.min() - 0.5,
                    where=(z_grid <= 0), color="steelblue", alpha=0.30)
    ax.fill_between(x_grid, z_grid, 0,
                    where=(z_grid > 0), color="sandybrown", alpha=0.45)
    ax.plot(x_grid, z_grid, "k-", lw=1.5, label="interpolated bed")
    ax.vlines(x_grid, z_grid - 0.05, z_grid + 0.05,
              color="gray", lw=0.4, alpha=0.5, label=f"grid nodes (dx={dx} m)")
    ax.axhline(0, color="royalblue", ls="--", lw=0.9, label="MSL")
    ax.set_xlabel("Cross-shore distance x [m]", fontsize=11)
    ax.set_ylabel("Elevation z [m MSL]", fontsize=11)
    ax.set_title(f"XBeach Grid  (uniform dx = {dx} m,  nx = {len(x_grid)-1})", fontsize=12)
    ax.legend(fontsize=9, loc="upper left")
    ax.grid(True, alpha=0.22)
    plt.tight_layout()

    if output_dir:
        path = os.path.join(output_dir, "grid.png")
        plt.savefig(path, dpi=150)
        print(f"  Grid plot saved → {path}")

    plt.show()
