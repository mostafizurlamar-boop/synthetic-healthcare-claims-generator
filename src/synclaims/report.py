"""Write the claims check results and the scenario scorecard."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from synclaims.reporting import LF, clean_json, environment, table
from synclaims import CHECKS, DISCLAIMER, SCENARIOS


def render_report(
    claims: pd.DataFrame, flags: pd.DataFrame, card: dict | None, notes: list[str], data_path: str, data_sha256: str, command: str
) -> str:
    counts = flags["check"].value_counts() if len(flags) else pd.Series(dtype=int)
    out = [
        "# Synthetic Healthcare Claims: check results",
        "",
        f"> **Read this first.** {DISCLAIMER}",
        "",
        "## Summary",
        "",
        f"{len(claims):,} claims from {claims['provider_id'].nunique():,} providers were checked, with service "
        f"dates from {claims['service_date'].min().date()} to {claims['service_date'].max().date()}. "
        f"{flags['claim_id'].nunique() if len(flags) else 0:,} claims received at least one flag.",
        "",
        table(
            ["Check", "Claims flagged"],
            [[title, f"{int(counts.get(check, 0)):,}"] for check, (title, _) in CHECKS.items()],
        ),
        "",
    ]
    out += [f"- **Note:** {note}" for note in notes]
    if notes:
        out.append("")

    if card:
        out += [
            "## Scorecard against the answer key",
            "",
            f"{card['n_inserted']:,} of the {card['n_claims']:,} claims belong to an inserted scenario.",
            "",
            "**Were the inserted scenarios found?**",
            "",
            table(
                ["Inserted scenario", "What was inserted", "Claims inserted", "Found by its check", "Share found", "Found by any check"],
                [
                    [
                        f"`{row['scenario']}`",
                        SCENARIOS[row["scenario"]],
                        row["inserted"],
                        row["found_by_matching_check"],
                        f"{row['share_found']:.1%}",
                        row["found_by_any_check"],
                    ]
                    for row in card["by_scenario"]
                ],
            ),
            "",
            "**What else did each check flag?**",
            "",
            table(
                ["Check", "Claims flagged", "In its target scenario", "In another scenario", "In no scenario"],
                [
                    [row["title"], row["flagged"], row["in_target_scenario"], row["in_another_scenario"], row["not_in_any_scenario"]]
                    for row in card["by_check"]
                ],
            ),
            "",
            "A flag on a claim that belongs to no scenario is not necessarily an error. The synthetic data "
            "also produces coincidences, such as one patient seeing one provider twice for the same "
            "procedure on one day.",
            "",
        ]

    if len(flags):
        sample = flags.groupby("check", sort=False).head(3)
        out += [
            "## Example flags",
            "",
            "Up to three flags per check. Every flag is in `claim_flags.csv`.",
            "",
            table(
                ["Claim", "Check", "Explanation"],
                [[r.claim_id, CHECKS[r.check][0], r.explanation] for r in sample.sort_values("check").itertuples()],
            ),
            "",
        ]

    out += [
        "## What this result means",
        "",
        f"- {DISCLAIMER}",
        "- The inserted scenarios are simple and were written by the same project that wrote the checks. "
        "Real billing problems are more varied and are not labelled.",
        "- A high share found is the expected result. A low share indicates a fault in a check, in the data "
        "handling around it, or in a change made since the last run. That is what the scorecard is for.",
        "- Thresholds such as the number of claims per provider per day are defaults for this synthetic data. "
        "They are not clinical or policy standards.",
        "",
        "## Reproducing this report",
        "",
        "```",
        command,
        "```",
        "",
        table(["Input", "Value"], [["Claims file", f"`{data_path}`"], ["SHA-256", f"`{data_sha256}`"]]),
        "",
        table(["Software", "Version"], [[k, v] for k, v in environment().items()]),
        "",
    ]
    return "\n".join(out)


def write_outputs(
    claims: pd.DataFrame,
    flags: pd.DataFrame,
    card: dict | None,
    notes: list[str],
    out_dir: str | Path,
    data_path: str,
    data_sha256: str,
    command: str,
) -> dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {"report": out / "claims_check_report.md", "flags": out / "claim_flags.csv", "json": out / "scorecard.json"}
    paths["report"].write_text(
        render_report(claims, flags, card, notes, Path(data_path).as_posix(), data_sha256, command),
        encoding="utf-8",
        newline="\n",
    )
    flags.to_csv(paths["flags"], index=False, **LF)
    payload = {
        "data": {"file": Path(data_path).as_posix(), "sha256": data_sha256},
        "notes": notes,
        "scorecard": card,
        "environment": environment(),
    }
    paths["json"].write_text(json.dumps(clean_json(payload), indent=2) + "\n", encoding="utf-8", newline="\n")
    return paths
