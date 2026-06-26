# =============================================================================
# scripts/wave_bc.py
# -----------------------------------------------------------------------------
# Write the offshore wave boundary condition file for XBeach non-hydrostatic.
#
# Format: instat = jons_table
#   One row per sea state:
#     Hm0 [m]  Tp [s]  dir [°]  ms [-]  gamma [-]  duration [s]
#
# Notes:
#   • front = nonh_1d must be set in params.txt
#   • swave = 0 must be set (wave action balance off in nonh mode)
#   • dir = 270° means waves approach from the west (shore-normal default)
# =============================================================================

import os
import numpy as np
import matplotlib.pyplot as plt


def write_wave_bc(sea_states, output_dir):
    """
    Validate sea states and write JONSWAP.txt.

    Parameters
    ----------
    sea_states : list of dicts, each with keys:
        Hm0      : float  significant wave height [m]
        Tp       : float  peak period [s]
        duration : float  duration of this sea state [s]
        dir      : float  wave direction [° nautical]  (default 270)
        ms       : float  directional spreading exponent (default 10)
        gamma    : float  JONSWAP peak enhancement factor (default 3.3)

    output_dir : str

    Returns
    -------
    path : str  full path to JONSWAP.txt
    """
    _validate(sea_states)
    path = _write(sea_states, output_dir)
    _print_summary(sea_states)
    plot_wave_bc(sea_states, output_dir)
    return path


def _validate(sea_states):
    if not sea_states:
        raise ValueError("sea_states list is empty.")
    for i, ss in enumerate(sea_states):
        for key in ("Hm0", "Tp", "duration"):
            if ss.get(key) is None:
                raise ValueError(f"Sea state {i}: missing required key '{key}'.")
            if ss[key] <= 0:
                raise ValueError(f"Sea state {i}: '{key}' must be positive.")
        L0 = 9.81 * ss["Tp"]**2 / (2 * np.pi)
        if ss["Hm0"] / L0 > 0.06:
            print(f"  WARNING sea state {i}: deep-water steepness "
                  f"Hm0/L0 = {ss['Hm0']/L0:.3f} > 0.06 — may be unrealistically steep.")


def _write(sea_states, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, "JONSWAP.txt")
    lines = [
        "! XBeach JONSWAP wave boundary conditions (jons_table format)",
        "! Hm0[m]  Tp[s]  dir[deg]  ms[-]  gamma[-]  duration[s]",
    ]
    for ss in sea_states:
        lines.append(
            f"{ss['Hm0']:.4f}  {ss['Tp']:.4f}  {ss.get('dir',270):.2f}  "
            f"{ss.get('ms',10):.2f}  {ss.get('gamma',3.3):.3f}  {ss['duration']:.2f}"
        )
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\n  [OK] JONSWAP.txt written → {path}")
    return path


def _print_summary(sea_states):
    total = sum(ss["duration"] for ss in sea_states)
    print(f"\n  --- Wave BC summary ---")
    print(f"  Sea states     : {len(sea_states)}")
    print(f"  Total duration : {total:.0f} s  ({total/3600:.2f} h)")
    print(f"\n  {'#':>3}  {'Hm0':>6}  {'Tp':>6}  {'dir':>5}  {'gamma':>6}  {'dur':>8}")
    print(f"  {'':->3}  {'[m]':>6}  {'[s]':>6}  {'[°]':>5}  {'[-]':>6}  {'[s]':>8}")
    for i, ss in enumerate(sea_states):
        print(f"  {i+1:>3}  {ss['Hm0']:>6.3f}  {ss['Tp']:>6.2f}  "
              f"{ss.get('dir',270):>5.1f}  {ss.get('gamma',3.3):>6.2f}  "
              f"{ss['duration']:>8.0f}")


def plot_wave_bc(sea_states, output_dir=None):
    durs = [ss["duration"] / 3600 for ss in sea_states]
    hm0s = [ss["Hm0"] for ss in sea_states]
    tps  = [ss["Tp"]  for ss in sea_states]
    cum  = np.cumsum([0] + durs)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 5), sharex=True)
    ax1.bar(cum[:-1], hm0s, width=durs, align="edge",
            color="steelblue", alpha=0.75, edgecolor="k", lw=0.6)
    ax1.set_ylabel("Hm0 [m]", fontsize=10)
    ax1.set_title("Wave boundary conditions", fontsize=11)
    ax1.grid(True, axis="y", alpha=0.3)
    ax2.bar(cum[:-1], tps, width=durs, align="edge",
            color="darkorange", alpha=0.70, edgecolor="k", lw=0.6)
    ax2.set_ylabel("Tp [s]", fontsize=10)
    ax2.set_xlabel("Simulation time [h]", fontsize=10)
    ax2.grid(True, axis="y", alpha=0.3)
    plt.tight_layout()

    if output_dir:
        path = os.path.join(output_dir, "wave_bc.png")
        plt.savefig(path, dpi=150)
        print(f"  Wave BC plot saved → {path}")

    plt.show()
