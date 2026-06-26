# =============================================================================
# scripts/sediment.py
# -----------------------------------------------------------------------------
# Translate a user-supplied median grain size (D50) into XBeach parameters
# for bed friction and morphodynamics.
#
# References:
#   Van Rijn (1993) fall velocity
#   Strickler (1923) Manning-from-grain relationship
#   XBeach manual: https://xbeach.readthedocs.io/en/latest/input_parameters.html
# =============================================================================

import numpy as np

G     = 9.81
RHO_W = 1025.0
RHO_S = 2650.0
NU    = 1.004e-6


def get_sediment_params(D50_mm, morphology_on=True):
    """
    Derive XBeach sediment/friction parameters from D50.

    Parameters
    ----------
    D50_mm       : float  median grain diameter [mm]
    morphology_on: bool   True → full morphodynamics; False → friction only

    Returns
    -------
    sed_params : dict  keys map directly to XBeach params.txt keywords
    """
    if D50_mm <= 0:
        raise ValueError(f"D50 must be positive, got {D50_mm} mm.")
    if D50_mm > 100:
        raise ValueError(f"D50 = {D50_mm} mm looks wrong — check units (must be mm).")

    D50_m = D50_mm * 1e-3
    D90_m = 1.6 * D50_m          # estimated from log-normal distribution (sigma_g=1.5)
    n     = (D90_m ** (1/6)) / 26.0   # Strickler (1923)
    ws    = _fall_velocity(D50_m)
    label = _classify(D50_mm)
    form  = "vanthiel_vanrijn" if D50_mm < 2.0 else "vanrijn1993"

    print(f"\n  --- Sediment parameters (D50 = {D50_mm} mm) ---")
    print(f"  Sediment class  : {label}")
    print(f"  D90 (estimated) : {D90_m*1000:.3f} mm")
    print(f"  Fall velocity   : {ws:.4f} m/s")
    print(f"  Manning n       : {n:.5f} m⁻¹/³s  (Strickler)")
    print(f"  Transport form  : {form}")
    print(f"  Morphology      : {'ON' if morphology_on else 'OFF (friction only)'}")

    sed_params = {
        "bedfriction" : "manning",
        "bedfriccoef" : round(n, 5),
        "D50"         : round(D50_m, 6),
        "D90"         : round(D90_m, 6),
        "rhos"        : RHO_S,
        "rho"         : RHO_W,
        "por"         : 0.4,
        "form"        : form,
        "morphology"  : 1 if morphology_on else 0,
    }

    print("\n  Corresponding params.txt entries:")
    print("  " + "-"*38)
    for k, v in sed_params.items():
        print(f"  {k:<16} = {v}")
    print("  " + "-"*38)

    return sed_params


def _fall_velocity(D50_m):
    """Van Rijn (1993) fall velocity [m/s]."""
    s     = RHO_S / RHO_W - 1.0
    D_star = D50_m * ((s * G) / NU**2) ** (1/3)
    if D50_m <= 1e-4:
        return (s * G * D50_m**2) / (18.0 * NU)
    elif D50_m <= 1e-3:
        return (10.0 * NU / D50_m) * (np.sqrt(1.0 + 0.01 * D_star**3) - 1.0)
    else:
        return 1.1 * np.sqrt(s * G * D50_m)


def _classify(D50_mm):
    if D50_mm < 0.063: return "silt"
    if D50_mm < 0.25:  return "fine sand"
    if D50_mm < 0.5:   return "medium sand"
    if D50_mm < 1.0:   return "coarse sand"
    if D50_mm < 2.0:   return "very coarse sand"
    if D50_mm < 16.0:  return "gravel"
    return "cobble"
