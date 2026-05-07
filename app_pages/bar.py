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


def _bar_dimension_selector(i18n, key_suffix: str) -> tuple[str, dict[str, str]]:
    dimension_labels = get_dimension_labels(i18n)
    selected_dimension = st.selectbox(
        i18n("ranking_dimension"),
        options=list(dimension_labels.keys()),
        format_func=lambda key: dimension_labels[key],
        key=f"bar_dimension_{key_suffix}",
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


def _render_grouped_bar_tab(data, filters_state, exporter, i18n):
    selected_dimension, dimension_labels = _bar_dimension_selector(i18n, "grouped")
    filtered_df = _get_filtered_df(data, filters_state)
    if filtered_df.empty:
        st.warning(i18n("no_data"))
        return
    split_dimension = render_split_dimension_selector(i18n, "bar_grouped")

    years = sorted(filtered_df["year"].dropna().unique().tolist())
    if len(years) < 2:
        st.warning(i18n("need_two_years"))
        return

    col1, col2 = st.columns(2)
    with col1:
        start_year = st.selectbox(i18n("compare_start_year"), options=years, index=0, key="bar_grouped_start_year")
    with col2:
        end_year = st.selectbox(i18n("compare_end_year"), options=years, index=len(years) - 1, key="bar_grouped_end_year")

    chart_export_config = {
        "name": "grouped_bar",
        "chart_type": "grouped_bar",
        "x_col": selected_dimension,
        "y_col": "value",
        "color_col": "year_label",
        "x_title": dimension_labels[selected_dimension],
        "y_title": i18n("col_value"),
        "legend_position": filters_state.legend_position,
        "default_width": filters_state.chart_width,
        "default_height": filters_state.chart_height,
        "top_n": filters_state.top_n,
        "split_dimension": split_dimension,
    }
    export_view_state = {
        "bar_dimension_grouped": selected_dimension,
        "bar_grouped_start_year": start_year,
        "bar_grouped_end_year": end_year,
        "split_dimension_bar_grouped": split_dimension or "__none__",
    }

    split_groups = get_split_groups(filtered_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    for index, (split_value, split_df) in enumerate(split_groups):
        comparison_df = (
            split_df[split_df["year"].isin([start_year, end_year])]
            .groupby([selected_dimension, "year"])
            .agg({"value": "sum"})
            .reset_index()
        )
        top_values = (
            comparison_df.groupby(selected_dimension)["value"]
            .sum()
            .sort_values(ascending=False)
            .head(filters_state.top_n)
            .index.tolist()
        )
        comparison_df = comparison_df[comparison_df[selected_dimension].isin(top_values)]
        comparison_df["year_label"] = comparison_df["year"].astype(str)
        raw_table_df = split_df[
            split_df["year"].isin([start_year, end_year])
            & split_df[selected_dimension].isin(top_values)
        ].copy()

        fig = exporter.create_grouped_bar(
            df=comparison_df,
            x_col=selected_dimension,
            y_col="value",
            color_col="year_label",
            x_title=dimension_labels[selected_dimension],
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
            export_title = i18n("export_settings") if not title else f"{i18n('export_settings')} · {split_value}"
            with st.expander(export_title):
                exporter.render_download_buttons(
                    fig,
                    unique_id=f"bar_grouped_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"bar_grouped_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key="bar",
                        subtab_key="bar_subnav",
                        subtab_label_key="tab_bar_grouped",
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        comparison_df,
                        metadata={
                            "page_key": "bar",
                            "chart_name": "grouped_bar",
                            "split_value": split_value,
                        },
                    ),
                )


def _render_waterfall_tab(data, filters_state, exporter, i18n):
    selected_dimension, dimension_labels = _bar_dimension_selector(i18n, "waterfall")
    filtered_df = _get_filtered_df(data, filters_state)
    if filtered_df.empty:
        st.warning(i18n("no_data"))
        return
    split_dimension = render_split_dimension_selector(i18n, "bar_waterfall")

    years = sorted(filtered_df["year"].dropna().unique().tolist())
    if len(years) < 2:
        st.warning(i18n("need_two_years"))
        return

    start_year, end_year = int(years[0]), int(years[-1])
    chart_export_config = {
        "name": "waterfall",
        "chart_type": "waterfall",
        "x_col": selected_dimension,
        "y_col": "value",
        "x_title": dimension_labels[selected_dimension],
        "y_title": i18n("col_absolute_change"),
        "legend_position": filters_state.legend_position,
        "default_width": filters_state.chart_width,
        "default_height": filters_state.chart_height,
        "top_n": filters_state.top_n,
        "split_dimension": split_dimension,
    }
    export_view_state = {
        "bar_dimension_waterfall": selected_dimension,
        "split_dimension_bar_waterfall": split_dimension or "__none__",
    }
    split_groups = get_split_groups(filtered_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    for index, (split_value, split_df) in enumerate(split_groups):
        start_df = (
            split_df[split_df["year"] == start_year]
            .groupby(selected_dimension)["value"]
            .sum()
            .reset_index(name="value_start")
        )
        end_df = (
            split_df[split_df["year"] == end_year]
            .groupby(selected_dimension)["value"]
            .sum()
            .reset_index(name="value_end")
        )
        change_df = start_df.merge(end_df, on=selected_dimension, how="inner")
        change_df["value"] = change_df["value_end"] - change_df["value_start"]
        change_df = change_df.sort_values("value", ascending=False).head(filters_state.top_n)
        raw_table_df = split_df[
            split_df["year"].isin([start_year, end_year])
            & split_df[selected_dimension].isin(change_df[selected_dimension].tolist())
        ].copy()

        fig = exporter.create_waterfall(
            df=change_df,
            x_col=selected_dimension,
            y_col="value",
            x_title=dimension_labels[selected_dimension],
            y_title=i18n("col_absolute_change"),
        )
        target_container = chart_columns[index % 2] if split_dimension else st.container()
        with target_container:
            title = format_split_group_title(i18n, split_dimension, split_value)
            if title:
                st.subheader(title)
            st.caption(i18n("waterfall_year_caption", start_year=start_year, end_year=end_year))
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
                    unique_id=f"bar_waterfall_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"bar_waterfall_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key="bar",
                        subtab_key="bar_subnav",
                        subtab_label_key="tab_bar_waterfall",
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        change_df,
                        metadata={
                            "page_key": "bar",
                            "chart_name": "waterfall",
                            "split_value": split_value,
                        },
                    ),
                )


def render_bar_page(data, filters_state):
    i18n = get_i18n()
    exporter = ChartExporter(i18n, legend_position=filters_state.legend_position)

    st.title(i18n("nav_bar"))
    st.caption(i18n("bar_page_description"))

    options = [
        i18n("tab_bar_grouped"),
        i18n("tab_bar_waterfall"),
    ]
    selected_tab = render_subnav(options, key="bar_subnav")

    if selected_tab == i18n("tab_bar_grouped"):
        _render_grouped_bar_tab(data, filters_state, exporter, i18n)
    else:
        _render_waterfall_tab(data, filters_state, exporter, i18n)