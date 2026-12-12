"""Rule checks for claims, and a scorecard against a synthetic answer key.

The checks are simple, explained rules. Run on synthetic claims with an answer
key, the scorecard shows which inserted scenarios each check found and how
many other claims it flagged.

A flag is a screening lead for review. Success on inserted scenarios shows
that the software works on those scenarios, not that it detects real fraud.
"""

from __future__ import annotations

import pandas as pd

from synclaims import generator as g

REQUIRED = [
    "claim_id",
    "patient_id",
    "provider_id",
    "service_date",
    "submitted_date",
    "procedure_code",
    "units",
    "billed_amount",
]

# check name -> (title, the inserted scenario it is meant to find)
CHECKS: dict[str, tuple[str, str]] = {
    "exact_duplicate": ("Claim repeats an earlier claim in every field", g.EXACT_DUPLICATE),
    "near_duplicate": ("Same patient, provider, date and procedure billed again", g.NEAR_DUPLICATE),
    "excessive_units": ("Units above the plausible daily maximum", g.EXCESSIVE_UNITS),
    "inflated_charge": ("Billed amount far above the fee schedule", g.INFLATED_CHARGE),
    "provider_day_volume": ("Provider billed an unusually large number of claims in one day", g.IMPOSSIBLE_DAY),
    "submitted_before_service": ("Submission date earlier than service date", g.SUBMITTED_BEFORE_SERVICE),
}


def load_claims(path) -> pd.DataFrame:
    claims = pd.read_csv(path, dtype={"claim_id": str, "patient_id": str, "provider_id": str, "procedure_code": str})
    missing = [name for name in REQUIRED if name not in claims.columns]
    if missing:
        raise ValueError(f"{path}: missing required column(s) {missing}. Columns found: {list(claims.columns)}.")
    for name in ("service_date", "submitted_date"):
        claims[name] = pd.to_datetime(claims[name], errors="coerce")
        if claims[name].isna().any():
            raise ValueError(f"{path}: {int(claims[name].isna().sum())} row(s) have an unreadable {name}.")
    if claims["claim_id"].duplicated().any():
        raise ValueError(f"{path}: values in 'claim_id' must be unique.")
    return claims


def run_checks(
    claims: pd.DataFrame,
    procedures: pd.DataFrame | None = None,
    max_claims_per_provider_day: int = 40,
    charge_ratio: float = 3.0,
) -> pd.DataFrame:
    """Apply every check and return one row per (claim, check) flag.

    ``procedures`` is a reference table with ``procedure_code``, ``fee`` and
    ``max_units_per_day``. The units and charge checks are skipped without it.
    """
    flags: list[pd.DataFrame] = []

    def add(check: str, rows: pd.DataFrame, explanation: pd.Series | str) -> None:
        if len(rows):
            flags.append(pd.DataFrame({"claim_id": rows["claim_id"].to_numpy(), "check": check, "explanation": explanation}))

    ordered = claims.sort_values(["submitted_date", "claim_id"], kind="mergesort")
    service = ["patient_id", "provider_id", "service_date", "procedure_code"]

    exact = ordered[ordered.duplicated(service + ["units", "billed_amount"], keep="first")]
    add(
        "exact_duplicate",
        exact,
        "An earlier claim has the same patient, provider, service date, procedure, units and billed amount.",
    )

    repeat = ordered[ordered.duplicated(service, keep="first") & ~ordered["claim_id"].isin(exact["claim_id"])]
    add(
        "near_duplicate",
        repeat,
        "An earlier claim has the same patient, provider, service date and procedure, "
        "with different units or billed amount.",
    )

    if procedures is not None:
        reference = procedures.set_index("procedure_code")
        merged = claims.join(reference[["fee", "max_units_per_day"]], on="procedure_code")

        over = merged[merged["units"] > merged["max_units_per_day"]]
        add(
            "excessive_units",
            over,
            (
                over["units"].astype(int).astype(str)
                + " units billed; the reference table gives a plausible daily maximum of "
                + over["max_units_per_day"].astype(int).astype(str)
                + " for this procedure."
            ).to_numpy(),
        )

        expected = merged["fee"] * merged["units"]
        ratio = merged["billed_amount"] / expected
        high = merged[ratio > charge_ratio]
        add(
            "inflated_charge",
            high,
            (
                "Billed "
                + high["billed_amount"].map("{:,.2f}".format)
                + ", which is "
                + ratio[high.index].map("{:.1f}".format)
                + " times the fee-schedule amount for the procedure and units."
            ).to_numpy(),
        )

    per_day = claims.groupby(["provider_id", "service_date"])["claim_id"].transform("size")
    busy = claims[per_day > max_claims_per_provider_day]
    add(
        "provider_day_volume",
        busy,
        (
            "The provider billed "
            + per_day[busy.index].astype(str)
            + f" claims for this service date; the check flags more than {max_claims_per_provider_day}."
        ).to_numpy(),
    )

    early = claims[claims["submitted_date"] < claims["service_date"]]
    add(
        "submitted_before_service",
        early,
        (
            "Submitted "
            + (early["service_date"] - early["submitted_date"]).dt.days.astype(str)
            + " day(s) before the service date."
        ).to_numpy(),
    )

    if not flags:
        return pd.DataFrame(columns=["claim_id", "check", "explanation"])
    return pd.concat(flags, ignore_index=True).sort_values(["claim_id", "check"], kind="mergesort").reset_index(drop=True)


def scorecard(flags: pd.DataFrame, key: pd.DataFrame, n_claims: int | None = None) -> dict:
    """Compare flags with the answer key.

    For each inserted scenario: how many claims were inserted, how many the
    matching check flagged, and how many any check flagged. For each check:
    how many claims it flagged and how many of them were not part of the
    scenario it targets.
    """
    scenario = key.set_index("claim_id")["scenario"]
    by_claim = flags.groupby("claim_id")["check"].agg(set) if len(flags) else pd.Series(dtype=object)
    target_of = {check: target for check, (_, target) in CHECKS.items()}
    check_for = {target: check for check, target in target_of.items()}

    by_scenario = []
    for name in g.SCENARIOS:
        members = scenario.index[scenario == name]
        if len(members) == 0:
            continue
        found = by_claim.reindex(members)
        matched = int(found.map(lambda s: isinstance(s, set) and check_for[name] in s).sum())
        any_check = int(found.map(lambda s: isinstance(s, set)).sum())
        by_scenario.append(
            {
                "scenario": name,
                "inserted": int(len(members)),
                "found_by_matching_check": matched,
                "share_found": matched / len(members),
                "found_by_any_check": any_check,
            }
        )

    by_check = []
    for check, (title, target) in CHECKS.items():
        flagged = flags.loc[flags["check"] == check, "claim_id"] if len(flags) else pd.Series(dtype=str)
        truth = scenario.reindex(flagged).fillna("none")
        on_target = int((truth == target).sum())
        other_scenario = int(((truth != target) & (truth != "none")).sum())
        by_check.append(
            {
                "check": check,
                "title": title,
                "target_scenario": target,
                "flagged": int(len(flagged)),
                "in_target_scenario": on_target,
                "in_another_scenario": other_scenario,
                "not_in_any_scenario": int((truth == "none").sum()),
            }
        )

    total = int(n_claims if n_claims is not None else len(key))
    return {
        "n_claims": total,
        "n_inserted": int((scenario != "none").sum()),
        "n_flagged_claims": int(flags["claim_id"].nunique()) if len(flags) else 0,
        "by_scenario": by_scenario,
        "by_check": by_check,
    }
