from __future__ import annotations

import json
from dataclasses import dataclass, field
from itertools import product
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go


@dataclass
class ChartConfig:
    name: str = ""
    chart_type: str = ""
    description: str = ""
    x_col: str = ""
    y_col: str = ""
    color_col: str | None = None
    x_title: str = ""
    y_title: str = ""
    legend_position: str = "bottom"
    show_confidence_interval: bool = False
    legend_sort: str = "alphabetical"
    default_width: int = 1200
    default_height: int = 800
    aggregation: str = "mean"
    group_by: list[str] = field(default_factory=list)
    orientation: str = "v"
    values_col: str | None = None
    names_col: str | None = None
    z_col: str | None = None
    top_n: int = 10
    sort_by: str | None = None
    sort_ascending: bool = False
    requires_year: bool = False
    requires_first_last_year: bool = False
    forecast_horizon: int = 5
    vary_by: dict[str, list[str]] = field(default_factory=dict)
    fixed_filters: dict[str, str | list[str]] = field(default_factory=dict)
    path_col: str | None = None
    size_col: str | None = None
    measure_col: str | None = None
    compare_year: int | None = None
    first_year_col: str | None = None
    last_year_col: str | None = None

    def __init__(
        self,
        config_path: str | Path | None = None,
        config_dict: dict[str, Any] | None = None,
    ):
        if config_path:
            self._load_from_file(Path(config_path))
        elif config_dict:
            self._load_from_dict(config_dict)

    def _load_from_file(self, path: Path) -> None:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self._load_from_dict(data)

    def _load_from_dict(self, data: dict[str, Any]) -> None:
        self.name = data.get("name", "")
        self.chart_type = data.get("chart_type", "")
        self.description = data.get("description", "")
        self.x_col = data.get("x_col", "")
        self.y_col = data.get("y_col", "")
        self.color_col = data.get("color_col")
        self.x_title = data.get("x_title", "")
        self.y_title = data.get("y_title", "")
        self.legend_position = data.get("legend_position", "bottom")
        self.show_confidence_interval = data.get("show_confidence_interval", False)
        self.legend_sort = data.get("legend_sort", "alphabetical")
        self.default_width = data.get("default_width", 1200)
        self.default_height = data.get("default_height", 800)
        self.aggregation = data.get("aggregation", "mean")
        self.group_by = data.get("group_by", [])
        self.orientation = data.get("orientation", "v")
        self.values_col = data.get("values_col")
        self.names_col = data.get("names_col")
        self.z_col = data.get("z_col")
        self.top_n = data.get("top_n", 10)
        self.sort_by = data.get("sort_by")
        self.sort_ascending = data.get("sort_ascending", False)
        self.requires_year = data.get("requires_year", False)
        self.requires_first_last_year = data.get("requires_first_last_year", False)
        self.forecast_horizon = data.get("forecast_horizon", 5)
        self.vary_by = data.get("vary_by", {})
        self.fixed_filters = data.get("fixed_filters", {})
        self.path_col = data.get("path_col")
        self.size_col = data.get("size_col")
        self.measure_col = data.get("measure_col")
        self.compare_year = data.get("compare_year")
        self.first_year_col = data.get("first_year_col")
        self.last_year_col = data.get("last_year_col")

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "chart_type": self.chart_type,
            "description": self.description,
            "x_col": self.x_col,
            "y_col": self.y_col,
            "color_col": self.color_col,
            "x_title": self.x_title,
            "y_title": self.y_title,
            "legend_position": self.legend_position,
            "show_confidence_interval": self.show_confidence_interval,
            "legend_sort": self.legend_sort,
            "default_width": self.default_width,
            "default_height": self.default_height,
            "aggregation": self.aggregation,
            "group_by": self.group_by,
            "orientation": self.orientation,
            "values_col": self.values_col,
            "names_col": self.names_col,
            "z_col": self.z_col,
            "top_n": self.top_n,
            "sort_by": self.sort_by,
            "sort_ascending": self.sort_ascending,
            "requires_year": self.requires_year,
            "requires_first_last_year": self.requires_first_last_year,
            "forecast_horizon": self.forecast_horizon,
            "vary_by": self.vary_by,
            "fixed_filters": self.fixed_filters,
            "path_col": self.path_col,
            "size_col": self.size_col,
            "measure_col": self.measure_col,
            "compare_year": self.compare_year,
            "first_year_col": self.first_year_col,
            "last_year_col": self.last_year_col,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    @classmethod
    def from_json(cls, json_str: str) -> "ChartConfig":
        data = json.loads(json_str)
        return cls(config_dict=data)

    def get_combinations(self) -> list[dict[str, str]]:
        if not self.vary_by:
            return [{}]

        keys = list(self.vary_by.keys())
        values = list(self.vary_by.values())

        combinations = []
        for combo in product(*values):
            combinations.append(dict(zip(keys, combo)))

        return combinations

    def get_combination_name(self, combo: dict[str, str]) -> str:
        if not combo:
            return self.name
        parts = [self.name]
        for key, value in combo.items():
            parts.append(str(value))
        return "_".join(parts)

    def apply_filters(self, df: pd.DataFrame, filters: dict[str, str | list[str]]) -> pd.DataFrame:
        result = df.copy()
        for col, val in filters.items():
            if col not in result.columns:
                continue
            if isinstance(val, list):
                result = result[result[col].isin(val)]
            else:
                result = result[result[col] == val]
        return result

    def render(
        self,
        df: pd.DataFrame,
        exporter: Any = None,
        width: int | None = None,
        height: int | None = None,
    ) -> go.Figure:
        from opendrp.plugins.gbd_visulization_plus.src.components.charts import (
            ChartExporter,
        )

        if exporter is None:
            exporter = ChartExporter(
                i18n=lambda x: x,
                legend_position=self.legend_position,
                show_confidence_interval=self.show_confidence_interval,
                legend_sort=self.legend_sort,
            )

        if self.chart_type == "line":
            return self._render_line(df, exporter)
        elif self.chart_type == "bar":
            return self._render_bar(df, exporter)
        elif self.chart_type == "pie":
            return self._render_pie(df, exporter)
        elif self.chart_type == "heatmap":
            return self._render_heatmap(df, exporter)
        elif self.chart_type == "area":
            return self._render_area(df, exporter)
        elif self.chart_type == "forecast":
            return self._render_forecast(df, exporter)
        elif self.chart_type == "slope":
            return self._render_slope(df, exporter)
        elif self.chart_type == "treemap":
            return self._render_treemap(df, exporter)
        elif self.chart_type == "sunburst":
            return self._render_sunburst(df, exporter)
        elif self.chart_type == "scatter_comparison":
            return self._render_scatter_comparison(df, exporter)
        elif self.chart_type == "waterfall":
            return self._render_waterfall(df, exporter)
        elif self.chart_type == "box":
            return self._render_box(df, exporter)
        elif self.chart_type == "violin":
            return self._render_violin(df, exporter)
        elif self.chart_type == "grouped_bar":
            return self._render_grouped_bar(df, exporter)
        else:
            raise ValueError(f"Unknown chart type: {self.chart_type}")

    def _render_line(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        agg_df = df
        if self.group_by:
            agg_df = (
                df.groupby(self.group_by).agg({"value": self.aggregation}).reset_index()
            )

        return exporter.create_line_chart(
            df=agg_df,
            x_col=self.x_col,
            y_col=self.y_col,
            color_col=self.color_col,
            x_title=self.x_title,
            y_title=self.y_title,
            sort_by_value=self.legend_sort == "by_value",
        )

    def _render_bar(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        agg_df = df
        if self.group_by and "value" in df.columns:
            agg_df = (
                df.groupby(self.group_by).agg({"value": self.aggregation}).reset_index()
            )

        if self.sort_by == "value" and self.y_col in agg_df.columns:
            agg_df = agg_df.sort_values(self.y_col, ascending=self.sort_ascending)
            if self.top_n:
                agg_df = (
                    agg_df.tail(self.top_n)
                    if self.sort_ascending
                    else agg_df.head(self.top_n)
                )

        return exporter.create_bar_chart(
            df=agg_df,
            x_col=self.x_col,
            y_col=self.y_col,
            orientation=self.orientation,
            x_title=self.x_title,
            y_title=self.y_title,
            color_col=self.color_col,
        )

    def _render_pie(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        if not self.values_col or not self.names_col:
            raise ValueError("Pie chart requires values_col and names_col")

        agg_df = df
        if self.group_by:
            agg_df = (
                df.groupby(self.group_by)
                .agg({self.values_col: self.aggregation})
                .reset_index()
            )

        return exporter.create_pie_chart(
            df=agg_df,
            values_col=self.values_col,
            names_col=self.names_col,
        )

    def _render_heatmap(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        if not self.z_col:
            raise ValueError("Heatmap requires z_col")

        agg_df = df
        if self.group_by:
            agg_df = (
                df.groupby(self.group_by)
                .agg({self.z_col: self.aggregation})
                .reset_index()
            )

        return exporter.create_heatmap(
            df=agg_df,
            x_col=self.x_col,
            y_col=self.y_col,
            z_col=self.z_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def _render_area(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        return exporter.create_area_chart(
            df=df,
            x_col=self.x_col,
            y_col=self.y_col,
            color_col=self.color_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def _render_forecast(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        agg_df = df
        if self.group_by:
            agg_df = (
                df.groupby(self.group_by).agg({"value": self.aggregation}).reset_index()
            )

        forecast_df = exporter.linear_regression_forecast(
            df=agg_df,
            x_col=self.x_col,
            y_col=self.y_col,
            color_col=self.color_col,
            horizon=self.forecast_horizon,
        )

        return exporter.create_forecast_chart(
            historical_df=agg_df,
            forecast_df=forecast_df,
            x_col=self.x_col,
            y_col=self.y_col,
            color_col=self.color_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def _render_slope(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        return exporter.create_slope_chart(
            df=df,
            x_col=self.x_col,
            y_col=self.y_col,
            color_col=self.color_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def _render_treemap(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        return exporter.create_treemap(
            df=df,
            path_col=self.path_col or self.names_col or self.y_col,
            values_col=self.values_col or self.y_col,
            color_col=self.color_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def _render_sunburst(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        return exporter.create_sunburst(
            df=df,
            path_col=self.path_col or self.names_col or self.y_col,
            values_col=self.values_col or self.y_col,
            color_col=self.color_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def _render_scatter_comparison(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        return exporter.create_scatter_comparison(
            df=df,
            x_col=self.x_col,
            y_col=self.y_col,
            size_col=self.size_col,
            color_col=self.color_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def _render_waterfall(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        return exporter.create_waterfall(
            df=df,
            x_col=self.x_col,
            y_col=self.y_col,
            measure_col=self.measure_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def _render_box(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        return exporter.create_box_plot(
            df=df,
            x_col=self.x_col,
            y_col=self.y_col,
            color_col=self.color_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def _render_violin(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        return exporter.create_violin_plot(
            df=df,
            x_col=self.x_col,
            y_col=self.y_col,
            color_col=self.color_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def _render_grouped_bar(self, df: pd.DataFrame, exporter: Any) -> go.Figure:
        return exporter.create_grouped_bar(
            df=df,
            x_col=self.x_col,
            y_col=self.y_col,
            color_col=self.color_col,
            x_title=self.x_title,
            y_title=self.y_title,
        )

    def export_png(
        self,
        fig: go.Figure,
        path: str | Path,
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        fig.write_image(
            str(path),
            format="png",
            scale=1,
            width=width or self.default_width,
            height=height or self.default_height,
        )

    def export_pdf(
        self,
        fig: go.Figure,
        path: str | Path,
        width: int | None = None,
        height: int | None = None,
    ) -> None:
        fig.write_image(
            str(path),
            format="pdf",
            scale=2,
            width=width or self.default_width,
            height=height or self.default_height,
        )

    def export_data(
        self,
        raw_df: pd.DataFrame,
        aggregated_df: pd.DataFrame,
        path: str | Path,
        vary_by_combo: dict | None = None,
        data_source: list | None = None,
    ) -> None:
        """Export chart data to JSON file."""
        from datetime import datetime

        from opendrp.plugins.gbd_visulization_plus.src.components.charts import (
            ChartExporter,
        )

        metadata = {
            "chart_name": self.get_combination_name(vary_by_combo) if vary_by_combo else self.name,
            "chart_type": self.chart_type,
            "description": self.description,
            "generated_at": datetime.now().isoformat(),
            "data_source": data_source or [],
            "total_records": len(raw_df),
            "aggregated_records": len(aggregated_df),
            "version": "1.0.0",
        }

        config = {
            "x_col": self.x_col,
            "y_col": self.y_col,
            "color_col": self.color_col,
            "x_title": self.x_title,
            "y_title": self.y_title,
            "legend_position": self.legend_position,
            "show_confidence_interval": self.show_confidence_interval,
            "legend_sort": self.legend_sort,
            "default_width": self.default_width,
            "default_height": self.default_height,
            "aggregation": self.aggregation,
            "group_by": self.group_by,
            "vary_by": vary_by_combo or {},
            "fixed_filters": self.fixed_filters,
        }

        exporter = ChartExporter(i18n=lambda x: x)
        exporter.export_data_json(raw_df, aggregated_df, config, metadata, path)

    def render_mpl(
        self,
        df: pd.DataFrame,
        width: int | None = None,
        height: int | None = None,
    ) -> tuple:
        """Render chart using Matplotlib engine."""
        from opendrp.plugins.gbd_visulization_plus.src.components.charts_mpl import (
            MatplotlibChartExporter,
        )

        exporter = MatplotlibChartExporter(
            legend_position=self.legend_position,
            show_confidence_interval=self.show_confidence_interval,
            legend_sort=self.legend_sort,
            default_width=self.default_width,
            default_height=self.default_height,
        )

        agg_df = df
        if self.group_by and "value" in df.columns:
            agg_df = df.groupby(self.group_by).agg({"value": self.aggregation}).reset_index()
        elif self.group_by and self.z_col:
            agg_df = df.groupby(self.group_by).agg({self.z_col: self.aggregation}).reset_index()

        chart_type_map = {
            "line": exporter.create_line_chart,
            "bar": exporter.create_bar_chart,
            "pie": exporter.create_pie_chart,
            "area": exporter.create_area_chart,
            "heatmap": exporter.create_heatmap,
            "box": exporter.create_box_plot,
            "violin": exporter.create_violin_plot,
            "scatter_comparison": exporter.create_scatter_comparison,
            "grouped_bar": exporter.create_grouped_bar,
            "slope": exporter.create_slope_chart,
            "waterfall": exporter.create_waterfall,
        }

        if self.chart_type not in chart_type_map:
            raise ValueError(f"Chart type '{self.chart_type}' not supported by matplotlib")

        method = chart_type_map[self.chart_type]

        if self.chart_type == "line":
            return method(
                df=agg_df,
                x_col=self.x_col,
                y_col=self.y_col,
                color_col=self.color_col,
                x_title=self.x_title,
                y_title=self.y_title,
                sort_by_value=self.legend_sort == "by_value",
                width=width,
                height=height,
            )
        elif self.chart_type == "bar":
            if self.sort_by == "value" and self.y_col in agg_df.columns:
                agg_df = agg_df.sort_values(self.y_col, ascending=self.sort_ascending)
                if self.top_n:
                    agg_df = agg_df.tail(self.top_n) if self.sort_ascending else agg_df.head(self.top_n)
            return method(
                df=agg_df,
                x_col=self.x_col,
                y_col=self.y_col,
                orientation=self.orientation,
                x_title=self.x_title,
                y_title=self.y_title,
                color_col=self.color_col,
                width=width,
                height=height,
            )
        elif self.chart_type == "pie":
            return method(
                df=agg_df,
                values_col=self.values_col or self.y_col,
                names_col=self.names_col or self.x_col,
                width=width,
                height=height,
            )
        elif self.chart_type == "heatmap":
            return method(
                df=agg_df,
                x_col=self.x_col,
                y_col=self.y_col,
                z_col=self.z_col,
                x_title=self.x_title,
                y_title=self.y_title,
                width=width,
                height=height,
            )
        elif self.chart_type == "area":
            return method(
                df=agg_df,
                x_col=self.x_col,
                y_col=self.y_col,
                color_col=self.color_col,
                x_title=self.x_title,
                y_title=self.y_title,
                width=width,
                height=height,
            )
        elif self.chart_type == "scatter_comparison":
            return method(
                df=agg_df,
                x_col=self.x_col,
                y_col=self.y_col,
                size_col=self.size_col,
                color_col=self.color_col,
                x_title=self.x_title,
                y_title=self.y_title,
                width=width,
                height=height,
            )
        elif self.chart_type in ("box", "violin", "slope", "waterfall", "grouped_bar"):
            return method(
                df=agg_df,
                x_col=self.x_col,
                y_col=self.y_col,
                color_col=self.color_col,
                x_title=self.x_title,
                y_title=self.y_title,
                width=width,
                height=height,
            )
        else:
            raise ValueError(f"Chart type '{self.chart_type}' not supported")

    def export_mpl(
        self,
        fig,
        path: str | Path,
        format: str = "png",
    ) -> None:
        """Export Matplotlib figure."""
        from opendrp.plugins.gbd_visulization_plus.src.components.charts_mpl import (
            MatplotlibChartExporter,
        )

        exporter = MatplotlibChartExporter()
        exporter.export_figure(fig, path, format)
