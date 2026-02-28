"""Tests for anomaly detection methods."""

from __future__ import annotations

from src.analytics.anomaly import AnomalyDetector
from src.types import AnomalyMethod


class TestZScoreDetection:
    """Tests for z-score based anomaly detection."""

    def test_detects_obvious_outlier(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, 11, 12, 10, 11, 13, 10, 12, 11, 100]
        result = anomaly_detector.detect("col", values, AnomalyMethod.ZSCORE)
        assert result.anomaly_count >= 1
        anomaly_values = [a["value"] for a in result.anomalies]
        assert 100 in anomaly_values

    def test_no_anomalies_in_uniform_data(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, 11, 10, 11, 10, 11, 10, 11]
        result = anomaly_detector.detect("col", values, AnomalyMethod.ZSCORE)
        assert result.anomaly_count == 0

    def test_custom_threshold(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, 11, 12, 10, 11, 13, 10, 12, 11, 20]
        strict = anomaly_detector.detect("col", values, AnomalyMethod.ZSCORE, threshold=1.5)
        lenient = anomaly_detector.detect("col", values, AnomalyMethod.ZSCORE, threshold=5.0)
        assert strict.anomaly_count >= lenient.anomaly_count

    def test_handles_nulls(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, None, 12, None, 100, 11]
        result = anomaly_detector.detect("col", values, AnomalyMethod.ZSCORE)
        assert result.total_count == 6

    def test_insufficient_data(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, 11]
        result = anomaly_detector.detect("col", values, AnomalyMethod.ZSCORE)
        assert result.anomaly_count == 0


class TestIQRDetection:
    """Tests for IQR-based anomaly detection."""

    def test_detects_outlier(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, 11, 12, 10, 11, 13, 10, 12, 11, 100]
        result = anomaly_detector.detect("col", values, AnomalyMethod.IQR)
        assert result.anomaly_count >= 1

    def test_direction_label(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, 11, 12, 10, 11, 13, 10, 12, 11, 100]
        result = anomaly_detector.detect("col", values, AnomalyMethod.IQR)
        if result.anomalies:
            assert result.anomalies[0]["direction"] in ("above", "below")

    def test_bounds_present(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, 11, 12, 10, 11, 13, 10, 12, 11, 100]
        result = anomaly_detector.detect("col", values, AnomalyMethod.IQR)
        if result.anomalies:
            assert "lower_bound" in result.anomalies[0]
            assert "upper_bound" in result.anomalies[0]


class TestIsolationForest:
    """Tests for Isolation Forest anomaly detection."""

    def test_detects_outlier(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, 11, 12, 10, 11, 13, 10, 12, 11, 10, 11, 12, 10, 11, 13, 100]
        result = anomaly_detector.detect("col", values, AnomalyMethod.ISOLATION_FOREST)
        assert result.anomaly_count >= 1

    def test_anomaly_score_present(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, 11, 12, 10, 11, 13, 10, 12, 11, 10, 11, 12, 10, 11, 13, 100]
        result = anomaly_detector.detect("col", values, AnomalyMethod.ISOLATION_FOREST)
        if result.anomalies:
            assert "anomaly_score" in result.anomalies[0]


class TestAllMethods:
    """Tests for running all detection methods."""

    def test_detect_all(self, anomaly_detector: AnomalyDetector) -> None:
        values = [10, 11, 12, 10, 11, 13, 10, 12, 11, 100]
        results = anomaly_detector.detect_all_methods("col", values)
        assert len(results) == 3
        methods = {r.method for r in results}
        assert "zscore" in methods
        assert "iqr" in methods
        assert "isolation_forest" in methods
