# Synthetic Healthcare Claims Test Generator

## Purpose

Developers of healthcare payment-analysis software need records to test against, and real claims are sensitive. The generator writes fictional claims with test scenarios inserted on purpose and listed in an answer key. A test can then ask a precise question: did the software pick up the scenarios that were put there?

## What success on this data means

**Finding the inserted scenarios shows that the software works on those scenarios. It does not show that the software detects real fraud, waste or abuse.**

The scenarios are simple and were written by the same project that wrote the checks. Real billing problems are more varied, are not labelled, and are often invisible in claims data alone. No conclusion about real patients, providers or programmes can be drawn from these files.

What the data is good for: confirming that a rule or pipeline runs, catching a check that has stopped working after a code change, and demonstrating software without exposing anyone's records.

## Generating claims

```
synclaims make --out examples/claims_data
```

| File | Content |
|---|---|
| `synthetic_claims.csv` | One row per claim |
| `synthetic_claims_key.csv` | The answer key: each claim's scenario, or `none` |
| `synthetic_procedures.csv` | Reference table: procedure code, description, fee, plausible maximum units per day |
| `synthetic_providers.csv` | Provider ID and specialty |

The default is 12,000 ordinary claims for one calendar year, 150 providers and 3,000 patients, plus the inserted scenarios. The same seed always gives the same files.

### Claim fields

| Column | Content |
|---|---|
| `claim_id` | Unique claim identifier |
| `patient_id` | Fictional patient identifier. No name, date of birth or other personal detail is generated. |
| `provider_id`, `provider_specialty` | Fictional provider and its specialty |
| `service_date`, `submitted_date` | When the service took place and when the claim was submitted |
| `procedure_code`, `procedure_description` | An invented code and its description |
| `units` | Units of service billed |
| `billed_amount` | Amount billed |
| `place_of_service` | Office, clinic, home or telehealth |

### About the procedure codes

The codes (`PX-101`, `PX-201` and so on) are invented for this project. They deliberately follow no real coding system, so the files cannot be mistaken for real claims and contain no licensed code set. Fees and unit limits are made up and carry no clinical or policy meaning.

## Inserted scenarios

| Scenario | What is inserted | Default number |
|---|---|---|
| `exact_duplicate` | A claim entered a second time with every field repeated | 60 claims |
| `near_duplicate` | The same patient, provider, date and procedure billed again with a different amount | 40 claims |
| `excessive_units` | Units 3 to 8 times the plausible daily maximum for the procedure | 50 claims |
| `inflated_charge` | A billed amount 4 to 8 times the fee-schedule amount | 50 claims |
| `impossible_day` | A provider billing 45 to 60 claims on one day | 4 provider-days |
| `submitted_before_service` | A submission date earlier than the service date | 30 claims |

From Python, `generate_claims(scenario_counts={...})` changes how many of each are inserted. Setting a count to 0 leaves a scenario out.

## Checking claims and scoring against the key

```
synclaims check --claims examples/claims_data/synthetic_claims.csv \
  --procedures examples/claims_data/synthetic_procedures.csv \
  --key examples/claims_data/synthetic_claims_key.csv --out out/claims_check
```

The command applies six explained checks, one aimed at each scenario, and writes:

- `claims_check_report.md`: flags per check and, with `--key`, a scorecard;
- `claim_flags.csv`: one row per flag with a plain explanation;
- `scorecard.json`: the scorecard in structured form.

The scorecard answers two questions. For each inserted scenario, what share did its check find? For each check, how many of the claims it flagged belong to its target scenario, to another scenario, or to none?

See the [example report](../examples/claims_check_report/claims_check_report.md).

On the default data every scenario is found in full. That is the expected result, because the checks were written to match the scenarios. The scorecard earns its keep when the number falls: a share below 100% means a check, or the data handling around it, has changed or broken. The test suite includes this case.

### Testing your own software

The answer key works with any tool, not only the checks shipped here. Run your own rules or model over `synthetic_claims.csv`, write your flags as a CSV with `claim_id` and `check` columns, and score them:

```python
import pandas as pd
from synclaims import scorecard

flags = pd.read_csv("my_flags.csv", dtype={"claim_id": str})
key = pd.read_csv("examples/claims_data/synthetic_claims_key.csv", dtype={"claim_id": str})
print(scorecard(flags, key)["by_scenario"])
```

Check names that match the built-in ones are scored against their target scenario. The `found_by_any_check` figure counts a flag from any check.

## Synthetic claims from CMS

The Centers for Medicare & Medicaid Services publishes free synthetic Medicare claims files, the [Medicare Claims Synthetic Public Use Files (SynPUFs)](https://www.cms.gov/data-research/statistics-trends-and-reports/medicare-claims-synthetic-public-use-files), including the CMS 2008-2010 Data Entrepreneurs' Synthetic Public Use File (DE-SynPUF). CMS describes them as a way to develop software and train on the structure of claims data before working with real files. CMS also states that the files have "very limited inferential research value to draw conclusions about Medicare beneficiaries."

The two resources serve different needs:

| | CMS synthetic files | This generator |
|---|---|---|
| Structure | Follows CMS claims file formats and variable names | A small, simplified schema |
| Size | Large | A few thousand to tens of thousands of claims |
| Inserted, labelled test scenarios | No | Yes, with an answer key |
| Best for | Building software that will later read real CMS-format files | Unit-testing rules and pipelines against known cases |

The same caution applies to both. Synthetic data supports software development and testing. It does not support conclusions about real beneficiaries, providers or the amount of improper payment.

Read CMS's own documentation and data disclaimer before using its files. This project does not include or redistribute them.
