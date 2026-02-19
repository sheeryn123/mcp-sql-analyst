"""SQL injection prevention: pattern detection, dangerous keyword detection."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class SanitizationResult:
    """Result of SQL sanitization check."""

    is_safe: bool
    threats: list[str] = field(default_factory=list)
    sanitized_sql: str = ""
    risk_level: str = "low"  # low, medium, high, critical


# Injection patterns organized by severity
INJECTION_PATTERNS: list[tuple[str, str, str]] = [
    # (pattern, description, severity)
    (r"'\s*OR\s+'1'\s*=\s*'1", "Classic OR injection", "critical"),
    (r"'\s*OR\s+1\s*=\s*1", "Numeric OR injection", "critical"),
    (r"'\s*;\s*DROP\s+TABLE", "DROP TABLE injection", "critical"),
    (r"'\s*;\s*DELETE\s+FROM", "DELETE injection", "critical"),
    (r"'\s*;\s*INSERT\s+INTO", "INSERT injection", "critical"),
    (r"'\s*;\s*UPDATE\s+\w+\s+SET", "UPDATE injection", "critical"),
    (r"UNION\s+ALL\s+SELECT", "UNION ALL SELECT injection", "high"),
    (r"UNION\s+SELECT", "UNION SELECT injection", "high"),
    (r"'\s*--", "Comment injection", "high"),
    (r"'\s*/\*", "Block comment injection", "high"),
    (r"SLEEP\s*\(\s*\d+\s*\)", "Time-based injection (SLEEP)", "high"),
    (r"BENCHMARK\s*\(", "Time-based injection (BENCHMARK)", "high"),
    (r"WAITFOR\s+DELAY", "Time-based injection (WAITFOR)", "high"),
    (r"LOAD_FILE\s*\(", "File access injection", "critical"),
    (r"INTO\s+OUTFILE", "File write injection", "critical"),
    (r"INTO\s+DUMPFILE", "File dump injection", "critical"),
    (r"EXEC\s*\(", "EXEC injection", "critical"),
    (r"xp_cmdshell", "Command shell injection", "critical"),
    (r"xp_regread", "Registry read injection", "critical"),
    (r"INFORMATION_SCHEMA\.\w+", "Schema enumeration", "medium"),
    (r"sys\.\w+", "System table access", "medium"),
    (r"pg_catalog\.\w+", "PG catalog access", "medium"),
    (r"0x[0-9a-fA-F]+", "Hex-encoded value", "low"),
    (r"CHAR\s*\(\s*\d+\s*\)", "CHAR encoding", "medium"),
    (r"CONCAT\s*\(", "String concatenation (potential obfuscation)", "low"),
]

# Keywords that indicate data modification
DANGEROUS_KEYWORDS = {
    "DROP", "DELETE", "TRUNCATE", "ALTER", "CREATE", "INSERT",
    "UPDATE", "REPLACE", "MERGE", "GRANT", "REVOKE", "EXEC",
    "EXECUTE", "SHUTDOWN", "KILL",
}

# Allowed SQL keywords for read operations
SAFE_DML = {"SELECT", "WITH", "EXPLAIN"}


class SQLSanitizer:
    """Detects SQL injection attempts and dangerous patterns."""

    def __init__(self, allow_writes: bool = False) -> None:
        self._allow_writes = allow_writes
        self._compiled_patterns = [
            (re.compile(p, re.IGNORECASE | re.DOTALL), desc, sev)
            for p, desc, sev in INJECTION_PATTERNS
        ]

    def check(self, sql: str) -> SanitizationResult:
        """Analyze SQL for injection patterns and dangerous keywords."""
        if not sql or not sql.strip():
            return SanitizationResult(
                is_safe=False,
                threats=["Empty SQL statement"],
                risk_level="low",
            )

        threats: list[str] = []
        max_severity = "low"
        severity_order = {"low": 0, "medium": 1, "high": 2, "critical": 3}

        for pattern, description, severity in self._compiled_patterns:
            if pattern.search(sql):
                threats.append(f"[{severity.upper()}] {description}")
                if severity_order.get(severity, 0) > severity_order.get(max_severity, 0):
                    max_severity = severity

        if not self._allow_writes:
            keyword_threats = self._check_dangerous_keywords(sql)
            threats.extend(keyword_threats)
            if keyword_threats:
                max_severity = "critical"

        semicolons = sql.count(";")
        if semicolons > 1:
            threats.append("[HIGH] Multiple semicolons detected — possible statement stacking")
            if severity_order.get(max_severity, 0) < severity_order["high"]:
                max_severity = "high"
        elif semicolons == 1 and not sql.strip().endswith(";"):
            threats.append("[HIGH] Semicolon in middle of query — possible injection")
            if severity_order.get(max_severity, 0) < severity_order["high"]:
                max_severity = "high"

        is_safe = len(threats) == 0

        return SanitizationResult(
            is_safe=is_safe,
            threats=threats,
            sanitized_sql=sql.strip().rstrip(";"),
            risk_level=max_severity,
        )

    def _check_dangerous_keywords(self, sql: str) -> list[str]:
        """Check for dangerous DML/DDL keywords in read-only mode."""
        threats: list[str] = []
        tokens = re.findall(r'\b[A-Z_]+\b', sql.upper())
        first_keyword = None
        for tok in tokens:
            if tok in SAFE_DML or tok in DANGEROUS_KEYWORDS:
                first_keyword = tok
                break

        if first_keyword and first_keyword in DANGEROUS_KEYWORDS:
            threats.append(
                f"[CRITICAL] Dangerous keyword '{first_keyword}' in read-only mode"
            )

        for token in tokens:
            if token in DANGEROUS_KEYWORDS and token != first_keyword:
                threats.append(
                    f"[CRITICAL] Dangerous keyword '{token}' detected"
                )
                break

        return threats

    def sanitize_identifier(self, identifier: str) -> str:
        """Sanitize a SQL identifier (table name, column name)."""
        cleaned = re.sub(r'[^a-zA-Z0-9_.]', '', identifier)
        if not cleaned:
            raise ValueError(f"Invalid identifier: {identifier!r}")
        if cleaned.upper() in DANGEROUS_KEYWORDS:
            raise ValueError(f"Identifier matches dangerous keyword: {identifier!r}")
        return cleaned

    def sanitize_value(self, value: str) -> str:
        """Escape a string value for safe use in SQL."""
        return value.replace("'", "''").replace("\\", "\\\\")
