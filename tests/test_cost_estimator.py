"""Tests for query cost estimation."""

from __future__ import annotations

from src.safety.cost_estimator import CostEstimator


class TestCostEstimator:
    """Tests for query cost scoring."""

    def test_simple_query_low_cost(self, cost_estimator: CostEstimator) -> None:
        result = cost_estimator.estimate("SELECT * FROM users WHERE id = 1")
        assert result.total_score < 10
        assert result.is_acceptable

    def test_join_increases_cost(self, cost_estimator: CostEstimator) -> None:
        simple = cost_estimator.estimate("SELECT * FROM users WHERE id = 1")
        with_join = cost_estimator.estimate(
            "SELECT * FROM users u JOIN orders o ON u.id = o.user_id WHERE u.id = 1"
        )
        assert with_join.total_score > simple.total_score

    def test_subquery_increases_cost(self, cost_estimator: CostEstimator) -> None:
        result = cost_estimator.estimate(
            "SELECT * FROM users WHERE id IN (SELECT user_id FROM orders)"
        )
        assert result.total_score > 5

    def test_full_scan_penalty(self, cost_estimator: CostEstimator) -> None:
        result = cost_estimator.estimate("SELECT * FROM users")
        factors = {f["factor"]: f["score"] for f in result.factors}
        assert "full_scan" in factors

    def test_aggregation_cost(self, cost_estimator: CostEstimator) -> None:
        result = cost_estimator.estimate(
            "SELECT category_id, COUNT(*), AVG(price), SUM(stock_quantity) "
            "FROM products GROUP BY category_id"
        )
        factors = {f["factor"]: f["score"] for f in result.factors}
        assert "aggregations" in factors
        assert "grouping" in factors

    def test_window_function_cost(self, cost_estimator: CostEstimator) -> None:
        result = cost_estimator.estimate(
            "SELECT *, ROW_NUMBER() OVER(PARTITION BY category_id ORDER BY price) FROM products"
        )
        factors = {f["factor"]: f["score"] for f in result.factors}
        assert "window_functions" in factors

    def test_union_cost(self, cost_estimator: CostEstimator) -> None:
        result = cost_estimator.estimate(
            "SELECT name FROM users UNION SELECT name FROM products"
        )
        factors = {f["factor"]: f["score"] for f in result.factors}
        assert "unions" in factors

    def test_like_with_leading_wildcard(self, cost_estimator: CostEstimator) -> None:
        result = cost_estimator.estimate(
            "SELECT * FROM users WHERE email LIKE '%@gmail.com'"
        )
        factors = {f["factor"]: f["score"] for f in result.factors}
        assert "like_patterns" in factors

    def test_high_cost_not_acceptable(self) -> None:
        estimator = CostEstimator(max_cost=5.0)
        result = estimator.estimate(
            "SELECT * FROM users u "
            "JOIN orders o ON u.id = o.user_id "
            "JOIN order_items oi ON o.id = oi.order_id "
            "JOIN products p ON oi.product_id = p.id"
        )
        assert not result.is_acceptable

    def test_recommendation_message(self, cost_estimator: CostEstimator) -> None:
        result = cost_estimator.estimate("SELECT * FROM users WHERE id = 1")
        assert result.recommendation
