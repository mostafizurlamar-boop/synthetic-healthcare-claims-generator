# Synthetic Healthcare Claims: check results

> **Read this first.** These claims are fictional. Finding the inserted scenarios shows that the software works on those scenarios. It does not show that the software detects real fraud, waste or abuse, and no conclusion about real patients, providers or programmes can be drawn from this data.

## Summary

12,308 claims from 150 providers were checked, with service dates from 2024-01-01 to 2024-12-31. 439 claims received at least one flag.

| Check | Claims flagged |
|---|---|
| Claim repeats an earlier claim in every field | 61 |
| Same patient, provider, date and procedure billed again | 40 |
| Units above the plausible daily maximum | 50 |
| Billed amount far above the fee schedule | 50 |
| Provider billed an unusually large number of claims in one day | 208 |
| Submission date earlier than service date | 30 |

## Scorecard against the answer key

438 of the 12,308 claims belong to an inserted scenario.

**Were the inserted scenarios found?**

| Inserted scenario | What was inserted | Claims inserted | Found by its check | Share found | Found by any check |
|---|---|---|---|---|---|
| `exact_duplicate` | A claim entered a second time with every field repeated. | 60 | 60 | 100.0% | 60 |
| `near_duplicate` | The same patient, provider, date and procedure billed again with a different amount. | 40 | 40 | 100.0% | 40 |
| `excessive_units` | Units far above the plausible daily maximum for the procedure. | 50 | 50 | 100.0% | 50 |
| `inflated_charge` | A billed amount several times the fee-schedule amount for the procedure and units. | 50 | 50 | 100.0% | 50 |
| `impossible_day` | A provider billing an implausibly large number of claims on one day. | 208 | 208 | 100.0% | 208 |
| `submitted_before_service` | A submission date earlier than the service date. | 30 | 30 | 100.0% | 30 |

**What else did each check flag?**

| Check | Claims flagged | In its target scenario | In another scenario | In no scenario |
|---|---|---|---|---|
| Claim repeats an earlier claim in every field | 61 | 60 | 0 | 1 |
| Same patient, provider, date and procedure billed again | 40 | 40 | 0 | 0 |
| Units above the plausible daily maximum | 50 | 50 | 0 | 0 |
| Billed amount far above the fee schedule | 50 | 50 | 0 | 0 |
| Provider billed an unusually large number of claims in one day | 208 | 208 | 0 | 0 |
| Submission date earlier than service date | 30 | 30 | 0 | 0 |

A flag on a claim that belongs to no scenario is not necessarily an error. The synthetic data also produces coincidences, such as one patient seeing one provider twice for the same procedure on one day.

## Example flags

Up to three flags per check. Every flag is in `claim_flags.csv`.

| Claim | Check | Explanation |
|---|---|---|
| C0000338 | Claim repeats an earlier claim in every field | An earlier claim has the same patient, provider, service date, procedure, units and billed amount. |
| C0001450 | Claim repeats an earlier claim in every field | An earlier claim has the same patient, provider, service date, procedure, units and billed amount. |
| C0000614 | Claim repeats an earlier claim in every field | An earlier claim has the same patient, provider, service date, procedure, units and billed amount. |
| C0000141 | Units above the plausible daily maximum | 8 units billed; the reference table gives a plausible daily maximum of 1 for this procedure. |
| C0000163 | Units above the plausible daily maximum | 3 units billed; the reference table gives a plausible daily maximum of 1 for this procedure. |
| C0000720 | Units above the plausible daily maximum | 40 units billed; the reference table gives a plausible daily maximum of 8 for this procedure. |
| C0000654 | Billed amount far above the fee schedule | Billed 486.22, which is 5.7 times the fee-schedule amount for the procedure and units. |
| C0000597 | Billed amount far above the fee schedule | Billed 911.47, which is 7.6 times the fee-schedule amount for the procedure and units. |
| C0001073 | Billed amount far above the fee schedule | Billed 438.11, which is 8.0 times the fee-schedule amount for the procedure and units. |
| C0001405 | Same patient, provider, date and procedure billed again | An earlier claim has the same patient, provider, service date and procedure, with different units or billed amount. |
| C0000673 | Same patient, provider, date and procedure billed again | An earlier claim has the same patient, provider, service date and procedure, with different units or billed amount. |
| C0000951 | Same patient, provider, date and procedure billed again | An earlier claim has the same patient, provider, service date and procedure, with different units or billed amount. |
| C0002623 | Provider billed an unusually large number of claims in one day | The provider billed 51 claims for this service date; the check flags more than 40. |
| C0002625 | Provider billed an unusually large number of claims in one day | The provider billed 51 claims for this service date; the check flags more than 40. |
| C0002624 | Provider billed an unusually large number of claims in one day | The provider billed 51 claims for this service date; the check flags more than 40. |
| C0000403 | Submission date earlier than service date | Submitted 6 day(s) before the service date. |
| C0000169 | Submission date earlier than service date | Submitted 7 day(s) before the service date. |
| C0000036 | Submission date earlier than service date | Submitted 9 day(s) before the service date. |

## What this result means

- These claims are fictional. Finding the inserted scenarios shows that the software works on those scenarios. It does not show that the software detects real fraud, waste or abuse, and no conclusion about real patients, providers or programmes can be drawn from this data.
- The inserted scenarios are simple and were written by the same project that wrote the checks. Real billing problems are more varied and are not labelled.
- A high share found is the expected result. A low share indicates a fault in a check, in the data handling around it, or in a change made since the last run. That is what the scorecard is for.
- Thresholds such as the number of claims per provider per day are defaults for this synthetic data. They are not clinical or policy standards.

## Reproducing this report

```
synclaims check --claims examples/claims_data/synthetic_claims.csv --out examples/claims_check_report --procedures examples/claims_data/synthetic_procedures.csv --key examples/claims_data/synthetic_claims_key.csv --max-claims-per-provider-day 40
```

| Input | Value |
|---|---|
| Claims file | `examples/claims_data/synthetic_claims.csv` |
| SHA-256 | `a9116e71501225f6aca998fe682da186e03f77840b53ae5d9d4a86e42ff536db` |

| Software | Version |
|---|---|
| synthetic-healthcare-claims-generator | 0.1.0 |
| python | 3.12.10 |
| numpy | 2.5.4 |
| pandas | 3.1.1 |
