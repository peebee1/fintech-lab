"""The audit ladder: pinned numbers, invariants, controls that bind."""

from __future__ import annotations

from wash.bench import run_bench


def by_name(summary):
    return {row["policy"]: row for row in summary["policies"]}


def test_book_numbers_are_pinned(summary):
    b = summary["book"]
    assert (b["taxpayers"], b["securities"], b["days"]) == (400, 24, 756)
    assert (b["trades"], b["buys"], b["sells"]) == (9516, 5584, 3932)
    assert (b["shares_sold"], b["sell_value_cents"]) == (827497, 9218356566)
    assert (b["loss_sales"], b["loss_cents"], b["gain_cents"]) == (2027, 741146827, 962160037)


def test_statutory_engine_pins(summary):
    stat = by_name(summary)["statutory"]
    assert (stat["disallowed"], stat["disallowed_shares"]) == (437461468, 224836)
    assert stat["basis_added"] == 376857547
    assert (stat["recovered"], stat["open_bump"], stat["permanent"]) == (
        235773021, 141084526, 60603921)
    assert stat["dropped"] == 0
    assert (stat["label_sales"], stat["detected_sales"]) == (1533, 1533)
    assert (stat["net_taxable"], stat["tax_cents"]) == (422701657, 172462276)
    assert (stat["long_term"], stat["short_term"]) == (-10433178, 433134835)
    assert stat["tack_flips"] == 639


def test_class_table_pins(summary):
    classes = {c["cls"]: c for c in summary["classes"]}
    assert classes["wait"]["disallowed"] == 0 and classes["wait"]["expected_shares"] == 0
    assert classes["same_day"]["disallowed"] == 168024137
    assert classes["partial"]["disallowed"] == 66663700
    assert classes["late"]["disallowed"] == 93184770
    assert classes["ira"]["disallowed"] == 60603921
    assert classes["prior"]["disallowed"] == 46805310
    assert classes["drip"]["disallowed"] == 2179630
    assert sum(c["disallowed"] for c in summary["classes"]) == 437461468
    for row in summary["classes"]:
        assert row["matched_shares"] == row["expected_shares"]


def test_policy_ladder_pins(summary):
    rows = by_name(summary)
    assert rows["ignore"]["disallowed"] == 0
    assert rows["ignore"]["net_taxable"] == 221013210
    assert rows["forward_only"]["disallowed"] == 378887574
    assert rows["forward_only"]["detected_sales"] == 1116
    assert rows["whole_only"]["disallowed"] == 301227705
    assert rows["ira_blind"]["disallowed"] == 376857547
    assert rows["ira_blind"]["net_taxable"] == 362097736
    assert rows["no_basis_add"]["dropped"] == 301890958
    assert rows["no_basis_add"]["net_taxable"] == 568134476
    assert rows["no_tack"]["long_term"] == 94155958
    assert rows["no_tack"]["short_term"] == 328545699
    assert rows["no_tack"]["net_taxable"] == rows["statutory"]["net_taxable"]
    assert rows["ira_as_deferred"]["permanent"] == 0
    assert rows["ira_as_deferred"]["open_bump"] == 201688447
    assert rows["ira_as_deferred"]["tax_cents"] == rows["statutory"]["tax_cents"]


def test_invariants_hold_and_controls_bind(summary):
    inv = summary["invariants"]
    assert inv["policy_runs"] == 8
    assert all(value == 0 for key, value in inv.items() if key != "policy_runs"), inv
    binds = summary["binds"]
    for key in ("label_sales", "detected_sales", "same_day_disallowed", "partial_disallowed",
                "late_disallowed", "ira_permanent", "prior_disallowed", "drip_disallowed",
                "tack_flips", "recovered_cents", "open_bump_cents", "no_basis_dropped"):
        assert binds[key] > 0, key
    assert binds["forward_prior_disallowed"] == 0
    assert binds["forward_drip_disallowed"] == 0
    assert binds["whole_partial_disallowed"] == 109
    assert binds["ira_blind_ira_disallowed"] == 0


def test_broken_rules_move_the_dollars_they_should(summary):
    rows = by_name(summary)
    stat = rows["statutory"]
    assert stat["net_taxable"] - rows["ignore"]["net_taxable"] == (
        stat["open_bump"] + stat["permanent"])
    assert rows["ira_blind"]["net_taxable"] == stat["net_taxable"] - stat["permanent"]
    assert rows["no_basis_add"]["net_taxable"] - rows["ignore"]["net_taxable"] == (
        rows["no_basis_add"]["disallowed"])
    assert stat["disallowed"] == stat["basis_added"] + stat["permanent"]
    assert stat["basis_added"] == stat["recovered"] + stat["open_bump"]


def test_the_summary_is_deterministic():
    again = run_bench()
    assert again["invariants"]["policy_runs"] == 8
    assert again["binds"] == run_bench()["binds"]
