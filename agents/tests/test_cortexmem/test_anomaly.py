"""Tests for AnomalyDetector (TDD)."""

import pytest

from cortexmem.anomaly import AnomalyDetector


def test_compute_zscores_identical():
    vectors = [[1.0, 0.0], [1.0, 0.0], [1.0, 0.0]]
    z = AnomalyDetector.compute_zscores(vectors)
    assert all(score == pytest.approx(0.0) for score in z)


def test_flag_outliers_detects_outlier():
    docs = [
        {"embedding": [1.0, 0.0]},
        {"embedding": [1.0, 0.0]},
        {"embedding": [1.0, 0.0]},
        {"embedding": [10.0, 10.0]},  # outlier
    ]
    result = AnomalyDetector.flag_outliers(docs)
    outlier_flags = [r.get("_is_outlier", False) for r in result]
    assert outlier_flags.count(True) == 1
    assert outlier_flags[-1] is True


def test_flag_outliers_empty():
    assert AnomalyDetector.flag_outliers([]) == []


def test_flag_outliers_single_doc():
    docs = [{"embedding": [1.0, 0.0]}]
    result = AnomalyDetector.flag_outliers(docs)
    assert "_is_outlier" not in result[0]
