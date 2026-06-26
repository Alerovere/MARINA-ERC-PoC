# =============================================================================
# scripts/profile.py
# -----------------------------------------------------------------------------
# Load, validate and plot a 1D cross-shore beach profile.
#
# Expected input file (CSV or whitespace-delimited TXT):
#   • Two columns: X [m]  and  Z [m]
#   • X : cross-shore distance, increasing SHOREWARD (0 = offshore boundary)
#   • Z : elevation in metres relative to MSL, NEGATIVE below water
#         (standard surveying convention — positive up)
#   • Header row is optional; any line starting with # is ignored,
#     and any row whose first token is not a number is skipped automatically
#
# Example file content:
#   # X[m]  Z[m]
#   0       -10.0
#   100     -8.5
#   ...
#   800      3.2
# =============================================================================

import numpy as np
import matplotlib.pyplot as plt
from google.colab import files


def upload_profile():
    """
    Open the Colab file uploader, parse the uploaded file,
    and return raw (x, z) arrays.

    Returns
    -------
    x        : ndarray  cross-shore coordinates [m], monotonically increasing
    z        : ndarray  bed elevation [m MSL], positive up
    filename : str
    """
    print("Please upload your profile file (CSV or TXT, two columns: X  Z) ...")
    uploaded = files.upload()

    if not uploaded:
        raise RuntimeError("No file uploaded.")

    filename = list(uploaded.keys())[0]
    raw = uploaded[filename].decode("utf-8")

    x_list, z_list = [], []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.replace(",", " ").split()
        if len(parts) < 2:
            continue
        try:
            x_list.append(float(parts[0]))
            z_list.append(float(parts[1]))
        except ValueError:
            # Skip header rows whose first token is not a number (e.g. "X,Z")
            continue

    if len(x_list) < 2:
        raise ValueError(
            "Could not parse at least 2 data rows from the file.\n"
            "Make sure the file has two numeric columns (X and Z)."
        )

    x = np.array(x_list, dtype=float)
    z = np.array(z_list, dtype=float)
    print(f"  Loaded '{filename}': {len(x)} points")
    return x, z, filename


def validate_profile(x, z):
    """
    Check the profile for common problems and raise informative errors.
    """
    if len(x) < 2:
        raise ValueError("Profile must have at least 2 points.")

    if np.any(~np.isfinite(x)) or np.any(~np.isfinite(z)):
        raise ValueError("Profile contains NaN or Inf values.")

    dx = np.diff(x)
    if np.any(dx <= 0):
        bad = np.where(dx <= 0)[0]
        raise ValueError(
            f"X coordinates must be strictly increasing shoreward.\n"
            f"Non-increasing step found at index {bad[0]}: "
            f"x[{bad[0]}]={x[bad[0]]:.2f}, x[{bad[0]+1}]={x[bad[0]+1]:.2f}"
        )

    if z[0] >= 0:
        raise ValueError(
            f"The offshore boundary (x[0]={x[0]:.2f} m) has z={z[0]:.2f} m >= 0.\n"
            "The profile must start in water (z < 0 at the offshore end)."
        )

    if np.all(z < 0):
        raise ValueError(
            "All Z values are negative — no dry land found.\n"
            "The profile must include a beach or dune face above MSL (z > 0)."
        )

    if (x[-1] - x[0]) < 10:
        raise ValueError(
            f"Profile is only {x[-1]-x[0]:.1f} m long — suspiciously short.\n"
            "Check that X is in metres."
        )

    print("  Profile validation passed.")
    _print_profile_summary(x, z)


def _print_profile_summary(x, z):
    shoreline_x = _find_shoreline(x, z)
    print(f"\n  --- Profile summary ---")
    print(f"  Total cross-shore extent : {x[-1] - x[0]:.1f} m")
    print(f"  Offshore depth (x[0])    : {-z[0]:.2f} m")
    print(f"  Max elevation            : {z.max():.2f} m  (dune/berm crest)")
    print(f"  Approx. shoreline at     : x ≈ {shoreline_x:.1f} m")
    print(f"  Number of raw points     : {len(x)}")
    print()


def _find_shoreline(x, z):
    """Linear interpolation to find where z crosses 0 (MSL shoreline)."""
    for i in range(len(z) - 1):
        if z[i] <= 0 <= z[i + 1] or z[i] >= 0 >= z[i + 1]:
            frac = -z[i] / (z[i + 1] - z[i])
            return x[i] + frac * (x[i + 1] - x[i])
    return x[np.argmin(np.abs(z))]


def plot_profile(x, z, output_dir=None):
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.fill_between(x, z, z.min() - 0.5,
                    where=(z <= 0), color="steelblue", alpha=0.35, label="subaqueous")
    ax.fill_between(x, z, 0,
                    where=(z > 0), color="sandybrown", alpha=0.55, label="subaerial")
    ax.plot(x, z, "k-", lw=1.8, label="bed level")
    ax.axhline(0, color="royalblue", ls="--", lw=1.0, label="MSL (z = 0)")
    ax.set_xlabel("Cross-shore distance x [m]  (0 = offshore boundary)", fontsize=11)
    ax.set_ylabel("Elevation z [m MSL]", fontsize=11)
    ax.set_title("Uploaded Beach Profile", fontsize=12)
    ax.legend(fontsize=9, loc="upper left")
    ax.grid(True, alpha=0.25)
    plt.tight_layout()

    if output_dir:
        import os
        path = os.path.join(output_dir, "profile.png")
        plt.savefig(path, dpi=150)
        print(f"  Profile plot saved → {path}")

    plt.show()


def load_and_check_profile(output_dir=None):
    """
    High-level entry point called from the Colab notebook.
    Uploads, validates, and plots the profile.

    Returns
    -------
    x : ndarray
    z : ndarray
    """
    x, z, fname = upload_profile()
    validate_profile(x, z)
    plot_profile(x, z, output_dir=output_dir)
    return x, z
