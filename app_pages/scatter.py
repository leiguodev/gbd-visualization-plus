from __future__ import annotations

import pandas as pd
import streamlit as st

from components.charts import ChartExporter
from components.i18n import get_i18n
from components.split_controls import (
    format_split_group_title,
    get_dimension_labels,
    get_split_groups,
    render_split_dimension_selector,
    sanitize_key_fragment,
)
from components.subnav import render_subnav
from components.view_state import build_chart_data_payload, build_chart_export_payload, render_chart_data_table


METRIC_NONE = "__none__"


def _get_filtered_df(data, filters_state, include_metrics: bool = True) -> pd.DataFrame:
    filtered_df = data.filter(
        cause_names=filters_state.cause_names,
        location_names=filters_state.location_names,
        sex_names=filters_state.sex_names,
        measures=filters_state.measures,
        metrics=filters_state.metrics if include_metrics else None,
        age_groups=filters_state.age_groups,
        year_range=filters_state.year_range,
    )
    if filtered_df.empty:
        return filtered_df

    filtered_df = filtered_df.copy()
    filtered_df["value"] = pd.to_numeric(filtered_df["value"], errors="coerce")
    return filtered_df.dropna(subset=["value", "year", "metric_name"])


def _default_metric_index(metrics: list[str], preferred_metric: str | None, fallback_index: int = 0) -> int:
    if not metrics:
        return 0
    if preferred_metric in metrics:
        return metrics.index(preferred_metric)
    return min(fallback_index, len(metrics) - 1)


def _build_metric_scatter_df(
    year_df: pd.DataFrame,
    compare_dimension: str,
    x_metric: str,
    y_metric: str,
    size_metric: str | None,
    top_n: int,
) -> pd.DataFrame:
    required_metrics = [x_metric, y_metric]
    if size_metric:
        required_metrics.append(size_metric)

    metric_df = year_df[year_df["metric_name"].isin(required_metrics)].copy()
    if metric_df.empty:
        return pd.DataFrame()

    grouped_df = (
        metric_df.groupby([compare_dimension, "metric_name"])["value"]
        .mean()
        .reset_index()
    )
    pivot_df = (
        grouped_df.pivot(index=compare_dimension, columns="metric_name", values="value")
        .reset_index()
    )
    pivot_df.columns.name = None

    required_columns = [compare_dimension, x_metric, y_metric]
    if size_metric:
        required_columns.append(size_metric)
    pivot_df = pivot_df.dropna(subset=required_columns)
    if pivot_df.empty:
        return pivot_df

    if size_metric:
        ranking_series = pivot_df[size_metric].abs()
    else:
        ranking_series = pivot_df[x_metric].abs() + pivot_df[y_metric].abs()

    pivot_df = pivot_df.assign(__ranking_value=ranking_series)
    pivot_df = pivot_df.sort_values("__ranking_value", ascending=False).head(top_n)
    return pivot_df.drop(columns=["__ranking_value"])


def render_scatter_page(data, filters_state):
    i18n = get_i18n()
    exporter = ChartExporter(i18n, legend_position=filters_state.legend_position)

    st.title(i18n("nav_scatter"))
    st.caption(i18n("scatter_page_description"))

    dimension_labels = get_dimension_labels(i18n)
    compare_dimension = st.selectbox(
        i18n("scatter_dimension"),
        options=list(dimension_labels.keys()),
        format_func=lambda key: dimension_labels[key],
        key="scatter_dimension_select",
    )
    split_dimension = render_split_dimension_selector(i18n, "scatter")

    filtered_df = _get_filtered_df(data, filters_state, include_metrics=False)
    if filtered_df.empty:
        st.warning(i18n("no_data"))
        return

    available_metrics = sorted(filtered_df["metric_name"].dropna().unique().tolist())
    if len(available_metrics) < 2:
        st.warning(i18n("scatter_need_two_metrics"))
        return

    years = sorted(filtered_df["year"].dropna().unique().tolist())
    col1, col2 = st.columns(2)
    with col1:
        selected_year = st.selectbox(
            i18n("scatter_year"),
            options=years,
            index=len(years) - 1,
            key="scatter_year",
        )
    with col2:
        x_metric = st.selectbox(
            i18n("scatter_x_metric"),
            options=available_metrics,
            index=_default_metric_index(available_metrics, "Number" if "Number" in available_metrics else "number"),
            key="scatter_x_metric",
        )

    col3, col4 = st.columns(2)
    with col3:
        y_metric = st.selectbox(
            i18n("scatter_y_metric"),
            options=available_metrics,
            index=_default_metric_index(available_metrics, "Rate" if "Rate" in available_metrics else "rate", fallback_index=1),
            key="scatter_y_metric",
        )
    with col4:
        bubble_metric = st.selectbox(
            i18n("scatter_size_metric"),
            options=[METRIC_NONE, *available_metrics],
            format_func=lambda value: i18n("scatter_size_none") if value == METRIC_NONE else value,
            index=_default_metric_index([METRIC_NONE, *available_metrics], "Number" if "Number" in available_metrics else "number", fallback_index=0),
            key="scatter_size_metric",
        )

    bubble_metric = None if bubble_metric == METRIC_NONE else bubble_metric

    options = [i18n("tab_scatter_compare"), i18n("tab_scatter_bubble")]
    selected_tab = render_subnav(options, key="scatter_subnav")
    selected_tab_label_key = "tab_scatter_compare" if selected_tab == i18n("tab_scatter_compare") else "tab_scatter_bubble"
    export_view_state = {
        "scatter_dimension_select": compare_dimension,
        "scatter_year": selected_year,
        "scatter_x_metric": x_metric,
        "scatter_y_metric": y_metric,
        "scatter_size_metric": bubble_metric or METRIC_NONE,
        "split_dimension_scatter": split_dimension or "__none__",
    }
    split_groups = get_split_groups(filtered_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    for index, (split_value, split_df) in enumerate(split_groups):
        year_df = split_df[split_df["year"] == selected_year].copy()
        merged_df = _build_metric_scatter_df(
            year_df,
            compare_dimension=compare_dimension,
            x_metric=x_metric,
            y_metric=y_metric,
            size_metric=bubble_metric if selected_tab == i18n("tab_scatter_bubble") else None,
            top_n=filters_state.top_n,
        )
        if merged_df.empty:
            continue
        raw_table_df = year_df[
            year_df[compare_dimension].isin(merged_df[compare_dimension].tolist())
            & year_df["metric_name"].isin(
                [x_metric, y_metric, *( [bubble_metric] if bubble_metric and selected_tab == i18n("tab_scatter_bubble") else [])]
            )
        ].copy()

        if selected_tab == i18n("tab_scatter_compare"):
            fig = exporter.create_scatter_comparison(
                df=merged_df,
                x_col=x_metric,
                y_col=y_metric,
                text_col=compare_dimension,
                x_title=i18n("scatter_metric_axis_title", metric=x_metric, year=selected_year),
                y_title=i18n("scatter_metric_axis_title", metric=y_metric, year=selected_year),
            )
            export_key = "scatter_compare"
            chart_export_config = {
                "name": "scatter",
                "chart_type": "scatter_comparison",
                "x_col": x_metric,
                "y_col": y_metric,
                "text_col": compare_dimension,
                "x_title": i18n("scatter_metric_axis_title", metric=x_metric, year=selected_year),
                "y_title": i18n("scatter_metric_axis_title", metric=y_metric, year=selected_year),
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
                "top_n": filters_state.top_n,
                "split_dimension": split_dimension,
            }
        else:
            fig = exporter.create_scatter_comparison(
                df=merged_df,
                x_col=x_metric,
                y_col=y_metric,
                size_col=bubble_metric,
                text_col=compare_dimension,
                x_title=i18n("scatter_metric_axis_title", metric=x_metric, year=selected_year),
                y_title=i18n("scatter_metric_axis_title", metric=y_metric, year=selected_year),
            )
            export_key = "scatter_bubble"
            chart_export_config = {
                "name": "bubble",
                "chart_type": "scatter_comparison",
                "x_col": x_metric,
                "y_col": y_metric,
                "size_col": bubble_metric,
                "text_col": compare_dimension,
                "x_title": i18n("scatter_metric_axis_title", metric=x_metric, year=selected_year),
                "y_title": i18n("scatter_metric_axis_title", metric=y_metric, year=selected_year),
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
                "top_n": filters_state.top_n,
                "split_dimension": split_dimension,
            }

        target_container = chart_columns[index % 2] if split_dimension else st.container()
        with target_container:
            title = format_split_group_title(i18n, split_dimension, split_value)
            if title:
                st.subheader(title)
            unique_suffix = sanitize_key_fragment(split_value) if split_value else "combined"
            st.plotly_chart(
                fig,
                use_container_width=split_dimension is not None,
                width=None if split_dimension else filters_state.chart_width,
                height=filters_state.chart_height,
            )
            render_chart_data_table(raw_table_df, i18n)
            export_title = i18n("export_settings") if not title else f"{i18n('export_settings')} · {split_value}"
            with st.expander(export_title):
                exporter.render_download_buttons(
                    fig,
                    unique_id=f"{export_key}_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"{export_key}_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key="scatter",
                        subtab_key="scatter_subnav",
                        subtab_label_key=selected_tab_label_key,
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        merged_df,
                        metadata={
                            "page_key": "scatter",
                            "chart_name": export_key,
                            "year": selected_year,
                            "x_metric": x_metric,
                            "y_metric": y_metric,
                            "size_metric": bubble_metric,
                            "split_value": split_value,
                        },
                    ),
                )