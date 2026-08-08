from __future__ import annotations

import math

from offerpilot.bank.loader import cards_by_id, validate_cards


def test_bank_schema_and_coverage():
    result = validate_cards()
    assert result == {"valid": True, "count": 156, "counts": {"faang-swe":72,"quant":52,"behavioral":32}, "errors": []}


def test_numeric_answers_recompute_independently():
    cards = cards_by_id()
    expected = {
        "quant-001": 2/4,
        "quant-003": (0.01*0.9)/(0.01*0.9+0.99*0.05),
        "quant-004": 4*4+9,
        "quant-005": 1/3-1/4,
        "quant-006": 2/(2+3),
        "quant-010": 1/2,
        "quant-011": math.factorial(5)/(math.factorial(2)*math.factorial(2)),
        "quant-012": math.comb(52,5),
        "quant-013": math.comb(12,2),
        "quant-018": 5/36,
        "quant-020": 6,
        "quant-021": 4*(math.comb(13,5)-10)/math.comb(52,5),
    }
    for card_id, value in expected.items():
        assert math.isclose(cards[card_id]["numeric_answer"], value, rel_tol=1e-12, abs_tol=1e-12)

