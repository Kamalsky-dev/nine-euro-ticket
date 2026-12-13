"""Parse the authors' archived esttab tables (tables/*.tex) into reproduction targets.

Each target is one reported coefficient: table, column (esttab storage order), term,
coefficient and standard error (4 decimals, as printed) and the observation count.
"""
from __future__ import annotations

import re

import pandas as pd

from . import PACKAGE

TABLES = [
    "main_day_absolute", "main_day", "Berlin_air", "traffic_berlin", "statidinter",
    "clusterstation", "clusterstationyear", "heterogeneity", "heterogeneity_inter",
    "main_pollutant", "dropobs",
]
NUMBER = re.compile(r"-?\d+\.\d+")


def _cells(line: str) -> list[str]:
    """Split a LaTeX table row into cells, dropping the row label and the trailing \\\\."""
    body = line.split("\\\\")[0]
    return [c.strip() for c in body.split("&")[1:]]


def _term(label: str) -> str:
    label = label.strip().replace("\\_", "_")
    return "inter" if label == "Interaction" else label


def parse_table(name: str) -> pd.DataFrame:
    lines = (PACKAGE / "tables" / f"{name}.tex").read_text(encoding="latin1").splitlines()
    nobs = next(_cells(l) for l in lines if l.startswith(("Observations", "N Obs.")))
    nobs = [int(x) for x in nobs]
    rows = []
    for i, line in enumerate(lines):
        label = line.split("&")[0]
        if not (label.startswith("Interaction") or label.startswith("interhetero")):
            continue
        coefs, ses = _cells(line), _cells(lines[i + 1])
        for col, (c, s) in enumerate(zip(coefs, ses), start=1):
            if not c:
                continue
            rows.append(dict(
                table=name, column=col, term=_term(label),
                coef=float(NUMBER.search(c).group()), se=float(NUMBER.search(s).group()),
                nobs=nobs[col - 1],
            ))
    return pd.DataFrame(rows)


def load_targets() -> pd.DataFrame:
    return pd.concat([parse_table(t) for t in TABLES], ignore_index=True)


if __name__ == "__main__":
    t = load_targets()
    print(t.to_string())
    print(len(t), "coefficients in", t.groupby(["table", "column"]).ngroups, "models")
