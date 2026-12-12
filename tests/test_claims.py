import filecmp

import pandas as pd
import pytest

from synclaims import CHECKS, DISCLAIMER, SCENARIOS, generate_claims, run_checks, scorecard
from synclaims import generator as g
from synclaims.cli import main


@pytest.fixture(scope="module")
def data():
    return generate_claims(seed=5, n_claims=3000, n_providers=60, n_patients=1500)


def test_same_seed_gives_same_claims():
    a = generate_claims(seed=2, n_claims=500, n_providers=20, n_patients=300)
    b = generate_claims(seed=2, n_claims=500, n_providers=20, n_patients=300)
    pd.testing.assert_frame_equal(a.claims, b.claims)
    pd.testing.assert_frame_equal(a.key, b.key)


def test_structure_and_no_answer_in_claims_file(data):
    claims, key = data.claims, data.key
    assert claims["claim_id"].is_unique
    assert "scenario" not in claims.columns
    assert list(key["claim_id"]) == list(claims["claim_id"])
    assert set(key["scenario"]) == set(SCENARIOS) | {"none"}
    assert (claims["billed_amount"] > 0).all() and (claims["units"] >= 1).all()
    assert set(claims["procedure_code"]) <= set(data.procedures["procedure_code"])
    # Invented codes only: none has the shape of a five-character real-world procedure code.
    assert claims["procedure_code"].str.fullmatch(r"PX-\d{3}").all()


def test_inserted_counts_match_request():
    data = generate_claims(
        seed=1, n_claims=800, n_providers=20, n_patients=400,
        scenario_counts={g.EXACT_DUPLICATE: 7, g.NEAR_DUPLICATE: 0, g.IMPOSSIBLE_DAY: 1},
    )  # fmt: skip
    counts = data.key["scenario"].value_counts()
    assert counts[g.EXACT_DUPLICATE] == 7
    assert g.NEAR_DUPLICATE not in counts
    assert 45 <= counts[g.IMPOSSIBLE_DAY] <= 60
    with pytest.raises(ValueError, match="Unknown scenario"):
        generate_claims(scenario_counts={"nope": 1})


def test_every_inserted_scenario_is_found_by_its_check(data):
    flags = run_checks(data.claims, data.procedures)
    card = scorecard(flags, data.key)
    assert {row["scenario"] for row in card["by_scenario"]} == set(SCENARIOS)
    for row in card["by_scenario"]:
        assert row["share_found"] == 1.0, row
    assert card["n_inserted"] == int((data.key["scenario"] != "none").sum())


def test_checks_do_not_flag_most_ordinary_claims(data):
    flags = run_checks(data.claims, data.procedures)
    ordinary = set(data.key.loc[data.key["scenario"] == "none", "claim_id"])
    flagged_ordinary = set(flags["claim_id"]) & ordinary
    assert len(flagged_ordinary) < 0.01 * len(ordinary)


def test_scorecard_detects_a_broken_check(data):
    """The scorecard exists to catch regressions: remove a check's flags and its share must fall."""
    flags = run_checks(data.claims, data.procedures)
    card = scorecard(flags[flags["check"] != "excessive_units"], data.key)
    share = {row["scenario"]: row["share_found"] for row in card["by_scenario"]}
    assert share[g.EXCESSIVE_UNITS] == 0.0
    assert share[g.EXACT_DUPLICATE] == 1.0


def test_checks_hand_checked():
    claims = pd.DataFrame(
        [
            ("c1", "p1", "v1", "2024-03-01", "2024-03-05", "PX-101", 1, 85.0),
            ("c2", "p1", "v1", "2024-03-01", "2024-03-09", "PX-101", 1, 85.0),  # exact repeat of c1
            ("c3", "p1", "v1", "2024-03-01", "2024-03-12", "PX-101", 1, 91.0),  # same service, new amount
            ("c4", "p2", "v1", "2024-03-02", "2024-03-06", "PX-201", 20, 640.0),  # 20 units, maximum 8
            ("c5", "p3", "v1", "2024-03-03", "2024-03-06", "PX-102", 1, 700.0),  # five times the fee
            ("c6", "p4", "v1", "2024-03-04", "2024-03-02", "PX-101", 1, 85.0),  # submitted before service
            ("c7", "p5", "v2", "2024-03-04", "2024-03-08", "PX-101", 1, 85.0),  # ordinary
        ],
        columns=["claim_id", "patient_id", "provider_id", "service_date", "submitted_date", "procedure_code", "units", "billed_amount"],
    )
    for name in ("service_date", "submitted_date"):
        claims[name] = pd.to_datetime(claims[name])
    flags = run_checks(claims, g.procedure_table(), max_claims_per_provider_day=5)
    found = {(r.claim_id, r.check) for r in flags.itertuples()}
    assert found == {
        ("c2", "exact_duplicate"),
        ("c3", "near_duplicate"),
        ("c4", "excessive_units"),
        ("c5", "inflated_charge"),
        ("c6", "submitted_before_service"),
    }
    assert set(flags["check"]) <= set(CHECKS)

    without_reference = run_checks(claims, None)
    assert set(without_reference["check"]) == {"exact_duplicate", "near_duplicate", "submitted_before_service"}


def test_cli_end_to_end(tmp_path):
    data_dir = tmp_path / "data"
    assert main(["make", "--out", str(data_dir), "--claims", "1500"]) == 0
    outputs = []
    for name in ("first", "second"):
        out = tmp_path / name
        args = ["check", "--claims", str(data_dir / "synthetic_claims.csv"), "--out", str(out)]
        args += ["--procedures", str(data_dir / "synthetic_procedures.csv"), "--key", str(data_dir / "synthetic_claims_key.csv")]
        assert main(args) == 0
        outputs.append(out)
    assert filecmp.cmp(outputs[0] / "claim_flags.csv", outputs[1] / "claim_flags.csv", shallow=False)
    report = (outputs[0] / "claims_check_report.md").read_text(encoding="utf-8")
    assert DISCLAIMER in report
    assert "Scorecard against the answer key" in report
