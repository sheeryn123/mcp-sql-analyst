"""Statistical analysis: mean, median, std, quartiles, correlation, distribution."""

from __future__ import annotations

import logging
from collections import Counter
from typing import Any

import numpy as np

from src.types import ColumnStatistics, CorrelationResult, TableStatistics

logger = logging.getLogger(__name__)


class StatisticsEngine:
    """Computes statistical measures over query result data."""

    def compute_column_stats(
        self,
        column_name: str,
        values: list[Any],
        data_type: str = "unknown",
    ) -> ColumnStatistics:
        """Compute statistics for a single column."""
        total = len(values)
        null_count = sum(1 for v in values if v is None)
        non_null = [v for v in values if v is not None]
        unique_count = len(set(str(v) for v in non_null))

        stats = ColumnStatistics(
            column_name=column_name,
            data_type=data_type,
            count=total,
            null_count=null_count,
            null_percentage=round((null_count / total * 100) if total > 0 else 0, 2),
            unique_count=unique_count,
            unique_percentage=round((unique_count / total * 100) if total > 0 else 0, 2),
        )

        numeric = self._extract_numeric(non_null)
        if numeric:
            arr = np.array(numeric, dtype=float)
            stats.mean = round(float(np.mean(arr)), 4)
            stats.median = round(float(np.median(arr)), 4)
            stats.std_dev = round(float(np.std(arr, ddof=1)), 4) if len(arr) > 1 else 0.0
            stats.min_value = float(np.min(arr))
            stats.max_value = float(np.max(arr))
            stats.q1 = round(float(np.percentile(arr, 25)), 4)
            stats.q3 = round(float(np.percentile(arr, 75)), 4)
        elif non_null:
            sorted_vals = sorted(str(v) for v in non_null)
            stats.min_value = sorted_vals[0]
            stats.max_value = sorted_vals[-1]

        counter = Counter(str(v) for v in non_null)
        most_common = counter.most_common(10)
        stats.most_common = [
            {"value": val, "count": cnt, "percentage": round(cnt / total * 100, 2)}
            for val, cnt in most_common
        ] if total > 0 else []

        return stats

    def compute_table_stats(
        self,
        table_name: str,
        columns: list[str],
        rows: list[list[Any]],
    ) -> TableStatistics:
        """Compute statistics for all columns in a result set."""
        col_stats: list[ColumnStatistics] = []
        for i, col_name in enumerate(columns):
            values = [row[i] for row in rows]
            col_stats.append(self.compute_column_stats(col_name, values))

        return TableStatistics(
            table_name=table_name,
            row_count=len(rows),
            column_count=len(columns),
            columns=col_stats,
        )

    def compute_correlation(
        self,
        col_a_name: str,
        col_a_values: list[Any],
        col_b_name: str,
        col_b_values: list[Any],
    ) -> CorrelationResult:
        """Compute Pearson correlation between two columns."""
        pairs = [
            (a, b) for a, b in zip(col_a_values, col_b_values)
            if a is not None and b is not None
        ]
        if len(pairs) < 2:
            return CorrelationResult(
                column_a=col_a_name,
                column_b=col_b_name,
                correlation=0.0,
                strength="insufficient_data",
            )

        numeric_pairs = []
        for a, b in pairs:
            try:
                numeric_pairs.append((float(a), float(b)))
            except (ValueError, TypeError):
                continue

        if len(numeric_pairs) < 2:
            return CorrelationResult(
                column_a=col_a_name,
                column_b=col_b_name,
                correlation=0.0,
                strength="non_numeric",
            )

        a_arr = np.array([p[0] for p in numeric_pairs])
        b_arr = np.array([p[1] for p in numeric_pairs])

        corr_matrix = np.corrcoef(a_arr, b_arr)
        corr = float(corr_matrix[0, 1])

        if np.isnan(corr):
            corr = 0.0

        abs_corr = abs(corr)
        if abs_corr < 0.3:
            strength = "weak"
        elif abs_corr < 0.7:
            strength = "moderate"
        else:
            strength = "strong"

        return CorrelationResult(
            column_a=col_a_name,
            column_b=col_b_name,
            correlation=round(corr, 4),
            strength=strength,
        )

    def compute_all_correlations(
        self,
        columns: list[str],
        rows: list[list[Any]],
    ) -> list[CorrelationResult]:
        """Compute correlations between all numeric column pairs."""
        numeric_indices: list[int] = []
        for i in range(len(columns)):
            vals = [row[i] for row in rows if row[i] is not None]
            if self._extract_numeric(vals):
                numeric_indices.append(i)

        results: list[CorrelationResult] = []
        for i_idx, a_idx in enumerate(numeric_indices):
            for b_idx in numeric_indices[i_idx + 1:]:
                a_vals = [row[a_idx] for row in rows]
                b_vals = [row[b_idx] for row in rows]
                result = self.compute_correlation(columns[a_idx], a_vals, columns[b_idx], b_vals)
                results.append(result)

        return results

    def compute_distribution(self, values: list[Any], bins: int = 10) -> dict[str, Any]:
        """Compute frequency distribution of values."""
        non_null = [v for v in values if v is not None]
        if not non_null:
            return {"bins": [], "counts": [], "type": "empty"}

        numeric = self._extract_numeric(non_null)
        if numeric:
            arr = np.array(numeric, dtype=float)
            counts, bin_edges = np.histogram(arr, bins=bins)
            return {
                "bins": [
                    f"{bin_edges[i]:.2f}-{bin_edges[i+1]:.2f}"
                    for i in range(len(counts))
                ],
                "counts": counts.tolist(),
                "type": "numeric",
                "min": float(arr.min()),
                "max": float(arr.max()),
                "mean": float(arr.mean()),
            }
        else:
            counter = Counter(str(v) for v in non_null)
            sorted_items = counter.most_common(bins)
            return {
                "bins": [item[0] for item in sorted_items],
                "counts": [item[1] for item in sorted_items],
                "type": "categorical",
                "total_categories": len(counter),
            }

    def _extract_numeric(self, values: list[Any]) -> list[float]:
        """Extract numeric values from a list, returning only valid numbers."""
        numeric: list[float] = []
        for v in values:
            if v is None:
                continue
            try:
                numeric.append(float(v))
            except (ValueError, TypeError):
                continue
        return numeric
