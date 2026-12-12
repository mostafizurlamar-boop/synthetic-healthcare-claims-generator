"""Synthetic healthcare claims with inserted test scenarios.

Every record is fictional. Patients and providers are identifiers produced by
a random number generator. Procedure codes are invented for this project and
deliberately do not follow any real coding system, so the files cannot be
mistaken for real claims and contain no licensed code set.

The purpose is to give developers safe records for testing healthcare
payment-analysis software: each inserted scenario is listed in an answer key,
so a test can ask whether a rule or model picked it up.

Finding the inserted scenarios shows that software works on those scenarios.
It does not show that the software detects real fraud, waste or abuse.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# specialty -> (code, description, fee per unit, plausible maximum units per patient per day)
PROCEDURES: dict[str, list[tuple[str, str, float, int]]] = {
    "general_practice": [
        ("PX-101", "Standard consultation", 85.0, 1),
        ("PX-102", "Extended consultation", 140.0, 1),
        ("PX-110", "Vaccination", 35.0, 2),
    ],
    "physiotherapy": [
        ("PX-201", "Therapy session, per 15 minutes", 32.0, 8),
        ("PX-202", "Initial assessment", 110.0, 1),
    ],
    "diagnostics": [
        ("PX-301", "Basic blood panel", 48.0, 1),
        ("PX-302", "Imaging, single view", 95.0, 2),
        ("PX-303", "Imaging, multiple views", 180.0, 1),
    ],
    "dental": [
        ("PX-401", "Examination", 60.0, 1),
        ("PX-402", "Filling", 150.0, 4),
        ("PX-403", "Cleaning", 90.0, 1),
    ],
    "home_care": [
        ("PX-501", "Home visit, per hour", 55.0, 8),
        ("PX-502", "Care plan review", 120.0, 1),
    ],
    "dermatology": [
        ("PX-601", "Skin examination", 100.0, 1),
        ("PX-602", "Minor procedure", 210.0, 2),
    ],
}
PLACES = ["office", "clinic", "home", "telehealth"]

EXACT_DUPLICATE = "exact_duplicate"
NEAR_DUPLICATE = "near_duplicate"
EXCESSIVE_UNITS = "excessive_units"
INFLATED_CHARGE = "inflated_charge"
IMPOSSIBLE_DAY = "impossible_day"
SUBMITTED_BEFORE_SERVICE = "submitted_before_service"

SCENARIOS: dict[str, str] = {
    EXACT_DUPLICATE: "A claim entered a second time with every field repeated.",
    NEAR_DUPLICATE: "The same patient, provider, date and procedure billed again with a different amount.",
    EXCESSIVE_UNITS: "Units far above the plausible daily maximum for the procedure.",
    INFLATED_CHARGE: "A billed amount several times the fee-schedule amount for the procedure and units.",
    IMPOSSIBLE_DAY: "A provider billing an implausibly large number of claims on one day.",
    SUBMITTED_BEFORE_SERVICE: "A submission date earlier than the service date.",
}
DEFAULT_COUNTS = {
    EXACT_DUPLICATE: 60,
    NEAR_DUPLICATE: 40,
    EXCESSIVE_UNITS: 50,
    INFLATED_CHARGE: 50,
    IMPOSSIBLE_DAY: 4,  # provider-days, each with 45 to 60 claims
    SUBMITTED_BEFORE_SERVICE: 30,
}


@dataclass
class SyntheticClaims:
    claims: pd.DataFrame
    key: pd.DataFrame
    procedures: pd.DataFrame
    providers: pd.DataFrame


def procedure_table() -> pd.DataFrame:
    rows = [
        {"procedure_code": code, "procedure_description": text, "specialty": specialty, "fee": fee, "max_units_per_day": units}
        for specialty, items in PROCEDURES.items()
        for code, text, fee, units in items
    ]
    return pd.DataFrame(rows)


def generate_claims(
    seed: int = 11,
    n_claims: int = 12_000,
    n_providers: int = 150,
    n_patients: int = 3_000,
    year: int = 2024,
    scenario_counts: dict[str, int] | None = None,
) -> SyntheticClaims:
    """Generate fictional claims and insert labelled test scenarios.

    ``scenario_counts`` overrides the number of each scenario to insert. Set a
    count to 0 to leave a scenario out.
    """
    counts = {**DEFAULT_COUNTS, **(scenario_counts or {})}
    unknown = set(counts) - set(SCENARIOS)
    if unknown:
        raise ValueError(f"Unknown scenario(s): {sorted(unknown)}. Known: {sorted(SCENARIOS)}")

    rng = np.random.default_rng(seed)
    procedures = procedure_table().set_index("procedure_code")
    specialties = list(PROCEDURES)
    providers = pd.DataFrame(
        {
            "provider_id": [f"PRV{i:04d}" for i in range(1, n_providers + 1)],
            "specialty": rng.choice(specialties, n_providers),
            "price_factor": np.round(rng.normal(1.0, 0.05, n_providers).clip(0.85, 1.15), 3),
        }
    )
    weights = rng.gamma(2.0, 1.0, n_providers)
    weights /= weights.sum()
    days = pd.bdate_range(f"{year}-01-01", f"{year}-12-31").to_numpy()

    def draw(n: int, provider_index: np.ndarray | None = None, service_dates: np.ndarray | None = None) -> pd.DataFrame:
        index = rng.choice(n_providers, n, p=weights) if provider_index is None else provider_index
        specialty = providers["specialty"].to_numpy()[index]
        codes = np.array([PROCEDURES[s][int(rng.integers(0, len(PROCEDURES[s])))][0] for s in specialty])
        max_units = procedures.loc[codes, "max_units_per_day"].to_numpy()
        units = np.where(max_units > 1, rng.integers(1, np.minimum(max_units, 4) + 1), 1)
        fee = procedures.loc[codes, "fee"].to_numpy()
        service = rng.choice(days, n) if service_dates is None else service_dates
        return pd.DataFrame(
            {
                "patient_id": [f"P{p:05d}" for p in rng.integers(1, n_patients + 1, n)],
                "provider_id": providers["provider_id"].to_numpy()[index],
                "provider_specialty": specialty,
                "service_date": service,
                "submitted_date": service + rng.integers(1, 31, n).astype("timedelta64[D]"),
                "procedure_code": codes,
                "procedure_description": procedures.loc[codes, "procedure_description"].to_numpy(),
                "units": units,
                "billed_amount": np.round(fee * units * providers["price_factor"].to_numpy()[index], 2),
                "place_of_service": rng.choice(PLACES, n, p=[0.5, 0.3, 0.1, 0.1]),
                "scenario": "none",
            }
        )

    base = draw(n_claims)

    # Scenarios that alter or copy existing claims use separate, non-overlapping claims.
    order = rng.permutation(n_claims)
    taken = 0

    def take(name: str) -> np.ndarray:
        nonlocal taken
        chosen = order[taken : taken + counts[name]]
        taken += counts[name]
        return chosen

    extra: list[pd.DataFrame] = []

    chosen = take(EXACT_DUPLICATE)
    copy = base.loc[chosen].copy()
    copy["submitted_date"] = copy["submitted_date"] + pd.to_timedelta(rng.integers(1, 16, len(copy)), unit="D")
    copy["scenario"] = EXACT_DUPLICATE
    extra.append(copy)

    chosen = take(NEAR_DUPLICATE)
    copy = base.loc[chosen].copy()
    change = np.where(rng.random(len(copy)) < 0.5, rng.uniform(0.85, 0.97, len(copy)), rng.uniform(1.03, 1.15, len(copy)))
    copy["billed_amount"] = np.round(copy["billed_amount"] * change, 2)
    copy["submitted_date"] = copy["submitted_date"] + pd.to_timedelta(rng.integers(5, 41, len(copy)), unit="D")
    copy["scenario"] = NEAR_DUPLICATE
    extra.append(copy)

    chosen = take(EXCESSIVE_UNITS)
    code = base.loc[chosen, "procedure_code"]
    units = procedures.loc[code, "max_units_per_day"].to_numpy() * rng.integers(3, 9, len(chosen))
    ratio = units / base.loc[chosen, "units"].to_numpy()
    base.loc[chosen, "billed_amount"] = np.round(base.loc[chosen, "billed_amount"].to_numpy() * ratio, 2)
    base.loc[chosen, "units"] = units
    base.loc[chosen, "scenario"] = EXCESSIVE_UNITS

    chosen = take(INFLATED_CHARGE)
    base.loc[chosen, "billed_amount"] = np.round(
        base.loc[chosen, "billed_amount"].to_numpy() * rng.uniform(4.0, 8.0, len(chosen)), 2
    )
    base.loc[chosen, "scenario"] = INFLATED_CHARGE

    chosen = take(SUBMITTED_BEFORE_SERVICE)
    base.loc[chosen, "submitted_date"] = base.loc[chosen, "service_date"] - pd.to_timedelta(
        rng.integers(1, 11, len(chosen)), unit="D"
    )
    base.loc[chosen, "scenario"] = SUBMITTED_BEFORE_SERVICE

    for provider in rng.choice(n_providers, counts[IMPOSSIBLE_DAY], replace=False):
        n = int(rng.integers(45, 61))
        day = np.repeat(rng.choice(days, 1), n)
        burst = draw(n, provider_index=np.repeat(provider, n), service_dates=day)
        burst["scenario"] = IMPOSSIBLE_DAY
        extra.append(burst)

    claims = pd.concat([base] + extra, ignore_index=True)
    claims = claims.sort_values(["submitted_date", "service_date", "provider_id", "patient_id"], kind="mergesort")
    claims = claims.reset_index(drop=True)
    claims.insert(0, "claim_id", [f"C{i:07d}" for i in range(1, len(claims) + 1)])

    key = claims[["claim_id", "scenario"]].copy()
    claims = claims.drop(columns="scenario")
    return SyntheticClaims(
        claims=claims,
        key=key,
        procedures=procedures.reset_index(),
        providers=providers[["provider_id", "specialty"]],
    )


def write_claims(out_dir: str | Path, **kwargs) -> dict[str, Path]:
    """Generate the synthetic claims tables and write them as CSV files."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    data = generate_claims(**kwargs)
    paths = {
        "claims": out / "synthetic_claims.csv",
        "key": out / "synthetic_claims_key.csv",
        "procedures": out / "synthetic_procedures.csv",
        "providers": out / "synthetic_providers.csv",
    }
    options = {"index": False, "lineterminator": "\n", "date_format": "%Y-%m-%d"}
    data.claims.to_csv(paths["claims"], float_format="%.2f", **options)
    data.key.to_csv(paths["key"], **options)
    data.procedures.to_csv(paths["procedures"], float_format="%.2f", **options)
    data.providers.to_csv(paths["providers"], **options)
    return paths
