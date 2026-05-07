from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")

LEGEND_POSITION_MAP = {
    "bottom": "lower center",
    "top": "upper center",
    "left": "center left",
    "right": "center right",
}


class MatplotlibChartExporter:
    SUPPORTED_TYPES = [
        "line",
        "bar",
        "pie",
        "area",
        "heatmap",
        "box",
        "violin",
        "scatter",
        "grouped_bar",
        "slope",
        "waterfall",
    ]

    UNSUPPORTED_TYPES = ["treemap", "sunburst", "forecast"]

    FONT_SIZE_TITLE = 12
    FONT_SIZE_LABEL = 10
    FONT_SIZE_LEGEND = 8
    FONT_SIZE_TICK = 8
    MARKER_SIZE = 4
    LINE_WIDTH = 1.5
    DPI = 100

    def __init__(
        self,
        legend_position: str = "bottom",
        show_confidence_interval: bool = True,
        legend_sort: str = "alphabetical",
        default_width: int = 1200,
        default_height: int = 800,
    ):
        self.legend_position = LEGEND_POSITION_MAP.get(legend_position, "lower center")
        self.show_confidence_interval = show_confidence_interval
        self.legend_sort = legend_sort
        self.default_width = default_width
        self.default_height = default_height

    def _get_figure(self, width: int | None, height: int | None) -> tuple:
        w = (width or self.default_width) / self.DPI
        h = (height or self.default_height) / self.DPI
        return plt.subplots(figsize=(w, h))

    def _apply_common_style(self, ax, x_title: str = "", y_title: str = ""):
        if x_title:
            ax.set_xlabel(x_title, fontsize=self.FONT_SIZE_LABEL)
        if y_title:
            ax.set_ylabel(y_title, fontsize=self.FONT_SIZE_LABEL)
        ax.tick_params(axis="both", labelsize=self.FONT_SIZE_TICK)
        ax.grid(True, alpha=0.3)
        plt.tight_layout()

    def create_line_chart(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
        upper_col: str | None = None,
        lower_col: str | None = None,
        sort_by_value: bool = False,
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        if color_col:
            color_values = df[color_col].unique()
            if sort_by_value:
                last_year = df[x_col].max()
                last_year_df = df[df[x_col] == last_year]
                sorted_vals = (
                    last_year_df.groupby(color_col)[y_col]
                    .sum()
                    .sort_values(ascending=False)
                    .index.tolist()
                )
                color_values = sorted_vals
            else:
                color_values = sorted(color_values)

            for color_val in color_values:
                subset = df[df[color_col] == color_val]
                ax.plot(
                    subset[x_col],
                    subset[y_col],
                    marker="o",
                    markersize=self.MARKER_SIZE,
                    linewidth=self.LINE_WIDTH,
                    label=str(color_val),
                )
                if self.show_confidence_interval and upper_col and lower_col:
                    ax.fill_between(
                        subset[x_col],
                        subset[lower_col],
                        subset[upper_col],
                        alpha=0.2,
                    )
        else:
            ax.plot(df[x_col], df[y_col], marker="o", markersize=self.MARKER_SIZE, linewidth=self.LINE_WIDTH)

        ax.legend(loc=self.legend_position, fontsize=self.FONT_SIZE_LEGEND, ncol=2)
        self._apply_common_style(ax, x_title, y_title)

        return fig, ax

    def create_bar_chart(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        orientation: str = "v",
        x_title: str = "",
        y_title: str = "",
        color_col: str | None = None,
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        if color_col:
            color_values = df[color_col].unique()
            x_values = df[x_col].unique()
            n_groups = len(x_values)
            n_bars = len(color_values)
            bar_width = 0.8 / n_bars

            for i, color_val in enumerate(color_values):
                subset = df[df[color_col] == color_val]
                positions = range(n_groups)
                offset = (i - n_bars / 2 + 0.5) * bar_width
                ax.bar(
                    [p + offset for p in positions],
                    subset[y_col],
                    bar_width,
                    label=str(color_val),
                )
        else:
            if orientation == "v":
                ax.bar(df[x_col], df[y_col])
            else:
                ax.barh(df[x_col], df[y_col])

        ax.legend(loc=self.legend_position, fontsize=self.FONT_SIZE_LEGEND)
        self._apply_common_style(ax, x_title, y_title)

        return fig, ax

    def create_pie_chart(
        self,
        df: pd.DataFrame,
        values_col: str,
        names_col: str,
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        agg_df = df.groupby(names_col)[values_col].sum().reset_index()

        wedges, texts, autotexts = ax.pie(
            agg_df[values_col],
            labels=None,
            autopct="%1.1f%%",
            startangle=90,
            textprops={"fontsize": self.FONT_SIZE_LABEL},
        )
        ax.legend(
            wedges,
            agg_df[names_col],
            loc=self.legend_position,
            fontsize=self.FONT_SIZE_LEGEND,
        )
        plt.tight_layout()

        return fig, ax

    def create_heatmap(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        z_col: str,
        x_title: str = "",
        y_title: str = "",
        zmin: float | None = None,
        zmax: float | None = None,
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        pivot = df.pivot_table(
            index=y_col,
            columns=x_col,
            values=z_col,
            aggfunc="mean",
        )

        im = ax.imshow(
            pivot.values,
            aspect="auto",
            cmap="viridis",
            vmin=zmin,
            vmax=zmax,
        )

        ax.set_xticks(range(len(pivot.columns)))
        ax.set_xticklabels(pivot.columns, rotation=45, ha="right", fontsize=self.FONT_SIZE_TICK)
        ax.set_yticks(range(len(pivot.index)))
        ax.set_yticklabels(pivot.index, fontsize=self.FONT_SIZE_TICK)
        if x_title:
            ax.set_xlabel(x_title, fontsize=self.FONT_SIZE_LABEL)
        if y_title:
            ax.set_ylabel(y_title, fontsize=self.FONT_SIZE_LABEL)

        cbar = fig.colorbar(im, ax=ax)
        cbar.ax.tick_params(labelsize=self.FONT_SIZE_TICK)
        plt.tight_layout()

        return fig, ax

    def create_area_chart(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        if color_col:
            color_values = sorted(df[color_col].unique())
            for color_val in color_values:
                subset = df[df[color_col] == color_val]
                ax.fill_between(
                    subset[x_col],
                    subset[y_col],
                    label=str(color_val),
                    alpha=0.6,
                )
                ax.plot(subset[x_col], subset[y_col], alpha=0.8, linewidth=self.LINE_WIDTH)
        else:
            ax.fill_between(df[x_col], df[y_col], alpha=0.6)
            ax.plot(df[x_col], df[y_col], linewidth=self.LINE_WIDTH)

        ax.legend(loc=self.legend_position, fontsize=self.FONT_SIZE_LEGEND, ncol=2)
        self._apply_common_style(ax, x_title, y_title)

        return fig, ax

    def create_box_plot(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        if color_col:
            color_values = sorted(df[color_col].unique())
            data = [df[df[color_col] == val][y_col].values for val in color_values]
            bp = ax.boxplot(data, labels=color_values, patch_artist=True)
            for patch in bp["boxes"]:
                patch.set_facecolor("lightblue")
        else:
            bp = ax.boxplot(df[y_col], patch_artist=True)
            bp["boxes"][0].set_facecolor("lightblue")

        ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha="right", fontsize=self.FONT_SIZE_TICK)
        self._apply_common_style(ax, x_title, y_title)

        return fig, ax

    def create_violin_plot(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        if color_col:
            color_values = sorted(df[color_col].unique())
            data = [df[df[color_col] == val][y_col].values for val in color_values]
            parts = ax.violinplot(data, positions=range(1, len(color_values) + 1), showmeans=True, showmedians=True)
            for pc in parts["bodies"]:
                pc.set_facecolor("lightblue")
        else:
            parts = ax.violinplot([df[y_col].values], positions=[1], showmeans=True, showmedians=True)
            for pc in parts["bodies"]:
                pc.set_facecolor("lightblue")

        ax.set_xticklabels(ax.get_xticklabels(), fontsize=self.FONT_SIZE_TICK)
        self._apply_common_style(ax, x_title, y_title)

        return fig, ax

    def create_scatter_comparison(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        size_col: str | None = None,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        sizes = df[size_col] * 10 if size_col else 30

        if color_col:
            scatter = ax.scatter(
                df[x_col],
                df[y_col],
                c=df[color_col],
                cmap="viridis",
                s=sizes,
                alpha=0.6,
            )
            cbar = fig.colorbar(scatter, ax=ax)
            cbar.ax.tick_params(labelsize=self.FONT_SIZE_TICK)
        else:
            ax.scatter(df[x_col], df[y_col], s=sizes, alpha=0.6)

        self._apply_common_style(ax, x_title, y_title)

        return fig, ax

    def create_grouped_bar(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str,
        x_title: str = "",
        y_title: str = "",
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        color_values = df[color_col].unique()
        x_values = df[x_col].unique()
        n_groups = len(x_values)
        n_bars = len(color_values)
        bar_width = 0.8 / n_bars

        for i, color_val in enumerate(color_values):
            subset = df[df[color_col] == color_val]
            positions = range(n_groups)
            offset = (i - n_bars / 2 + 0.5) * bar_width
            ax.bar(
                [p + offset for p in positions],
                subset[y_col],
                bar_width,
                label=str(color_val),
            )

        ax.set_xlabel(x_title, fontsize=self.FONT_SIZE_LABEL)
        ax.set_ylabel(y_title, fontsize=self.FONT_SIZE_LABEL)
        ax.set_xticks(range(n_groups))
        ax.set_xticklabels(x_values, fontsize=self.FONT_SIZE_TICK)
        ax.legend(loc=self.legend_position, fontsize=self.FONT_SIZE_LEGEND)
        ax.grid(True, alpha=0.3, axis="y")
        plt.tight_layout()

        return fig, ax

    def create_slope_chart(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        if color_col is None:
            raise ValueError("Slope chart requires color_col")

        color_values = df[color_col].unique()

        for color_val in color_values:
            subset = df[df[color_col] == color_val].sort_values(x_col)
            if len(subset) >= 2:
                ax.plot(
                    subset[x_col],
                    subset[y_col],
                    marker="o",
                    markersize=self.MARKER_SIZE + 2,
                    linewidth=self.LINE_WIDTH + 0.5,
                    label=str(color_val),
                )

        ax.legend(loc=self.legend_position, fontsize=self.FONT_SIZE_LEGEND, ncol=2)
        self._apply_common_style(ax, x_title, y_title)

        return fig, ax

    def create_waterfall(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        measure_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        fig, ax = self._get_figure(width, height)

        if measure_col is None:
            measure_col = "measure"
            df = df.copy()
            df[measure_col] = "relative"

        running_total = 0
        for i, row in df.iterrows():
            if row[measure_col] == "total":
                running_total = row[y_col]
            elif row[measure_col] == "absolute":
                running_total = row[y_col]
            else:
                ax.bar(
                    row[x_col],
                    row[y_col],
                    bottom=running_total,
                )
                running_total += row[y_col]

        ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha="right", fontsize=self.FONT_SIZE_TICK)
        self._apply_common_style(ax, x_title, y_title)

        return fig, ax

    def export_figure(
        self,
        fig,
        path: str | Path,
        format: str = "png",
    ) -> None:
        fig.savefig(
            path,
            format=format,
            dpi=self.DPI,
            bbox_inches="tight",
        )
        plt.close(fig)
