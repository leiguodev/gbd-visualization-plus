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


def render_distribution_page(data, filters_state):
    i18n = get_i18n()
    exporter = ChartExporter(i18n, legend_position=filters_state.legend_position)

    st.title(i18n("nav_distribution"))
    st.caption(i18n("distribution_page_description"))

    dimension_labels = get_dimension_labels(i18n)
    distribution_dimension = st.selectbox(
        i18n("distribution_dimension"),
        options=list(dimension_labels.keys()),
        format_func=lambda key: dimension_labels[key],
        index=0,
        key="distribution_dimension_select",
    )
    split_dimension = render_split_dimension_selector(i18n, "distribution")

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
        st.warning(i18n("no_data"))
        return

    filtered_df = filtered_df.copy()
    filtered_df["value"] = pd.to_numeric(filtered_df["value"], errors="coerce")
    filtered_df = filtered_df.dropna(subset=["value", distribution_dimension])

    options = [i18n("nav_box"), i18n("nav_violin"), i18n("nav_histogram")]
    selected_tab = render_subnav(options, key="distribution_subnav")
    tab_label_lookup = {
        i18n("nav_box"): "nav_box",
        i18n("nav_violin"): "nav_violin",
        i18n("nav_histogram"): "nav_histogram",
    }
    export_view_state = {
        "distribution_dimension_select": distribution_dimension,
        "split_dimension_distribution": split_dimension or "__none__",
    }

    split_groups = get_split_groups(filtered_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    for index, (split_value, split_df) in enumerate(split_groups):
        if selected_tab == i18n("nav_box"):
            fig = exporter.create_box_plot(
                df=split_df,
                x_col=distribution_dimension,
                y_col="value",
                color_col=distribution_dimension,
                x_title=dimension_labels[distribution_dimension],
                y_title=i18n("col_value"),
            )
            export_key = "distribution_box"
            chart_export_config = {
                "name": "box",
                "chart_type": "box",
                "x_col": distribution_dimension,
                "y_col": "value",
                "color_col": distribution_dimension,
                "x_title": dimension_labels[distribution_dimension],
                "y_title": i18n("col_value"),
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
                "split_dimension": split_dimension,
            }
        elif selected_tab == i18n("nav_violin"):
            fig = exporter.create_violin_plot(
                df=split_df,
                x_col=distribution_dimension,
                y_col="value",
                color_col=distribution_dimension,
                x_title=dimension_labels[distribution_dimension],
                y_title=i18n("col_value"),
            )
            export_key = "distribution_violin"
            chart_export_config = {
                "name": "violin",
                "chart_type": "violin",
                "x_col": distribution_dimension,
                "y_col": "value",
                "color_col": distribution_dimension,
                "x_title": dimension_labels[distribution_dimension],
                "y_title": i18n("col_value"),
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
                "split_dimension": split_dimension,
            }
        else:
            fig = exporter.create_histogram(
                df=split_df,
                x_col="value",
                color_col=distribution_dimension,
                x_title=i18n("col_value"),
                y_title=i18n("histogram_count"),
            )
            export_key = "distribution_histogram"
            chart_export_config = {
                "name": "histogram",
                "chart_type": "histogram",
                "x_col": "value",
                "color_col": distribution_dimension,
                "x_title": i18n("col_value"),
                "y_title": i18n("histogram_count"),
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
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
            render_chart_data_table(split_df, i18n)
            export_title = i18n("export_settings") if not title else f"{i18n('export_settings')} · {split_value}"
            with st.expander(export_title):
                exporter.render_download_buttons(
                    fig,
                    unique_id=f"{export_key}_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"{export_key}_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key="distribution",
                        subtab_key="distribution_subnav",
                        subtab_label_key=tab_label_lookup[selected_tab],
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        split_df,
                        metadata={
                            "page_key": "distribution",
                            "chart_name": export_key,
                            "split_value": split_value,
                        },
                    ),
                )