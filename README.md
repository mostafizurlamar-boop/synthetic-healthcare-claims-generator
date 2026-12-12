# Synthetic Healthcare Claims Test Generator

Safe sample records for testing healthcare payment-analysis software. The generator writes fictional claims with dates, providers, procedures and amounts, plus deliberately inserted test scenarios listed in an answer key. A second command runs a set of explained checks on a claims file and scores them against the key.

> **What success means.** Every record is fictional. Finding the inserted scenarios shows that the software works on those scenarios. It does not show that the software detects real fraud, waste or abuse, and no conclusion about real patients, providers or programmes can be drawn from this data.

## Project status

| | |
|---|---|
| Current release | 0.1.0 |
| Maturity | Alpha. Interfaces may change. |
| Data used so far | Synthetic data only. No real payment or claims data. |
| Institutional use | None. It has not been piloted, adopted or endorsed by any institution. |

## Relationship to the toolkit

This repository is a standalone packaging of one component of the [Public Payment Integrity Toolkit](https://github.com/mostafizurlamar-boop/public-payment-integrity-toolkit), taken from toolkit release 0.3.0. The code is the same; only the package and command names differ. Install the toolkit instead if you want all five components together:

| Component | Standalone repository |
|---|---|
| Temporal Fraud Detection Benchmark | [temporal-fraud-detection-benchmark](https://github.com/mostafizurlamar-boop/temporal-fraud-detection-benchmark) |
| Payment and Procurement Drift Monitor | [payment-procurement-drift-monitor](https://github.com/mostafizurlamar-boop/payment-procurement-drift-monitor) |
| Procurement Anomaly and Relationship Explorer | [procurement-anomaly-relationship-explorer](https://github.com/mostafizurlamar-boop/procurement-anomaly-relationship-explorer) |
| Synthetic Healthcare Claims Test Generator | [synthetic-healthcare-claims-generator](https://github.com/mostafizurlamar-boop/synthetic-healthcare-claims-generator) |
| Pilot Evaluation and Reviewer Report Kit | [pilot-evaluation-report-kit](https://github.com/mostafizurlamar-boop/pilot-evaluation-report-kit) |

## What it writes

| File | Content |
|---|---|
| `synthetic_claims.csv` | One row per claim: claim, patient and provider IDs, service and submission dates, procedure code, units, billed amount and place of service |
| `synthetic_claims_key.csv` | The answer key: each claim's scenario, or `none` |
| `synthetic_procedures.csv` | Reference table: procedure code, description, fee and plausible maximum units per day |
| `synthetic_providers.csv` | Provider ID and specialty |

Procedure codes (`PX-101`, `PX-201` and so on) are invented. They follow no real coding system, so the files cannot be mistaken for real claims and contain no licensed code set.

Six test scenarios are inserted: exact duplicates, near duplicates, excessive units, inflated charges, an impossible number of claims by one provider in a day, and claims submitted before the service date. The default is 12,000 ordinary claims for one year, and the same seed always gives the same files. Details are in the [documentation](docs/synthetic_claims.md).

[Example scorecard](examples/claims_check_report/claims_check_report.md)

## Install

Python 3.10 or later.

```
git clone https://github.com/mostafizurlamar-boop/synthetic-healthcare-claims-generator.git
cd synthetic-healthcare-claims-generator
python -m pip install -e .
```

## Quick start

```
synclaims make --out out/claims_data
synclaims check --claims out/claims_data/synthetic_claims.csv --procedures out/claims_data/synthetic_procedures.csv --key out/claims_data/synthetic_claims_key.csv --out out/claims_check
```

The first command writes the four files above. The second writes `claims_check_report.md`, `claim_flags.csv` and `scorecard.json`.

## Documentation

- [The generator, the scenarios, the checks and the scorecard](docs/synthetic_claims.md)

## Limits

- The data is generated from simple random rules. It does not reproduce the statistical structure of any real claims population.
- CMS publishes free synthetic Medicare claims files for developing and testing software, and explains that they have limited value for drawing conclusions about real beneficiaries. This project does not include or redistribute those files.
- A perfect scorecard here is a software test result, not evidence of real-world detection.

## Development

```
python -m pip install -e ".[dev]"
python -m pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Never include real payment, vendor, provider, patient or claims records in an issue, pull request, test or example.

## License

[MIT](LICENSE)
