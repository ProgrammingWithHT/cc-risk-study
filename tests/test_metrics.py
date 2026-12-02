import math

from ccrisk.metrics import maintainability_index, risk_level


def test_maintainability_index_matches_radon_formula():
    expected = 100 * (171 - 5.2 * math.log(100) - 0.23 * 1 - 16.2 * math.log(10)) / 171
    assert abs(maintainability_index(100, 1, 10, 0) - expected) < 1e-9


def test_maintainability_index_bounds():
    assert maintainability_index(0, 1, 10, 0) == 100.0
    assert 0.0 <= maintainability_index(1e9, 500, 1e5, 0) <= 100.0


def test_risk_thresholds():
    assert [risk_level(c) for c in (1, 10, 11, 20, 21)] == ["Low", "Low", "Medium", "Medium", "High"]
