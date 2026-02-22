"""Anomaly detection: z-score method, IQR method, isolation forest."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

from src.types import AnomalyMethod, AnomalyResult

logger = logging.getLogger(__name__)


class AnomalyDetector:
    """Detects anomalies in numeric data using multiple methods."""

    def detect(
        self,
        column_name: str,
        values: list[Any],
        method: AnomalyMethod = AnomalyMethod.ZSCORE,
        threshold: float | None = None,
    ) -> AnomalyResult:
        """Detect anomalies using the specified method."""
        numeric, original_indices = self._extract_numeric_with_indices(values)

        if len(numeric) < 3:
            return AnomalyResult(
                column_name=column_name,
                method=method.value,
                anomaly_count=0,
                total_count=len(values),
                anomaly_percentage=0.0,
                anomalies=[],
                threshold=threshold or 0.0,
            )

        handler = {
            AnomalyMethod.ZSCORE: self._detect_zscore,
            AnomalyMethod.IQR: self._detect_iqr,
            AnomalyMethod.ISOLATION_FOREST: self._detect_isolation_forest,
        }[method]

        return handler(column_name, numeric, original_indices, len(values), threshold)

    def detect_all_methods(
        self,
        column_name: str,
        values: list[Any],
    ) -> list[AnomalyResult]:
        """Run all anomaly detection methods and return results."""
        results: list[AnomalyResult] = []
        for method in AnomalyMethod:
            result = self.detect(column_name, values, method)
            results.append(result)
        return results

    def _detect_zscore(
        self,
        column_name: str,
        numeric: list[float],
        indices: list[int],
        total: int,
        threshold: float | None,
    ) -> AnomalyResult:
        """Detect anomalies using z-score method."""
        z_threshold = threshold if threshold is not None else 3.0
        arr = np.array(numeric)
        mean = float(np.mean(arr))
        std = float(np.std(arr, ddof=1))

        if std == 0:
            return AnomalyResult(
                column_name=column_name,
                method="zscore",
                anomaly_count=0,
                total_count=total,
                anomaly_percentage=0.0,
                anomalies=[],
                threshold=z_threshold,
            )

        z_scores = np.abs((arr - mean) / std)
        anomaly_mask = z_scores > z_threshold

        anomalies: list[dict[str, Any]] = []
        for i, is_anomaly in enumerate(anomaly_mask):
            if is_anomaly:
                anomalies.append({
                    "index": indices[i],
                    "value": numeric[i],
                    "z_score": round(float(z_scores[i]), 4),
                    "deviation": round(abs(numeric[i] - mean), 4),
                })

        anomaly_count = len(anomalies)
        return AnomalyResult(
            column_name=column_name,
            method="zscore",
            anomaly_count=anomaly_count,
            total_count=total,
            anomaly_percentage=round(anomaly_count / total * 100, 2) if total > 0 else 0.0,
            anomalies=anomalies,
            threshold=z_threshold,
        )

    def _detect_iqr(
        self,
        column_name: str,
        numeric: list[float],
        indices: list[int],
        total: int,
        threshold: float | None,
    ) -> AnomalyResult:
        """Detect anomalies using IQR (Interquartile Range) method."""
        iqr_multiplier = threshold if threshold is not None else 1.5
        arr = np.array(numeric)
        q1 = float(np.percentile(arr, 25))
        q3 = float(np.percentile(arr, 75))
        iqr = q3 - q1

        lower_bound = q1 - iqr_multiplier * iqr
        upper_bound = q3 + iqr_multiplier * iqr

        anomalies: list[dict[str, Any]] = []
        for i, val in enumerate(numeric):
            if val < lower_bound or val > upper_bound:
                anomalies.append({
                    "index": indices[i],
                    "value": val,
                    "lower_bound": round(lower_bound, 4),
                    "upper_bound": round(upper_bound, 4),
                    "direction": "below" if val < lower_bound else "above",
                })

        anomaly_count = len(anomalies)
        return AnomalyResult(
            column_name=column_name,
            method="iqr",
            anomaly_count=anomaly_count,
            total_count=total,
            anomaly_percentage=round(anomaly_count / total * 100, 2) if total > 0 else 0.0,
            anomalies=anomalies,
            threshold=iqr_multiplier,
        )

    def _detect_isolation_forest(
        self,
        column_name: str,
        numeric: list[float],
        indices: list[int],
        total: int,
        threshold: float | None,
    ) -> AnomalyResult:
        """Detect anomalies using Isolation Forest algorithm."""
        contamination = threshold if threshold is not None else 0.05
        contamination = max(0.01, min(contamination, 0.5))

        try:
            from sklearn.ensemble import IsolationForest
        except ImportError:
            logger.warning("scikit-learn not available, falling back to z-score")
            return self._detect_zscore(column_name, numeric, indices, total, 3.0)

        arr = np.array(numeric).reshape(-1, 1)

        model = IsolationForest(
            contamination=contamination,
            random_state=42,
            n_estimators=100,
        )
        predictions = model.fit_predict(arr)
        scores = model.decision_function(arr)

        anomalies: list[dict[str, Any]] = []
        for i, pred in enumerate(predictions):
            if pred == -1:
                anomalies.append({
                    "index": indices[i],
                    "value": numeric[i],
                    "anomaly_score": round(float(scores[i]), 4),
                })

        anomaly_count = len(anomalies)
        return AnomalyResult(
            column_name=column_name,
            method="isolation_forest",
            anomaly_count=anomaly_count,
            total_count=total,
            anomaly_percentage=round(anomaly_count / total * 100, 2) if total > 0 else 0.0,
            anomalies=anomalies,
            threshold=contamination,
        )

    def _extract_numeric_with_indices(
        self, values: list[Any]
    ) -> tuple[list[float], list[int]]:
        """Extract numeric values and their original indices."""
        numeric: list[float] = []
        indices: list[int] = []
        for i, v in enumerate(values):
            if v is None:
                continue
            try:
                numeric.append(float(v))
                indices.append(i)
            except (ValueError, TypeError):
                continue
        return numeric, indices
