import numpy as np
import pandas as pd
import pytest

from hs.models.mcgill_validation import agreement, tab_style_mask


def test_tab_style_keeps_first_section_instance_and_first_repeat():
    ch = pd.DataFrame({
        "id":             [1, 1, 1, 1, 1, 1, 1],
        "section_letter": ["A", "B", "B", "B", "A", "C", "C"],
        "section_idx":    [0, 1, 1, 2, 3, 4, 4],
        "repeat_idx":     [0, 0, 1, 0, 0, 0, 1],
    })  # fmt: skip
    # A(0) kept; B(1) first pass kept, its xN repeat dropped; B(2) and A(3) are repeats;
    # C(4) first pass kept
    assert tab_style_mask(ch).tolist() == [True, True, False, False, False, True, False]


def test_agreement_reports_bias_and_limits():
    rng = np.random.default_rng(0)
    n = 400
    mc = rng.normal(2.5, 0.8, n)
    tab = mc - 0.2 + rng.normal(0, 0.3, n)  # tabs read 0.2 lower, with noise
    rows = []
    for v in ("expert", "est_key", "tab_style"):
        rows.append(pd.DataFrame({"version": v, "mcgill_id": range(n),
                                  "stm_w_tab": tab, "stm_w_mc": mc}))  # fmt: skip
    m = pd.concat(rows)
    for other in ["distinct_w", "loop_coverage", "nondiatonic_share",
                  "nondiatonic_excl_borrowed", "extended_share", "conv_surprisal"]:  # fmt: skip
        m[f"{other}_tab"] = m["stm_w_tab"]
        m[f"{other}_mc"] = m["stm_w_mc"]
    a = agreement(m).set_index(["version", "measure"]).loc[("est_key", "stm_w")]
    assert a["mean_diff"] == pytest.approx(-0.2, abs=0.05)
    assert a["pearson"] > 0.9
    assert a["loa_lo"] < a["mean_diff"] < a["loa_hi"]
    assert a["loa_hi"] - a["loa_lo"] == pytest.approx(4 * 1.96 * 0.3 / 2, rel=0.15)
