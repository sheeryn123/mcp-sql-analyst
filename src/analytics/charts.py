"""Chart generation with matplotlib: 6 chart types with styling and auto-labeling."""

from __future__ import annotations

import hashlib
import logging
import time
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from src.config import ChartSettings
from src.types import ChartConfig, ChartResult, ChartType

logger = logging.getLogger(__name__)

# Color palettes
PALETTES: dict[str, list[str]] = {
    "viridis": ["#440154", "#31688e", "#35b779", "#fde725", "#482878", "#21918c"],
    "pastel": ["#AEC6CF", "#FFB347", "#B39EB5", "#FF6961", "#77DD77", "#FDFD96"],
    "bold": ["#e6194b", "#3cb44b", "#ffe119", "#4363d8", "#f58231", "#911eb4"],
    "ocean": ["#023e8a", "#0077b6", "#0096c7", "#00b4d8", "#48cae4", "#90e0ef"],
    "earth": ["#606c38", "#283618", "#dda15e", "#bc6c25", "#fefae0", "#6b705c"],
}


class ChartGenerator:
    """Generates charts from query result data."""

    def __init__(self, settings: ChartSettings) -> None:
        self._settings = settings
        self._output_dir = settings.ensure_output_dir()

    def generate(
        self,
        config: ChartConfig,
        columns: list[str],
        rows: list[list[Any]],
    ) -> ChartResult:
        """Generate a chart based on config and data."""
        if not rows:
            raise ChartGenerationError("No data to chart")
        if not columns:
            raise ChartGenerationError("No column information available")

        chart_type = config.chart_type

        fig, ax = plt.subplots(figsize=(config.width, config.height))

        palette = PALETTES.get(config.color_scheme, PALETTES["viridis"])

        handler = {
            ChartType.BAR: self._draw_bar,
            ChartType.LINE: self._draw_line,
            ChartType.PIE: self._draw_pie,
            ChartType.SCATTER: self._draw_scatter,
            ChartType.HISTOGRAM: self._draw_histogram,
            ChartType.HEATMAP: self._draw_heatmap,
        }.get(chart_type)

        if handler is None:
            raise ChartGenerationError(f"Unsupported chart type: {chart_type}")

        handler(ax, config, columns, rows, palette)

        ax.set_title(config.title, fontsize=14, fontweight="bold", pad=15)
        if config.show_grid and chart_type not in (ChartType.PIE, ChartType.HEATMAP):
            ax.grid(True, alpha=0.3, linestyle="--")
        if chart_type not in (ChartType.PIE,):
            ax.set_xlabel(config.x_label or self._resolve_label(config.x_column, columns, 0),
                          fontsize=11)
            ax.set_ylabel(config.y_label or self._resolve_label(config.y_column, columns, 1),
                          fontsize=11)

        plt.tight_layout()

        file_path = self._save_chart(fig, config.title)
        plt.close(fig)

        return ChartResult(
            file_path=str(file_path),
            chart_type=chart_type.value,
            title=config.title,
        )

    def _draw_bar(
        self,
        ax: plt.Axes,
        config: ChartConfig,
        columns: list[str],
        rows: list[list[Any]],
        palette: list[str],
    ) -> None:
        x_idx = self._col_index(config.x_column, columns, 0)
        y_idx = self._col_index(config.y_column, columns, 1)

        labels = [str(r[x_idx]) for r in rows]
        values = [self._to_float(r[y_idx]) for r in rows]

        colors = [palette[i % len(palette)] for i in range(len(labels))]
        bars = ax.bar(labels, values, color=colors, edgecolor="white", linewidth=0.5)

        for bar, val in zip(bars, values):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height(),
                f"{val:,.1f}" if isinstance(val, float) else str(val),
                ha="center", va="bottom", fontsize=8,
            )

        if len(labels) > 6:
            ax.tick_params(axis="x", rotation=45)
            plt.setp(ax.get_xticklabels(), ha="right")

    def _draw_line(
        self,
        ax: plt.Axes,
        config: ChartConfig,
        columns: list[str],
        rows: list[list[Any]],
        palette: list[str],
    ) -> None:
        x_idx = self._col_index(config.x_column, columns, 0)
        y_idx = self._col_index(config.y_column, columns, 1)

        x_vals = [str(r[x_idx]) for r in rows]
        y_vals = [self._to_float(r[y_idx]) for r in rows]

        ax.plot(x_vals, y_vals, color=palette[0], linewidth=2, marker="o", markersize=4)
        ax.fill_between(range(len(y_vals)), y_vals, alpha=0.1, color=palette[0])

        if len(x_vals) > 8:
            ax.tick_params(axis="x", rotation=45)
            plt.setp(ax.get_xticklabels(), ha="right")

    def _draw_pie(
        self,
        ax: plt.Axes,
        config: ChartConfig,
        columns: list[str],
        rows: list[list[Any]],
        palette: list[str],
    ) -> None:
        x_idx = self._col_index(config.x_column, columns, 0)
        y_idx = self._col_index(config.y_column, columns, 1)

        labels = [str(r[x_idx]) for r in rows]
        values = [self._to_float(r[y_idx]) for r in rows]

        colors = [palette[i % len(palette)] for i in range(len(labels))]
        wedges, texts, autotexts = ax.pie(
            values,
            labels=labels,
            colors=colors,
            autopct="%1.1f%%",
            startangle=90,
            pctdistance=0.85,
        )
        for text in autotexts:
            text.set_fontsize(8)
        if config.show_legend:
            ax.legend(wedges, labels, loc="center left", bbox_to_anchor=(1, 0.5), fontsize=9)

    def _draw_scatter(
        self,
        ax: plt.Axes,
        config: ChartConfig,
        columns: list[str],
        rows: list[list[Any]],
        palette: list[str],
    ) -> None:
        x_idx = self._col_index(config.x_column, columns, 0)
        y_idx = self._col_index(config.y_column, columns, 1)

        x_vals = [self._to_float(r[x_idx]) for r in rows]
        y_vals = [self._to_float(r[y_idx]) for r in rows]

        ax.scatter(x_vals, y_vals, c=palette[0], alpha=0.6, edgecolors="white", s=50)

        if len(x_vals) >= 2:
            z = np.polyfit(x_vals, y_vals, 1)
            p = np.poly1d(z)
            x_line = np.linspace(min(x_vals), max(x_vals), 100)
            ax.plot(x_line, p(x_line), "--", color=palette[1], alpha=0.7, linewidth=1.5)

    def _draw_histogram(
        self,
        ax: plt.Axes,
        config: ChartConfig,
        columns: list[str],
        rows: list[list[Any]],
        palette: list[str],
    ) -> None:
        col_idx = self._col_index(config.x_column, columns, 0)
        values = [self._to_float(r[col_idx]) for r in rows if r[col_idx] is not None]

        n_bins = min(max(int(len(values) ** 0.5), 5), 50)
        ax.hist(values, bins=n_bins, color=palette[0], edgecolor="white",
                linewidth=0.5, alpha=0.8)

        mean_val = float(np.mean(values))
        ax.axvline(mean_val, color=palette[1], linestyle="--", linewidth=1.5,
                   label=f"Mean: {mean_val:.2f}")
        if config.show_legend:
            ax.legend()

    def _draw_heatmap(
        self,
        ax: plt.Axes,
        config: ChartConfig,
        columns: list[str],
        rows: list[list[Any]],
        palette: list[str],
    ) -> None:
        numeric_cols: list[int] = []
        for i, row_val in enumerate(rows[0]):
            try:
                float(row_val)
                numeric_cols.append(i)
            except (ValueError, TypeError):
                continue

        if len(numeric_cols) < 2:
            raise ChartGenerationError("Heatmap requires at least 2 numeric columns")

        data = []
        for row in rows:
            data.append([self._to_float(row[i]) for i in numeric_cols])

        arr = np.array(data)
        corr = np.corrcoef(arr.T)

        col_labels = [columns[i] for i in numeric_cols]
        im = ax.imshow(corr, cmap="RdBu_r", aspect="auto", vmin=-1, vmax=1)
        plt.colorbar(im, ax=ax, shrink=0.8)
        ax.set_xticks(range(len(col_labels)))
        ax.set_yticks(range(len(col_labels)))
        ax.set_xticklabels(col_labels, rotation=45, ha="right")
        ax.set_yticklabels(col_labels)

        for i in range(len(col_labels)):
            for j in range(len(col_labels)):
                ax.text(j, i, f"{corr[i, j]:.2f}", ha="center", va="center", fontsize=8,
                        color="white" if abs(corr[i, j]) > 0.5 else "black")

    def _col_index(self, col_name: str, columns: list[str], default: int) -> int:
        """Resolve column name to index."""
        if not col_name:
            return min(default, len(columns) - 1)
        col_lower = col_name.lower()
        for i, c in enumerate(columns):
            if c.lower() == col_lower:
                return i
        return min(default, len(columns) - 1)

    def _resolve_label(self, col_name: str, columns: list[str], default_idx: int) -> str:
        """Resolve a label from column name or index."""
        if col_name:
            return col_name
        if default_idx < len(columns):
            return columns[default_idx]
        return ""

    def _to_float(self, value: Any) -> float:
        """Convert a value to float, defaulting to 0."""
        if value is None:
            return 0.0
        try:
            return float(value)
        except (ValueError, TypeError):
            return 0.0

    def _save_chart(self, fig: plt.Figure, title: str) -> Path:
        """Save chart to file and return path."""
        slug = hashlib.md5(f"{title}-{time.time()}".encode()).hexdigest()[:10]
        safe_title = "".join(c if c.isalnum() or c in "-_ " else "" for c in title)
        safe_title = safe_title.replace(" ", "_").lower()[:40]
        filename = f"{safe_title}_{slug}.png"
        filepath = self._output_dir / filename
        fig.savefig(filepath, dpi=self._settings.dpi, bbox_inches="tight",
                    facecolor="white", edgecolor="none")
        logger.info("Chart saved to %s", filepath)
        return filepath


class ChartGenerationError(Exception):
    """Raised when chart generation fails."""
