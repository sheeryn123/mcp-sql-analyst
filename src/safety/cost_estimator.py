"""Query cost estimation: join counting, subquery detection, full scan detection."""

from __future__ import annotations

import logging
import re

from src.types import CostEstimate

logger = logging.getLogger(__name__)


class CostEstimator:
    """Estimates the computational cost of SQL queries."""

    def __init__(self, max_cost: float = 50.0) -> None:
        self._max_cost = max_cost

    def estimate(self, sql: str) -> CostEstimate:
        """Estimate the cost of a SQL query."""
        factors: list[dict[str, object]] = []
        total = 0.0
        upper = sql.upper()

        base_cost = 1.0
        factors.append({"factor": "base_cost", "score": base_cost, "detail": "Base query cost"})
        total += base_cost

        join_score = self._score_joins(upper)
        if join_score > 0:
            factors.append({
                "factor": "joins",
                "score": join_score,
                "detail": f"JOIN operations detected",
            })
            total += join_score

        subquery_score = self._score_subqueries(upper)
        if subquery_score > 0:
            factors.append({
                "factor": "subqueries",
                "score": subquery_score,
                "detail": "Nested subqueries detected",
            })
            total += subquery_score

        scan_score = self._score_full_scan(upper)
        if scan_score > 0:
            factors.append({
                "factor": "full_scan",
                "score": scan_score,
                "detail": "Potential full table scan (no WHERE clause)",
            })
            total += scan_score

        agg_score = self._score_aggregations(upper)
        if agg_score > 0:
            factors.append({
                "factor": "aggregations",
                "score": agg_score,
                "detail": "Aggregation functions detected",
            })
            total += agg_score

        sort_score = self._score_sorting(upper)
        if sort_score > 0:
            factors.append({
                "factor": "sorting",
                "score": sort_score,
                "detail": "ORDER BY detected",
            })
            total += sort_score

        grouping_score = self._score_grouping(upper)
        if grouping_score > 0:
            factors.append({
                "factor": "grouping",
                "score": grouping_score,
                "detail": "GROUP BY detected",
            })
            total += grouping_score

        distinct_score = self._score_distinct(upper)
        if distinct_score > 0:
            factors.append({
                "factor": "distinct",
                "score": distinct_score,
                "detail": "DISTINCT detected",
            })
            total += distinct_score

        union_score = self._score_unions(upper)
        if union_score > 0:
            factors.append({
                "factor": "unions",
                "score": union_score,
                "detail": "UNION detected",
            })
            total += union_score

        window_score = self._score_window_functions(upper)
        if window_score > 0:
            factors.append({
                "factor": "window_functions",
                "score": window_score,
                "detail": "Window functions detected",
            })
            total += window_score

        like_score = self._score_like_patterns(upper)
        if like_score > 0:
            factors.append({
                "factor": "like_patterns",
                "score": like_score,
                "detail": "LIKE pattern matching detected",
            })
            total += like_score

        is_acceptable = total <= self._max_cost
        if is_acceptable:
            recommendation = "Query cost is within acceptable limits."
        elif total <= self._max_cost * 1.5:
            recommendation = (
                "Query cost is elevated. Consider adding indexes or simplifying."
            )
        else:
            recommendation = (
                "Query cost is very high. Strongly recommend optimizing before execution."
            )

        return CostEstimate(
            total_score=round(total, 2),
            factors=factors,
            is_acceptable=is_acceptable,
            recommendation=recommendation,
        )

    def _score_joins(self, sql: str) -> float:
        count = len(re.findall(r'\bJOIN\b', sql))
        if count == 0:
            return 0.0
        return count * 5.0

    def _score_subqueries(self, sql: str) -> float:
        count = sql.count("SELECT") - 1
        if count <= 0:
            return 0.0
        return count * 8.0

    def _score_full_scan(self, sql: str) -> float:
        if "SELECT" in sql and "WHERE" not in sql and "LIMIT" not in sql:
            return 10.0
        return 0.0

    def _score_aggregations(self, sql: str) -> float:
        agg_funcs = ["COUNT(", "SUM(", "AVG(", "MIN(", "MAX("]
        count = sum(sql.count(f) for f in agg_funcs)
        if count == 0:
            return 0.0
        return count * 2.0

    def _score_sorting(self, sql: str) -> float:
        if "ORDER BY" in sql:
            return 3.0
        return 0.0

    def _score_grouping(self, sql: str) -> float:
        score = 0.0
        if "GROUP BY" in sql:
            score += 3.0
        if "HAVING" in sql:
            score += 4.0
        return score

    def _score_distinct(self, sql: str) -> float:
        if "DISTINCT" in sql:
            return 3.0
        return 0.0

    def _score_unions(self, sql: str) -> float:
        count = sql.count("UNION")
        if count == 0:
            return 0.0
        return count * 6.0

    def _score_window_functions(self, sql: str) -> float:
        window_indicators = ["ROW_NUMBER(", "RANK(", "DENSE_RANK(", "NTILE(", "OVER("]
        count = sum(1 for w in window_indicators if w in sql)
        if count == 0:
            return 0.0
        return count * 4.0

    def _score_like_patterns(self, sql: str) -> float:
        count = sql.count("LIKE")
        if count == 0:
            return 0.0
        leading_wildcard = len(re.findall(r"LIKE\s+'%", sql))
        return count * 2.0 + leading_wildcard * 3.0
