# =============================================================================
# scripts/tide_bc.py
# -----------------------------------------------------------------------------
# Load a real-world tide record (datetime + water level), clip it to the
# simulation window, convert to seconds-from-start, and write tide.txt.
#
# XBeach tide file format (tide.txt):
#   Two-column ASCII:  time[s]   zeta[m]
#   • time  : seconds elapsed since simulation start (NOT clock time)
#   • zeta  : water surface elevation above MSL [m], positive up
#   • Must start at t = 0
#   • Must cover the full simulation duration (t_end >= tstop)
#
# Accepted input formats (auto-detected via pandas):
#   Single datetime column  + water level column
#   Two columns (date + time, separate) + water level column
#
# Example input files:
#
#   Format A — ISO datetime, one column:
#     2024-01-15 00:00:00, 0.32
#     2024-01-15 00:30:00, 0.61
#
#   Format B — date and time split across two columns:
#     2024-01-15, 00:00:00, 0.32
#     2024-01-15, 00:30:00, 0.61
#
#   Format C — European date style:
#     15/01/2024 00:00,  0.32
#     15/01/2024 00:30,  0.61
#
#   Any format pandas.to_datetime() can parse is accepted.
#   Lines starting with # are treated as comments and skipped.
# =============================================================================

import os
import io
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from google.colab import files


# ---------------------------------------------------------------------------
# Public entry points
# ---------------------------------------------------------------------------

def upload_and_process_tide(sim_start, tstop, output_dir):
    """
    Upload a tide file via Colab, process it, and write tide.txt.

    Parameters
    ----------
    sim_start  : str or datetime-like
        Start datetime of the simulation, e.g. "2024-01-15 06:00:00"
        This is t=0 in XBeach time.
    tstop      : float
        Simulation duration [s]. The tide record must cover at least
        sim_start to sim_start + tstop.
    output_dir : str

    Returns
    -------
    path : str  path to tide.txt
    """
    print("Please upload your tide file ...")
    print("Accepted: CSV or TXT with datetime + water level columns.")
    print("Any date/time format is accepted (ISO, DD/MM/YYYY, etc.)\n")

    uploaded = files.upload()
    if not uploaded:
        raise RuntimeError("No file uploaded.")

    filename = list(uploaded.keys())[0]
    raw      = uploaded[filename].decode("utf-8")
    print(f"  Loaded '{filename}'")

    time_s, zeta = _parse_tide_file(raw, sim_start, tstop)
    path = _write_tide_file(time_s, zeta, output_dir)
    _print_summary(sim_start, tstop, time_s, zeta)
    plot_tide_bc(time_s, zeta, sim_start, tstop, output_dir)
    return path


def write_constant_tide(tstop, output_dir, zeta0=0.0):
    """
    Write a constant water level (no tide).
    Useful for still-water tests or when tide is not relevant.

    Parameters
    ----------
    tstop      : float  simulation duration [s]
    output_dir : str
    zeta0      : float  constant water level [m MSL]

    Returns
    -------
    path : str
    """
    time_s = np.array([0.0, tstop])
    zeta   = np.array([zeta0, zeta0])
    path   = _write_tide_file(time_s, zeta, output_dir)
    print(f"\n  [OK] Constant tide written: zeta = {zeta0:.3f} m MSL")
    return path


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def _parse_tide_file(raw_text, sim_start, tstop):
    """
    Parse the uploaded tide file into a time-in-seconds array and
    a water-level array, clipped to the simulation window.

    Strategy
    --------
    1. Strip comment lines (starting with #)
    2. Try to auto-detect whether the datetime is in 1 or 2 columns
    3. Parse with pandas (handles virtually any datetime format)
    4. Convert datetime → seconds since sim_start
    5. Validate coverage and clip
    """
    sim_start = pd.to_datetime(sim_start)
    sim_end   = sim_start + pd.Timedelta(seconds=tstop)

    # Remove comment lines
    clean_lines = [ln for ln in raw_text.splitlines()
                   if ln.strip() and not ln.strip().startswith("#")]
    clean_text  = "\n".join(clean_lines)

    df = _try_parse(clean_text)

    # Convert datetime column to seconds from sim_start
    time_s = (df["datetime"] - sim_start).dt.total_seconds().values
    zeta   = df["zeta"].values

    # Check ordering
    if np.any(np.diff(time_s) <= 0):
        raise ValueError(
            "Tide timestamps are not strictly increasing after parsing.\n"
            "Check for duplicate or out-of-order rows."
        )

    # Coverage check — BEFORE clipping
    record_start = df["datetime"].iloc[0]
    record_end   = df["datetime"].iloc[-1]

    if record_start > sim_start:
        raise ValueError(
            f"Tide record starts at {record_start} but simulation starts at {sim_start}.\n"
            f"The tide file must cover from {sim_start} (or earlier) to {sim_end}.\n"
            f"Please provide a longer tide record."
        )

    if record_end < sim_end:
        raise ValueError(
            f"Tide record ends at {record_end} but simulation ends at {sim_end}.\n"
            f"The tide file must cover until at least {sim_end}.\n"
            f"Please provide a longer tide record."
        )

    # Clip to [sim_start - small_buffer, sim_end + small_buffer] and re-zero time
    mask   = (time_s >= time_s[0]) & (time_s <= (tstop + 1))
    # Clip: keep only rows within the simulation window
    # (add 1 s tolerance at the end so the endpoint row is always included)
    mask   = (df["datetime"] >= sim_start) & (df["datetime"] <= sim_end)

    # Always include the first point before or at sim_start for interpolation
    # and the last point at or after sim_end
    before = df[df["datetime"] <= sim_start].index
    after  = df[df["datetime"] >= sim_end].index

    idx_start = before[-1] if len(before) else df.index[0]
    idx_end   = after[0]  if len(after)  else df.index[-1]

    df_clip   = df.loc[idx_start:idx_end].copy()
    time_clip = (df_clip["datetime"] - sim_start).dt.total_seconds().values
    zeta_clip = df_clip["zeta"].values

    # Interpolate exactly to t=0 and t=tstop if needed
    if time_clip[0] < 0:
        zeta0_interp = float(np.interp(0.0, time_clip, zeta_clip))
        time_clip    = np.concatenate([[0.0], time_clip[time_clip > 0]])
        zeta_clip    = np.concatenate([[zeta0_interp],
                                       zeta_clip[len(zeta_clip)-len(time_clip)+1:]])

    if time_clip[-1] > tstop:
        zeta_end  = float(np.interp(tstop, time_clip, zeta_clip))
        keep      = time_clip <= tstop
        time_clip = np.concatenate([time_clip[keep], [tstop]])
        zeta_clip = np.concatenate([zeta_clip[keep], [zeta_end]])

    print(f"  Parsed {len(df)} rows, clipped to {len(time_clip)} rows "
          f"covering 0 – {time_clip[-1]:.0f} s")

    return time_clip, zeta_clip


def _try_parse(text):
    """
    Try multiple strategies to parse the tide text into a
    DataFrame with columns ['datetime', 'zeta'].
    """
    buf = io.StringIO(text)

    # Peek at the first data line to count columns
    first_line = text.strip().splitlines()[0]
    # Normalise delimiter: replace commas with spaces, then count tokens
    n_tokens = len(first_line.replace(",", " ").split())

    # Strategy 1: 2 columns → (datetime, zeta)
    if n_tokens == 2:
        return _parse_2col(text)

    # Strategy 2: 3 columns → (date, time, zeta)
    if n_tokens == 3:
        return _parse_3col(text)

    # Strategy 3: more columns — try to parse first as datetime, last as zeta
    return _parse_flexible(text, n_tokens)


def _parse_2col(text):
    """datetime in col 0, zeta in col 1."""
    rows = []
    for line in text.splitlines():
        parts = _split(line)
        if len(parts) < 2:
            continue
        try:
            dt   = pd.to_datetime(parts[0])
            zeta = float(parts[-1])
            rows.append({"datetime": dt, "zeta": zeta})
        except Exception:
            continue
    if not rows:
        raise ValueError("Could not parse any rows as (datetime, zeta).")
    return pd.DataFrame(rows)


def _parse_3col(text):
    """date in col 0, time in col 1, zeta in col 2."""
    rows = []
    for line in text.splitlines():
        parts = _split(line)
        if len(parts) < 3:
            continue
        try:
            dt   = pd.to_datetime(f"{parts[0]} {parts[1]}", dayfirst=True)
            zeta = float(parts[2])
            rows.append({"datetime": dt, "zeta": zeta})
        except Exception:
            continue
    if not rows:
        # Fallback: try treating col0 as full datetime, col1 as zeta
        return _parse_2col(text)
    return pd.DataFrame(rows)


def _parse_flexible(text, n_tokens):
    """For files with >3 columns — try col0 as datetime, last col as zeta."""
    rows = []
    for line in text.splitlines():
        parts = _split(line)
        if len(parts) < 2:
            continue
        try:
            dt   = pd.to_datetime(parts[0])
            zeta = float(parts[-1])
            rows.append({"datetime": dt, "zeta": zeta})
        except Exception:
            continue
    if not rows:
        raise ValueError(
            f"Could not automatically parse the tide file ({n_tokens} columns detected).\n"
            "Expected formats:\n"
            "  2 cols: datetime, zeta\n"
            "  3 cols: date, time, zeta\n"
            "Please check your file and ensure the first column(s) contain "
            "the date/time and the last column contains the water level."
        )
    return pd.DataFrame(rows)


def _split(line):
    """Split a line on commas or whitespace, returning stripped tokens."""
    return [t.strip() for t in line.replace(",", " ").split() if t.strip()]


# ---------------------------------------------------------------------------
# File writer
# ---------------------------------------------------------------------------

def _write_tide_file(time_s, zeta, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    path = os.path.join(output_dir, "tide.txt")
    data = np.column_stack([time_s, zeta])
    header = (
        "XBeach tide boundary condition\n"
        "time[s]  zeta[m MSL]"
    )
    np.savetxt(path, data, fmt="%.4f", header=header)
    print(f"\n  [OK] tide.txt written → {path}  ({len(time_s)} rows)")
    return path


# ---------------------------------------------------------------------------
# Summary and plot
# ---------------------------------------------------------------------------

def _print_summary(sim_start, tstop, time_s, zeta):
    sim_end = pd.to_datetime(sim_start) + pd.Timedelta(seconds=tstop)
    print(f"\n  --- Tide BC summary ---")
    print(f"  Simulation start : {pd.to_datetime(sim_start)}")
    print(f"  Simulation end   : {sim_end}  (tstop = {tstop:.0f} s)")
    print(f"  zeta range       : {zeta.min():.3f} – {zeta.max():.3f} m MSL")
    print(f"  Output rows      : {len(time_s)}")


def plot_tide_bc(time_s, zeta, sim_start=None, tstop=None, output_dir=None):
    fig, ax = plt.subplots(figsize=(10, 3))
    ax.plot(time_s / 3600, zeta, color="royalblue", lw=1.5, label="water level")
    ax.fill_between(time_s / 3600, zeta, 0,
                    where=(zeta >= 0), color="steelblue", alpha=0.20)
    ax.fill_between(time_s / 3600, zeta, 0,
                    where=(zeta < 0), color="orange", alpha=0.20)
    ax.axhline(0, color="k", lw=0.7, ls="--", label="MSL")
    if tstop:
        ax.axvline(tstop / 3600, color="red", lw=1.0, ls=":",
                   label=f"tstop = {tstop/3600:.2f} h")
    ax.set_xlabel("Simulation time [h]", fontsize=10)
    ax.set_ylabel("Water level ζ [m MSL]", fontsize=10)
    title = "Water-level boundary condition (tide.txt)"
    if sim_start:
        title += f"\n(t=0 → {pd.to_datetime(sim_start)})"
    ax.set_title(title, fontsize=11)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()

    if output_dir:
        path = os.path.join(output_dir, "tide_bc.png")
        plt.savefig(path, dpi=150)
        print(f"  Tide plot saved → {path}")

    plt.show()
