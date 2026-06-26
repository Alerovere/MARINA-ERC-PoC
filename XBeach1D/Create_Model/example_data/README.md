# example_data/

Example input files for the XBeach 1D non-hydrostatic setup notebook.

---

## Beach profiles

| File | Beach type | Offshore depth | Length | Crest |
|------|-----------|----------------|--------|-------|
| `profile_sandy_beach.csv` | Dissipative, medium sand | 8 m | 800 m | 4.0 m |
| `profile_reflective_beach.csv` | Reflective, coarse sand | 10 m | 450 m | 4.1 m |

**Format:** two-column CSV  
```
# X[m], Z[m]
0,   -8.00
100, -7.50
...
```
- `X` : cross-shore distance [m], **0 = offshore boundary**, increasing shoreward  
- `Z` : bed elevation [m MSL], **negative below water**, positive above  
- Lines starting with `#` are ignored  
- Plain text column headers (without `#`) are also handled automatically

---

## Tide / water-level files

Real tide data comes with **datetime timestamps**, not seconds.  
The `tide_bc.py` script handles the conversion automatically — you just supply:
1. The tide file (any format, see below)
2. `SIM_START` — the datetime when your simulation begins (= t = 0 in XBeach)
3. `TSTOP` — your simulation duration in seconds

The script clips the record to your simulation window, converts timestamps to
seconds-from-start, checks full coverage, and writes `tide.txt`.

### Accepted datetime formats

pandas `to_datetime()` is used internally, so virtually any format works:

| Style | Example |
|-------|---------|
| ISO 8601 | `2024-01-15 06:30:00` |
| European | `15/01/2024 06:30` |
| US | `01/15/2024 06:30` |
| Date + time in **separate columns** | `2024-01-15, 06:30:00` |

### Example files

| File | Format | Scenario | Duration |
|------|--------|----------|----------|
| `tide_constant_ISO.csv` | ISO datetime, 1 col | Still water (MSL) | 24 h |
| `tide_M2_surge_EU_format.csv` | European, 1 col | M2 tide + storm surge | 24 h |
| `tide_storm_surge_2col_datetime.csv` | Date + time, 2 cols | Pure storm surge | 24 h |

### Important rules for tide files
- The record must **start at or before** `SIM_START`
- The record must **end at or after** `SIM_START + TSTOP`
- If the record doesn't fully cover the simulation window, an error is raised
- Timestamps must be in **ascending order**

---

## Suggested test combinations

| Goal | Profile | Tide file | SIM_START | D50 [mm] | Hm0 [m] |
|------|---------|-----------|-----------|----------|---------|
| Quick hydro test | `profile_sandy_beach.csv` | `tide_constant_ISO.csv` | `2024-01-15 00:00` | 0.30 | 1.5 |
| Storm on sandy beach | `profile_sandy_beach.csv` | `tide_M2_surge_EU_format.csv` | `2024-01-15 12:00` | 0.30 | 2.5 |
| Storm surge runup | `profile_reflective_beach.csv` | `tide_storm_surge_2col_datetime.csv` | `2024-01-15 00:00` | 1.50 | 1.5 |
