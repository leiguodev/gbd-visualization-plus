from __future__ import annotations

import re
import hashlib
import unicodedata
from io import BytesIO
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
from plotly.subplots import make_subplots

from components.view_state import build_json_bytes


LEGEND_POSITIONS = {
    "top": dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
    "bottom": dict(orientation="h", yanchor="top", y=-0.2, xanchor="center", x=0.5),
    "left": dict(orientation="v", yanchor="top", y=1.0, xanchor="right", x=0),
    "right": dict(orientation="v", yanchor="top", y=1.0, xanchor="left", x=1),
}

LEGEND_MARGINS = {
    "top": dict(l=30, r=30, t=60, b=30),
    "bottom": dict(l=30, r=30, t=30, b=60),
    "left": dict(l=150, r=30, t=60, b=30),
    "right": dict(l=30, r=150, t=60, b=30),
}


class ChartExporter:
    def __init__(self, i18n, legend_position: str = "bottom", show_confidence_interval: bool = True, legend_sort: str = "alphabetical"):
        self.i18n = i18n
        self.scale = 2
        self.legend_position = legend_position
        self.show_confidence_interval = show_confidence_interval
        self.legend_sort = legend_sort
        self._download_widget_index = 0

    def _get_download_widget_suffix(self, unique_id: str) -> str:
        if unique_id:
            return unique_id
        suffix = f"auto_{self._download_widget_index}"
        self._download_widget_index += 1
        return suffix

    def export_chart(
        self,
        fig: go.Figure,
        width: int = 1200,
        height: int = 800,
    ) -> tuple[bytes, bytes]:
        png_buffer = BytesIO()
        fig.write_image(
            png_buffer,
            format="png",
            scale=self.scale,
            width=width,
            height=height,
        )
        png_buffer.seek(0)
        png_bytes = png_buffer.getvalue()

        pdf_buffer = BytesIO()
        fig.write_image(
            pdf_buffer,
            format="pdf",
            scale=self.scale,
            width=width,
            height=height,
        )
        pdf_buffer.seek(0)
        pdf_bytes = pdf_buffer.getvalue()

        return png_bytes, pdf_bytes

    def _resolve_download_dimensions(self, session_state: Any, width: int | None, height: int | None) -> tuple[int, int]:
        resolved_width = width
        if resolved_width is None:
            resolved_width = session_state.get(
                "sidebar_export_width",
                session_state.get("sidebar_chart_width", 1200),
            )

        resolved_height = height
        if resolved_height is None:
            resolved_height = session_state.get(
                "sidebar_export_height",
                session_state.get("sidebar_chart_height", 800),
            )

        return int(resolved_width), int(resolved_height)

    def _should_auto_download_png(self, session_state: Any) -> bool:
        return bool(session_state.get("sidebar_auto_download_png", False))

    def _slugify_file_part(self, value: Any) -> str:
        normalized = unicodedata.normalize("NFKD", str(value))
        ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
        cleaned = re.sub(r"[^A-Za-z0-9]+", "-", ascii_text).strip("-_.")
        return cleaned.lower() or "item"

    def _summarize_filter_values(
        self,
        values: list[Any] | tuple[Any, ...] | None,
    ) -> str | None:
        if not values:
            return None

        cleaned_values = [value for value in values if value not in (None, "")]
        if not cleaned_values:
            return None

        first_item = self._slugify_file_part(cleaned_values[0])
        if len(cleaned_values) == 1:
            return first_item

        return f"{first_item}-etc{len(cleaned_values)}"

    def _get_split_filter_key(self, split_dimension: str | None) -> str | None:
        if not split_dimension:
            return None

        return {
            "cause_name": "cause_names",
            "sex_name": "sex_names",
            "location_name": "location_names",
            "age_group_name": "age_groups",
        }.get(split_dimension)

    def _build_file_stem(
        self,
        file_name_prefix: str,
        config_payload: dict[str, Any] | None,
        data_payload: Any = None,
    ) -> str:
        normalized_prefix = self._slugify_file_part(file_name_prefix)
        if not config_payload:
            return normalized_prefix

        chart_config = config_payload.get("chart", {})
        filters = config_payload.get("filters", {})
        data_metadata = data_payload.get("metadata", {}) if isinstance(data_payload, dict) else {}

        split_dimension = chart_config.get("split_dimension")
        split_value = data_metadata.get("split_value")
        split_filter_key = self._get_split_filter_key(split_dimension)
        split_slug = self._slugify_file_part(split_value) if split_value not in (None, "") else None
        if split_slug:
            for separator in (f"__{split_slug}", f"-{split_slug}"):
                if normalized_prefix.endswith(separator):
                    normalized_prefix = normalized_prefix[: -len(separator)].rstrip("-_.")
                    break

        parts = [normalized_prefix or "chart"]
        if split_dimension and split_value not in (None, ""):
            parts.append(split_slug or "item")

        year_range = filters.get("year_range")
        if isinstance(year_range, (list, tuple)) and len(year_range) == 2:
            parts.append(f"{year_range[0]}-{year_range[1]}")

        filter_fields = [
            ("measures", filters.get("measures") or []),
            ("metrics", filters.get("metrics") or []),
            ("sex_names", filters.get("sex_names") or []),
            ("location_names", filters.get("location_names") or []),
            ("cause_names", filters.get("cause_names") or []),
            ("age_groups", filters.get("age_groups") or []),
        ]
        for filter_key, values in filter_fields:
            if split_filter_key and filter_key == split_filter_key:
                continue

            summary = self._summarize_filter_values(values)
            if summary:
                parts.append(summary)

        stem = "__".join(parts)
        if len(stem) > 180:
            stem = stem[:180].rstrip("-_.")
        return stem or "chart"

    def _render_auto_download_png(
        self,
        widget_suffix: str,
        render_signature: str,
    ) -> None:
        import streamlit as st
        import streamlit.components.v1 as components

        components.html(
            f"""
            <script>
            const targetClass = ".st-key-download_png_{widget_suffix} button";
            const renderSignature = "{render_signature}";
            let attemptCount = 0;
            const maxAttempts = 20;
            const clickDownload = () => {{
                const targetButtons = window.parent.document.querySelectorAll(targetClass);
                const targetButton = targetButtons[targetButtons.length - 1];
                if (targetButton) {{
                    targetButton.click();
                    return;
                }}
                attemptCount += 1;
                if (attemptCount < maxAttempts) {{
                    window.setTimeout(clickDownload, 150);
                }}
            }};
            window.setTimeout(clickDownload, 0);
            </script>
            """,
            height=0,
        )

    def render_download_buttons(
        self,
        fig: go.Figure,
        width: int | None = None,
        height: int | None = None,
        unique_id: str = "",
        file_name_prefix: str = "chart",
        config_payload: dict[str, Any] | None = None,
        data_payload: Any = None,
    ) -> None:
        import streamlit as st

        widget_suffix = self._get_download_widget_suffix(unique_id)
        width_key = f"chart_width_{widget_suffix}"
        height_key = f"chart_height_{widget_suffix}"
        file_stem = self._build_file_stem(file_name_prefix, config_payload, data_payload)
        default_width, default_height = self._resolve_download_dimensions(
            st.session_state,
            width,
            height,
        )

        chart_width = st.number_input(
            self.i18n("chart_width"),
            min_value=400,
            max_value=2400,
            value=default_width,
            key=width_key,
        )
        chart_height = st.number_input(
            self.i18n("chart_height"),
            min_value=300,
            max_value=1600,
            value=default_height,
            key=height_key,
        )

        png_bytes, pdf_bytes = self.export_chart(fig, chart_width, chart_height)
        if self._should_auto_download_png(st.session_state):
            signature_source = f"{widget_suffix}:{chart_width}:{chart_height}:{file_stem}".encode("utf-8") + png_bytes
            signature = hashlib.sha1(signature_source).hexdigest()
            session_key = f"auto_download_png_signature_{widget_suffix}"
            if st.session_state.get(session_key) != signature:
                st.session_state[session_key] = signature
                self._render_auto_download_png(widget_suffix, signature)

        button_specs = [
            (
                self.i18n("download_png"),
                png_bytes,
                f"{file_stem}.png",
                "image/png",
                f"download_png_{widget_suffix}",
            ),
            (
                self.i18n("download_pdf"),
                pdf_bytes,
                f"{file_stem}.pdf",
                "application/pdf",
                f"download_pdf_{widget_suffix}",
            ),
        ]
        if config_payload is not None:
            button_specs.append(
                (
                    self.i18n("download_config_json"),
                    build_json_bytes(config_payload),
                    f"{file_stem}_config.json",
                    "application/json",
                    f"download_config_{widget_suffix}",
                )
            )
        if data_payload is not None:
            button_specs.append(
                (
                    self.i18n("download_data_json"),
                    build_json_bytes(data_payload),
                    f"{file_stem}_data.json",
                    "application/json",
                    f"download_data_{widget_suffix}",
                )
            )

        button_columns = st.columns(len(button_specs))
        for column, (label, data, file_name, mime, key) in zip(button_columns, button_specs):
            with column:
                st.download_button(
                    label,
                    data=data,
                    file_name=file_name,
                    mime=mime,
                    key=key,
                    on_click="ignore",
                )

    def _get_legend_config(self) -> dict:
        return LEGEND_POSITIONS.get(self.legend_position, LEGEND_POSITIONS["bottom"])

    def _get_margin_config(self) -> dict:
        return LEGEND_MARGINS.get(self.legend_position, LEGEND_MARGINS["bottom"])

    def _get_year_axis_config(self, x_values: pd.Series | list | np.ndarray | None) -> dict[str, Any]:
        if x_values is None:
            return {}

        year_series = pd.Series(x_values).dropna()
        if year_series.empty:
            return {}

        numeric_years = pd.to_numeric(year_series, errors="coerce").dropna()
        if numeric_years.empty:
            return {}

        rounded_years = numeric_years.round().astype(int)
        if not np.allclose(numeric_years.to_numpy(dtype=float), rounded_years.to_numpy(dtype=float)):
            return {}

        min_year = int(rounded_years.min())
        max_year = int(rounded_years.max())
        if min_year < 1900 or max_year > 2100 or min_year > max_year:
            return {}

        year_span = max_year - min_year
        if year_span > 24:
            dtick = 5
        elif year_span > 12:
            dtick = 2
        else:
            dtick = 1

        return {
            "type": "linear",
            "range": [min_year, max_year],
            "tickmode": "linear",
            "tick0": min_year,
            "dtick": dtick,
        }

    def _apply_chart_layout(
        self,
        fig: go.Figure,
        x_title: str = "",
        y_title: str = "",
        x_values: pd.Series | list | np.ndarray | None = None,
    ) -> go.Figure:
        legend_config = self._get_legend_config()
        margin_config = self._get_margin_config()
        fig.update_layout(
            template="plotly_white",
            legend=legend_config,
            margin=margin_config,
        )
        if x_title:
            fig.update_layout(xaxis_title=x_title)
        if y_title:
            fig.update_layout(yaxis_title=y_title)
        year_axis_config = self._get_year_axis_config(x_values)
        if year_axis_config:
            fig.update_xaxes(**year_axis_config)
        return fig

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
        sort_value_ascending: bool = False,
    ) -> go.Figure:
        if color_col:
            color_values = df[color_col].unique()
            if sort_by_value:
                last_year = df[x_col].max()
                last_year_df = df[df[x_col] == last_year]
                sorted_vals = last_year_df.groupby(color_col)[y_col].sum().sort_values(ascending=sort_value_ascending).index.tolist()
                color_values = sorted_vals
            else:
                color_values = sorted(color_values)

            fig = go.Figure()
            for color_val in color_values:
                subset = df[df[color_col] == color_val]
                if upper_col and lower_col:
                    fig.add_trace(
                        go.Scatter(
                            x=subset[x_col].tolist() + subset[x_col].tolist()[::-1],
                            y=subset[upper_col].tolist() + subset[lower_col].tolist()[::-1],
                            fill="toself",
                            fillcolor="rgba(150, 150, 150, 0.3)",
                            line=dict(color="rgba(150, 150, 150, 0.3)"),
                            name=f"{color_val} CI",
                            showlegend=False,
                        )
                    )
                fig.add_trace(
                    go.Scatter(
                        x=subset[x_col],
                        y=subset[y_col],
                        mode="lines+markers",
                        name=str(color_val),
                    )
                )
        else:
            fig = go.Figure(
                go.Scatter(
                    x=df[x_col],
                    y=df[y_col],
                    mode="lines+markers",
                )
            )

        x_values = df[x_col] if x_col == "year" else None
        return self._apply_chart_layout(fig, x_title, y_title, x_values=x_values)

    def create_bar_chart(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        orientation: str = "v",
        x_title: str = "",
        y_title: str = "",
        color_col: str | None = None,
    ) -> go.Figure:
        if color_col:
            fig = go.Figure()
            for color_val in df[color_col].unique():
                subset = df[df[color_col] == color_val]
                fig.add_trace(
                    go.Bar(
                        x=subset[x_col] if orientation == "v" else subset[y_col],
                        y=subset[y_col] if orientation == "v" else subset[x_col],
                        orientation=orientation,
                        name=str(color_val),
                    )
                )
        else:
            fig = go.Figure(
                go.Bar(
                    x=df[x_col] if orientation == "v" else df[y_col],
                    y=df[y_col] if orientation == "v" else df[x_col],
                    orientation=orientation,
                )
            )

        fig.update_layout(barmode="group" if color_col else "relative")
        x_values = df[x_col] if orientation == "v" and x_col == "year" else None
        return self._apply_chart_layout(fig, x_title, y_title, x_values=x_values)

    def create_pie_chart(
        self,
        df: pd.DataFrame,
        values_col: str,
        names_col: str,
    ) -> go.Figure:
        agg_df = df.groupby(names_col)[values_col].sum().reset_index()

        fig = go.Figure(
            go.Pie(
                labels=agg_df[names_col],
                values=agg_df[values_col],
                hole=0.4,
                textposition="inside",
                textinfo="label+percent",
            )
        )

        fig.update_layout(template="plotly_white")
        margin_config = self._get_margin_config()
        fig.update_layout(margin=margin_config)
        return fig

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
    ) -> go.Figure:
        pivot = df.pivot_table(
            index=y_col,
            columns=x_col,
            values=z_col,
            aggfunc="mean",
        )

        heatmap_kwargs: dict[str, Any] = dict(
            z=pivot.values,
            x=pivot.columns,
            y=pivot.index,
            colorscale="Viridis",
            colorbar=dict(title=z_col),
        )
        if zmin is not None:
            heatmap_kwargs["zmin"] = zmin
        if zmax is not None:
            heatmap_kwargs["zmax"] = zmax

        fig = go.Figure(
            go.Heatmap(**heatmap_kwargs)
        )

        fig.update_layout(template="plotly_white")
        margin_config = self._get_margin_config()
        fig.update_layout(margin=margin_config)
        if x_title:
            fig.update_layout(xaxis_title=x_title)
        if y_title:
            fig.update_layout(yaxis_title=y_title)
        return fig

    def create_forecast_chart(
        self,
        historical_df: pd.DataFrame,
        forecast_df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        fig = go.Figure()

        for color_val in historical_df[color_col].unique():
            subset = historical_df[historical_df[color_col] == color_val]
            fig.add_trace(
                go.Scatter(
                    x=subset[x_col],
                    y=subset[y_col],
                    mode="lines+markers",
                    name=f"{color_val} (Historical)",
                    line=dict(color="blue"),
                )
            )

            forecast_subset = forecast_df[forecast_df[color_col] == color_val]
            if not forecast_subset.empty:
                if self.show_confidence_interval:
                    fig.add_trace(
                        go.Scatter(
                            x=forecast_subset[x_col].tolist() + forecast_subset[x_col].tolist()[::-1],
                            y=forecast_subset["upper"].tolist() + forecast_subset["lower"].tolist()[::-1],
                            fill="toself",
                            fillcolor="rgba(150, 150, 150, 0.3)",
                            line=dict(color="rgba(150, 150, 150, 0.3)"),
                            name=f"{color_val} (Confidence Interval)",
                            showlegend=False,
                        )
                    )
                fig.add_trace(
                    go.Scatter(
                        x=forecast_subset[x_col],
                        y=forecast_subset[y_col],
                        mode="lines+markers",
                        name=f"{color_val} (Forecast)",
                        line=dict(color="red", dash="dash"),
                    )
                )

        x_values = pd.concat([historical_df[x_col], forecast_df[x_col]], ignore_index=True) if x_col == "year" else None
        return self._apply_chart_layout(fig, x_title, y_title, x_values=x_values)

    def linear_regression_forecast(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str,
        horizon: int = 5,
    ) -> pd.DataFrame:
        forecasts = []
        grouped = df.groupby(color_col)

        for color_val, group in grouped:
            if len(group) < 3:
                continue

            group = group.sort_values(x_col)
            X = np.asarray(group[x_col].to_numpy(dtype=float), dtype=float)
            y = np.asarray(group[y_col].to_numpy(dtype=float), dtype=float)

            n = len(X)
            X_mean = np.mean(X)
            y_mean = np.mean(y)

            ss_xy = np.sum((X - X_mean) * (y - y_mean))
            ss_xx = np.sum((X - X_mean) ** 2)

            if ss_xx == 0:
                continue

            slope = ss_xy / ss_xx
            intercept = y_mean - slope * X_mean

            y_pred = slope * X + intercept
            ss_res = np.sum((y - y_pred) ** 2)
            ss_tot = np.sum((y - y_mean) ** 2)
            r_squared = 1 - ss_res / ss_tot if ss_tot != 0 else 0

            resid_std = np.sqrt(ss_res / (n - 2)) if n > 2 else 0

            if horizon == 0:
                for x_val, y_val, y_p in zip(X, y, y_pred):
                    pred_value = y_p
                    upper = pred_value + 1.96 * resid_std
                    lower = max(0, pred_value - 1.96 * resid_std)
                    forecasts.append(
                        {
                            x_col: int(x_val),
                            y_col: y_val,
                            color_col: color_val,
                            "upper": upper,
                            "lower": lower,
                            "r_squared": r_squared,
                        }
                    )
            else:
                last_year = int(X[-1])
                for i in range(1, horizon + 1):
                    future_year = last_year + i
                    pred_value = slope * future_year + intercept
                    upper = pred_value + 1.96 * resid_std
                    lower = max(0, pred_value - 1.96 * resid_std)

                    forecasts.append(
                        {
                            x_col: future_year,
                            y_col: pred_value,
                            color_col: color_val,
                            "upper": upper,
                            "lower": lower,
                            "r_squared": r_squared,
                        }
                    )

        return pd.DataFrame(forecasts)

    def create_area_chart(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        if color_col:
            fig = go.Figure()
            for color_val in df[color_col].unique():
                subset = df[df[color_col] == color_val]
                fig.add_trace(
                    go.Scatter(
                        x=subset[x_col],
                        y=subset[y_col],
                        mode="lines",
                        name=str(color_val),
                        fill="tozeroy",
                    )
                )
        else:
            fig = go.Figure(
                go.Scatter(
                    x=df[x_col],
                    y=df[y_col],
                    mode="lines",
                    fill="tozeroy",
                )
            )

        x_values = df[x_col] if x_col == "year" else None
        return self._apply_chart_layout(fig, x_title, y_title, x_values=x_values)

    def create_slope_chart(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        """Create a slope chart for comparing two time points."""
        if color_col is None:
            raise ValueError("Slope chart requires color_col for grouping")

        fig = go.Figure()

        for color_val in df[color_col].unique():
            subset = df[df[color_col] == color_val].sort_values(x_col)
            if len(subset) >= 2:
                x_vals = subset[x_col].tolist()
                y_vals = subset[y_col].tolist()
                fig.add_trace(
                    go.Scatter(
                        x=x_vals,
                        y=y_vals,
                        mode="lines+markers+text",
                        name=str(color_val),
                        text=[str(color_val)] * len(x_vals),
                        textposition="top center",
                    )
                )

        x_values = df[x_col] if x_col == "year" else None
        return self._apply_chart_layout(fig, x_title, y_title, x_values=x_values)

    def create_treemap(
        self,
        df: pd.DataFrame,
        path_col: str,
        values_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        """Create a treemap for hierarchical data visualization."""
        if path_col is None or values_col is None:
            raise ValueError("Treemap requires path_col and values_col")

        agg_df = df.groupby(path_col).agg({values_col: "sum"}).reset_index()

        treemap_args: dict[str, Any] = dict(
            type="treemap",
            labels=agg_df[path_col],
            values=agg_df[values_col],
            textinfo="label+percent entry",
        )

        if color_col and color_col in df.columns:
            color_df = df.groupby(path_col).agg({color_col: "mean"}).reset_index()
            treemap_args["marker"] = dict(
                colors=color_df[color_col].tolist(),
                colorscale="Viridis",
            )

        fig = go.Figure(go.Treemap(**treemap_args))
        fig.update_layout(template="plotly_white")
        return fig

    def create_sunburst(
        self,
        df: pd.DataFrame,
        path_col: str,
        values_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        """Create a sunburst chart for multi-level hierarchy."""
        if path_col is None or values_col is None:
            raise ValueError("Sunburst requires path_col and values_col")

        agg_df = df.groupby(path_col).agg({values_col: "sum"}).reset_index()

        sunburst_args: dict[str, Any] = dict(
            type="sunburst",
            labels=agg_df[path_col],
            values=agg_df[values_col],
            textinfo="label+percent entry",
        )

        if color_col and color_col in df.columns:
            color_df = df.groupby(path_col).agg({color_col: "mean"}).reset_index()
            sunburst_args["marker"] = dict(
                colors=color_df[color_col].tolist(),
                colorscale="Viridis",
            )

        fig = go.Figure(go.Sunburst(**sunburst_args))
        fig.update_layout(template="plotly_white")
        return fig

    def create_scatter_comparison(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        size_col: str | None = None,
        color_col: str | None = None,
        text_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        """Create a scatter plot for comparing two dimensions."""
        fig = go.Figure()

        if color_col:
            color_values = sorted(df[color_col].dropna().unique().tolist())
            for color_val in color_values:
                subset = df[df[color_col] == color_val]
                marker = {"sizemode": "area", "sizemin": 6}
                if size_col:
                    marker["size"] = subset[size_col]
                fig.add_trace(
                    go.Scatter(
                        x=subset[x_col],
                        y=subset[y_col],
                        mode="markers+text" if text_col else "markers",
                        name=str(color_val),
                        text=subset[text_col] if text_col else None,
                        textposition="top center",
                        marker=marker,
                    )
                )
        else:
            marker = {"sizemode": "area", "sizemin": 6}
            if size_col:
                marker["size"] = df[size_col]
            fig = go.Figure(
                go.Scatter(
                    x=df[x_col],
                    y=df[y_col],
                    mode="markers+text" if text_col else "markers",
                    text=df[text_col] if text_col else None,
                    textposition="top center",
                    marker=marker,
                )
            )

        fig.update_layout(
            template="plotly_white",
            showlegend=color_col is not None,
        )
        margin_config = self._get_margin_config()
        fig.update_layout(margin=margin_config)
        if x_title:
            fig.update_layout(xaxis_title=x_title)
        if y_title:
            fig.update_layout(yaxis_title=y_title)
        return fig

    def create_histogram(
        self,
        df: pd.DataFrame,
        x_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        """Create a histogram for distribution visualization."""
        fig = go.Figure()

        if color_col:
            color_values = sorted(df[color_col].dropna().unique().tolist())
            for color_val in color_values:
                subset = df[df[color_col] == color_val]
                fig.add_trace(
                    go.Histogram(
                        x=subset[x_col],
                        name=str(color_val),
                        opacity=0.7,
                    )
                )
            fig.update_layout(barmode="overlay")
        else:
            fig = go.Figure(go.Histogram(x=df[x_col]))

        x_values = df[x_col] if x_col == "year" else None
        return self._apply_chart_layout(fig, x_title, y_title, x_values=x_values)

    def create_waterfall(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        measure_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        """Create a waterfall chart for change decomposition."""
        if measure_col is None:
            measure_col = "measure"
            df = df.copy()
            df[measure_col] = "relative"

        fig = go.Figure(
            go.Waterfall(
                x=df[x_col],
                y=df[y_col],
                measure=df[measure_col],
                text=df[y_col].apply(lambda v: f"{v:.1f}"),
                textposition="outside",
            )
        )
        x_values = df[x_col] if x_col == "year" else None
        return self._apply_chart_layout(fig, x_title, y_title, x_values=x_values)

    def create_box_plot(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        """Create a box plot for distribution visualization."""
        if color_col:
            fig = go.Figure()
            for color_val in df[color_col].unique():
                subset = df[df[color_col] == color_val]
                fig.add_trace(
                    go.Box(
                        y=subset[y_col],
                        name=str(color_val),
                        boxpoints="all",
                        jitter=0.3,
                        pointpos=-1.8,
                    )
                )
        else:
            fig = go.Figure(
                go.Box(
                    y=df[y_col],
                    name=y_col,
                    boxpoints="all",
                    jitter=0.3,
                    pointpos=-1.8,
                )
            )

        fig.update_layout(template="plotly_white")
        margin_config = self._get_margin_config()
        fig.update_layout(margin=margin_config)
        if x_title:
            fig.update_layout(xaxis_title=x_title)
        if y_title:
            fig.update_layout(yaxis_title=y_title)
        return fig

    def create_violin_plot(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str | None = None,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        """Create a violin plot for density distribution."""
        if color_col:
            fig = go.Figure()
            for color_val in df[color_col].unique():
                subset = df[df[color_col] == color_val]
                fig.add_trace(
                    go.Violin(
                        y=subset[y_col],
                        name=str(color_val),
                        box_visible=True,
                        meanline_visible=True,
                    )
                )
        else:
            fig = go.Figure(
                go.Violin(
                    y=df[y_col],
                    name=y_col,
                    box_visible=True,
                    meanline_visible=True,
                )
            )

        fig.update_layout(template="plotly_white")
        margin_config = self._get_margin_config()
        fig.update_layout(margin=margin_config)
        if x_title:
            fig.update_layout(xaxis_title=x_title)
        if y_title:
            fig.update_layout(yaxis_title=y_title)
        return fig

    def create_grouped_bar(
        self,
        df: pd.DataFrame,
        x_col: str,
        y_col: str,
        color_col: str,
        x_title: str = "",
        y_title: str = "",
    ) -> go.Figure:
        """Create a grouped bar chart for comparison."""
        fig = go.Figure()
        for color_val in df[color_col].unique():
            subset = df[df[color_col] == color_val]
            fig.add_trace(
                go.Bar(
                    x=subset[x_col],
                    y=subset[y_col],
                    name=str(color_val),
                )
            )

        fig.update_layout(barmode="group")
        return self._apply_chart_layout(fig, x_title, y_title)

    def export_data_json(
        self,
        raw_df: pd.DataFrame,
        aggregated_df: pd.DataFrame,
        config: dict,
        metadata: dict,
        path: str | Path,
    ) -> None:
        """Export chart data to JSON file alongside the chart image."""
        import json
        from datetime import datetime

        stats = self._calculate_statistics(raw_df)

        data = {
            "metadata": metadata,
            "config": config,
            "statistics": stats,
            "data": {
                "raw": raw_df.to_dict(orient="records"),
                "aggregated": aggregated_df.to_dict(orient="records"),
            },
        }

        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)

    def _calculate_statistics(self, df: pd.DataFrame) -> dict:
        """Calculate statistics for the data."""
        stats = {}

        if "value" in df.columns:
            stats["value"] = {
                "min": float(df["value"].min()),
                "max": float(df["value"].max()),
                "mean": float(df["value"].mean()),
                "median": float(df["value"].median()),
                "std": float(df["value"].std()) if len(df) > 1 else 0.0,
                "sum": float(df["value"].sum()),
                "count": int(df["value"].count()),
            }

        stats["dimensions"] = {}
        for col in ["year", "cause_name", "age_group_name", "sex_name", "measure_name", "metric_name", "location_name"]:
            if col in df.columns:
                if col == "year":
                    stats["dimensions"][col] = {
                        "min": int(df[col].min()),
                        "max": int(df[col].max()),
                        "unique_count": int(df[col].nunique()),
                    }
                else:
                    unique_vals = df[col].unique().tolist()
                    if len(unique_vals) <= 50:
                        stats["dimensions"][col] = {
                            "unique_count": int(df[col].nunique()),
                            "unique_values": sorted([str(v) for v in unique_vals]),
                        }
                    else:
                        stats["dimensions"][col] = {
                            "unique_count": int(df[col].nunique()),
                        }

        return stats
