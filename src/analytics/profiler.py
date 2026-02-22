"""Data profiling: completeness, uniqueness, value distribution, type inference."""

from __future__ import annotations

import logging
import re
from collections import Counter
from typing import Any

import numpy as np

from src.types import ColumnProfile, TableProfile

logger = logging.getLogger(__name__)


# Regex patterns for type inference
_EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")
_URL_RE = re.compile(r"^https?://\S+$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[\sT]\d{2}:\d{2}")
_PHONE_RE = re.compile(r"^[\+]?[\d\s\-().]{7,20}$")
_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)
_IP_RE = re.compile(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$")
_BOOL_VALUES = {"true", "false", "0", "1", "yes", "no", "t", "f", "y", "n"}


class DataProfiler:
    """Profiles data columns for quality assessment."""

    def profile_table(
        self,
        table_name: str,
        columns: list[str],
        rows: list[list[Any]],
        data_types: list[str] | None = None,
    ) -> TableProfile:
        """Profile all columns in a result set."""
        if data_types is None:
            data_types = ["unknown"] * len(columns)

        col_profiles: list[ColumnProfile] = []
        for i, col_name in enumerate(columns):
            values = [row[i] for row in rows]
            dtype = data_types[i] if i < len(data_types) else "unknown"
            profile = self.profile_column(col_name, values, dtype)
            col_profiles.append(profile)

        return TableProfile(
            table_name=table_name,
            row_count=len(rows),
            column_count=len(columns),
            columns=col_profiles,
        )

    def profile_column(
        self,
        column_name: str,
        values: list[Any],
        data_type: str = "unknown",
    ) -> ColumnProfile:
        """Profile a single column."""
        total = len(values)
        if total == 0:
            return ColumnProfile(
                column_name=column_name,
                data_type=data_type,
                inferred_type="empty",
            )

        null_count = sum(1 for v in values if v is None or (isinstance(v, str) and v.strip() == ""))
        non_null = [v for v in values if v is not None and not (isinstance(v, str) and v.strip() == "")]
        unique_count = len(set(str(v) for v in non_null))

        completeness = (total - null_count) / total if total > 0 else 0.0
        uniqueness = unique_count / len(non_null) if non_null else 0.0

        inferred_type = self._infer_type(non_null)

        profile = ColumnProfile(
            column_name=column_name,
            data_type=data_type,
            inferred_type=inferred_type,
            completeness=round(completeness, 4),
            uniqueness=round(uniqueness, 4),
            count=total,
            null_count=null_count,
            unique_count=unique_count,
        )

        numeric = self._try_numeric(non_null)
        if numeric is not None:
            profile.min_value = float(np.min(numeric))
            profile.max_value = float(np.max(numeric))
            profile.mean = round(float(np.mean(numeric)), 4)
            profile.std_dev = round(float(np.std(numeric, ddof=1)), 4) if len(numeric) > 1 else 0.0
        elif non_null:
            str_vals = sorted(str(v) for v in non_null)
            profile.min_value = str_vals[0]
            profile.max_value = str_vals[-1]

        counter = Counter(str(v) for v in non_null)
        profile.top_values = [
            {"value": val, "count": cnt, "percentage": round(cnt / total * 100, 2)}
            for val, cnt in counter.most_common(10)
        ]

        if inferred_type in ("email", "phone", "url", "uuid", "ip_address", "date", "datetime"):
            profile.pattern_match = inferred_type

        return profile

    def _infer_type(self, values: list[Any]) -> str:
        """Infer the semantic type of values."""
        if not values:
            return "empty"

        sample = values[:200]

        if all(isinstance(v, bool) for v in sample):
            return "boolean"
        if all(isinstance(v, int) for v in sample):
            return "integer"
        if all(isinstance(v, (int, float)) for v in sample):
            return "float"

        str_sample = [str(v) for v in sample]

        int_count = sum(1 for s in str_sample if self._is_integer(s))
        if int_count / len(str_sample) > 0.9:
            return "integer"

        float_count = sum(1 for s in str_sample if self._is_float(s))
        if float_count / len(str_sample) > 0.9:
            return "float"

        bool_count = sum(1 for s in str_sample if s.lower() in _BOOL_VALUES)
        if bool_count / len(str_sample) > 0.9:
            return "boolean"

        uuid_count = sum(1 for s in str_sample if _UUID_RE.match(s))
        if uuid_count / len(str_sample) > 0.8:
            return "uuid"

        email_count = sum(1 for s in str_sample if _EMAIL_RE.match(s))
        if email_count / len(str_sample) > 0.8:
            return "email"

        url_count = sum(1 for s in str_sample if _URL_RE.match(s))
        if url_count / len(str_sample) > 0.8:
            return "url"

        datetime_count = sum(1 for s in str_sample if _DATETIME_RE.match(s))
        if datetime_count / len(str_sample) > 0.8:
            return "datetime"

        date_count = sum(1 for s in str_sample if _DATE_RE.match(s))
        if date_count / len(str_sample) > 0.8:
            return "date"

        phone_count = sum(1 for s in str_sample if _PHONE_RE.match(s))
        if phone_count / len(str_sample) > 0.8:
            return "phone"

        ip_count = sum(1 for s in str_sample if _IP_RE.match(s))
        if ip_count / len(str_sample) > 0.8:
            return "ip_address"

        lengths = [len(s) for s in str_sample]
        avg_len = sum(lengths) / len(lengths)
        if avg_len > 100:
            return "text"

        return "string"

    def _is_integer(self, s: str) -> bool:
        try:
            int(s)
            return True
        except (ValueError, TypeError):
            return False

    def _is_float(self, s: str) -> bool:
        try:
            float(s)
            return "." in s
        except (ValueError, TypeError):
            return False

    def _try_numeric(self, values: list[Any]) -> np.ndarray | None:
        """Try to convert values to a numeric array."""
        numeric: list[float] = []
        for v in values:
            try:
                numeric.append(float(v))
            except (ValueError, TypeError):
                return None
        return np.array(numeric) if numeric else None

    def assess_quality(
        self,
        table_name: str,
        columns: list[str],
        rows: list[list[Any]],
    ) -> dict[str, Any]:
        """Assess overall data quality of a result set."""
        profile = self.profile_table(table_name, columns, rows)

        total_cells = profile.row_count * profile.column_count
        total_nulls = sum(c.null_count for c in profile.columns)
        overall_completeness = (total_cells - total_nulls) / total_cells if total_cells > 0 else 0

        low_completeness_cols = [
            c.column_name for c in profile.columns if c.completeness < 0.8
        ]
        low_uniqueness_cols = [
            c.column_name for c in profile.columns
            if c.uniqueness < 0.01 and c.count > 10
        ]
        high_uniqueness_cols = [
            c.column_name for c in profile.columns
            if c.uniqueness > 0.99 and c.count > 10
        ]

        quality_score = overall_completeness * 100
        if low_completeness_cols:
            quality_score -= len(low_completeness_cols) * 5

        return {
            "table_name": table_name,
            "quality_score": round(max(quality_score, 0), 1),
            "overall_completeness": round(overall_completeness, 4),
            "row_count": profile.row_count,
            "column_count": profile.column_count,
            "low_completeness_columns": low_completeness_cols,
            "constant_columns": low_uniqueness_cols,
            "potential_id_columns": high_uniqueness_cols,
        }
