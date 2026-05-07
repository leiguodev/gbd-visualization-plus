from __future__ import annotations

import pandas as pd
import streamlit as st

from app_pages.forecast import render_forecast
from app_pages.trend import render_trend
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


def _line_dimension_selector(i18n, key_suffix: str) -> tuple[str, dict[str, str]]:
    dimension_labels = get_dimension_labels(i18n)
    selected_dimension = st.selectbox(
        i18n("group_by_dimension"),
        options=list(dimension_labels.keys()),
        format_func=lambda key: dimension_labels[key],
        key=f"line_dimension_{key_suffix}",
    )
    return selected_dimension, dimension_labels


def _get_filtered_df(data, filters_state) -> pd.DataFrame:
    filtered_df = data.filter(
        cause_names=filters_state.cause_names,
        location_names=filters_state.location_names,
        sex_names=filters_state.sex_names,
        measures=filters_state.measures,
        metrics=filters_state.metrics,
        age_groups=filters_state.age_groups,
        year_range=filters_state.year_range,
    )
    if filtered_df.empty:
        return filtered_df

    filtered_df = filtered_df.copy()
    filtered_df["value"] = pd.to_numeric(filtered_df["value"], errors="coerce")
    return filtered_df.dropna(subset=["value", "year"])


def _render_area_tab(data, filters_state, exporter, i18n):
    selected_dimension, dimension_labels = _line_dimension_selector(i18n, "area")
    filtered_df = _get_filtered_df(data, filters_state)
    if filtered_df.empty:
        st.warning(i18n("no_data"))
        return
    split_dimension = render_split_dimension_selector(i18n, "line_area")
    chart_export_config = {
        "name": "area",
        "chart_type": "area",
        "x_col": "year",
        "y_col": "value",
        "color_col": selected_dimension,
        "x_title": i18n("col_year"),
        "y_title": i18n("col_value"),
        "legend_position": filters_state.legend_position,
        "default_width": filters_state.chart_width,
        "default_height": filters_state.chart_height,
        "split_dimension": split_dimension,
    }
    export_view_state = {
        "line_dimension_area": selected_dimension,
        "split_dimension_line_area": split_dimension or "__none__",
    }

    split_groups = get_split_groups(filtered_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    for index, (split_value, split_df) in enumerate(split_groups):
        raw_table_df = split_df.copy()
        area_df = (
            split_df.groupby(["year", selected_dimension])
            .agg({"value": "mean"})
            .reset_index()
        )
        fig = exporter.create_area_chart(
            df=area_df,
            x_col="year",
            y_col="value",
            color_col=selected_dimension,
            x_title=i18n("col_year"),
            y_title=i18n("col_value"),
        )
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
            st.caption(
                i18n("chart_dimension_caption", dimension=dimension_labels[selected_dimension])
            )
            export_title = i18n("export_settings") if not title else f"{i18n('export_settings')} · {split_value}"
            with st.expander(export_title):
                exporter.render_download_buttons(
                    fig,
                    unique_id=f"line_area_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"line_area_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key="line",
                        subtab_key="line_subnav",
                        subtab_label_key="tab_line_area",
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        area_df,
                        metadata={
                            "page_key": "line",
                            "chart_name": "area",
                            "split_value": split_value,
                        },
                    ),
                )


def _render_slope_tab(data, filters_state, exporter, i18n):
    selected_dimension, dimension_labels = _line_dimension_selector(i18n, "slope")
    filtered_df = _get_filtered_df(data, filters_state)
    if filtered_df.empty:
        st.warning(i18n("no_data"))
        return
    split_dimension = render_split_dimension_selector(i18n, "line_slope")
    chart_export_config = {
        "name": "slope",
        "chart_type": "slope",
        "x_col": "year",
        "y_col": "value",
        "color_col": selected_dimension,
        "x_title": i18n("col_year"),
        "y_title": i18n("col_value"),
        "legend_position": filters_state.legend_position,
        "default_width": filters_state.chart_width,
        "default_height": filters_state.chart_height,
        "top_n": filters_state.top_n,
        "split_dimension": split_dimension,
    }
    export_view_state = {
        "line_dimension_slope": selected_dimension,
        "split_dimension_line_slope": split_dimension or "__none__",
    }

    years = sorted(filtered_df["year"].dropna().unique().tolist())
    if len(years) < 2:
        st.warning(i18n("need_two_years"))
        return

    start_year, end_year = int(years[0]), int(years[-1])
    st.caption(i18n("slope_year_caption", start_year=start_year, end_year=end_year))

    split_groups = get_split_groups(filtered_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    for index, (split_value, split_df) in enumerate(split_groups):
        slope_df = (
            split_df[split_df["year"].isin([start_year, end_year])]
            .groupby(["year", selected_dimension])
            .agg({"value": "mean"})
            .reset_index()
        )
        value_order = (
            slope_df[slope_df["year"] == end_year]
            .sort_values("value", ascending=False)[selected_dimension]
            .head(filters_state.top_n)
            .tolist()
        )
        slope_df = slope_df[slope_df[selected_dimension].isin(value_order)]
        raw_table_df = split_df[
            split_df["year"].isin([start_year, end_year])
            & split_df[selected_dimension].isin(value_order)
        ].copy()
        fig = exporter.create_slope_chart(
            df=slope_df,
            x_col="year",
            y_col="value",
            color_col=selected_dimension,
            x_title=i18n("col_year"),
            y_title=i18n("col_value"),
        )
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
            st.caption(
                i18n("chart_dimension_caption", dimension=dimension_labels[selected_dimension])
            )
            export_title = i18n("export_settings") if not title else f"{i18n('export_settings')} · {split_value}"
            with st.expander(export_title):
                exporter.render_download_buttons(
                    fig,
                    unique_id=f"line_slope_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"line_slope_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key="line",
                        subtab_key="line_subnav",
                        subtab_label_key="tab_line_slope",
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        slope_df,
                        metadata={
                            "page_key": "line",
                            "chart_name": "slope",
                            "split_value": split_value,
                        },
                    ),
                )


def render_line_page(data, filters_state):
    i18n = get_i18n()
    exporter = ChartExporter(
        i18n,
        legend_position=filters_state.legend_position,
        show_confidence_interval=filters_state.show_confidence_interval,
        legend_sort=filters_state.legend_sort,
    )

    st.title(i18n("nav_line"))
    st.caption(i18n("line_page_description"))

    options = [
        i18n("tab_line_trend"),
        i18n("tab_line_forecast"),
        i18n("tab_line_area"),
        i18n("tab_line_slope"),
    ]
    selected_tab = render_subnav(options, key="line_subnav")

    if selected_tab == i18n("tab_line_trend"):
        render_trend(data, filters_state, show_header=False)
    elif selected_tab == i18n("tab_line_forecast"):
        render_forecast(data, filters_state, show_header=False)
    elif selected_tab == i18n("tab_line_area"):
        _render_area_tab(data, filters_state, exporter, i18n)
    else:
        _render_slope_tab(data, filters_state, exporter, i18n)