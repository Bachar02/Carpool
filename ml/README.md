# ml: route consumption model (offline)

Reproduces `backend/data/models/route-model-v1.json` (ADR-0011) from the public Vehicle Energy
Dataset. Separate project and lock file; the backend never imports it.
Method: [../docs/ml/methodology.md](../docs/ml/methodology.md). Results:
[../docs/ml/evaluation-report.md](../docs/ml/evaluation-report.md).

## Reproduce

Needs `uv`, git, about 4 GB of free disk, and several GB of RAM. Raw data is never committed.
Treat the download as untrusted: use new empty directories outside the repository, run Python
with `-I`, and run nothing from them. PowerShell, from `ml/`:

```powershell
$d = "$env:TEMP\ved"                       # must not exist yet
git clone --depth 1 https://github.com/gsoh/VED.git "$d\raw"
git -C "$d\raw" rev-parse HEAD             # 6baa4963782d515a67d32a5490bd5d11f5d9bf0d
Get-FileHash "$d\raw\Data\*" -Algorithm SHA256   # compare with the table below
uv sync
New-Item -ItemType Directory "$d\csv" | Out-Null
uv run python -I -m py7zr x "$d\raw\Data\VED_DynamicData_Part1.7z" "$d\csv"
uv run python -I -m py7zr x "$d\raw\Data\VED_DynamicData_Part2.7z" "$d\csv"
uv run python -I -m vedml.extract --csv-dir "$d\csv" --static-ice "$d\raw\Data\VED_Static_Data_ICE&HEV.xlsx" --work-dir "$d\work"
uv run python -I -m vedml.evaluate --work-dir "$d\work" --artifact ..\backend\data\models\route-model-v1.json --retrieved-on 2026-12-04
```

`extract` writes `trips.csv` (no coordinates) and `input_checksums.json`; `evaluate` writes
`results.json` (every number in the report) and the artifact. Seeds are fixed; another platform or
library version may change the last digits. Pass the date of your own download to
`--retrieved-on`.

## Input checksums (SHA-256, downloaded 2026-12-04)

| File | SHA-256 |
|---|---|
| `VED_DynamicData_Part1.7z` | `44d53754fd39e196171ec09f123604375d0248d5c06a97d6695ef0e22a948c61` |
| `VED_DynamicData_Part2.7z` | `a235c894e619a9e06b6c28c6e68593e26f4b168265cd2c45a0f3a43e646bc701` |
| `VED_Static_Data_ICE&HEV.xlsx` | `addb23d937ef7d943620755f478cc5a24316a7d61dee232ffbfd9b6e50986dae` |
| `VED_Static_Data_PHEV&EV.xlsx` (not used) | `e0f2b4d7a360074c17fd00068d8d8bf898f0e650f0cdda43c7e10883f6bf9340` |
| `LICENSE` (Apache-2.0) | `7ee1e8ec831799e58ef5fed33550cf7dba5274edd3693d261c0860f28700e704` |

## Checks

```
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Tests use synthetic inputs only.
