from __future__ import annotations

import pandas as pd
import streamlit as st

from components.charts import ChartExporter
from components.i18n import get_i18n
from components.split_controls import (
    format_split_group_title,
    get_split_groups,
    render_split_dimension_selector,
    sanitize_key_fragment,
)
from components.view_state import build_chart_data_payload, build_chart_export_payload, render_chart_data_table


def render_forecast(data, filters_state, show_header: bool = True):
    i18n = get_i18n()
    exporter = ChartExporter(
        i18n,
        legend_position=filters_state.legend_position,
        show_confidence_interval=filters_state.show_confidence_interval,
    )

    if show_header:
        st.title(i18n("forecast_title"))
        st.caption(i18n("forecast_description"))

    split_dimension = render_split_dimension_selector(i18n, "forecast")
    chart_export_config = {
        "name": "forecast",
        "chart_type": "forecast",
        "x_col": "year",
        "y_col": "value",
        "color_col": "cause_name",
        "x_title": i18n("col_year"),
        "y_title": i18n("col_value"),
        "legend_position": filters_state.legend_position,
        "show_confidence_interval": filters_state.show_confidence_interval,
        "legend_sort": filters_state.legend_sort,
        "default_width": filters_state.chart_width,
        "default_height": filters_state.chart_height,
        "forecast_horizon": filters_state.forecast_horizon,
        "split_dimension": split_dimension,
    }
    export_view_state = {
        "split_dimension_forecast": split_dimension or "__none__",
    }

    if not filters_state.cause_names:
        st.warning(i18n("select_cancer_prompt"))
        return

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

    split_groups = get_split_groups(filtered_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    first_forecast_df = pd.DataFrame()
    for index, (split_value, split_df) in enumerate(split_groups):
        historical_df = (
            split_df.groupby(["year", "cause_name"]).agg({"value": "mean"}).reset_index()
        )
        forecast_df = exporter.linear_regression_forecast(
            df=historical_df,
            x_col="year",
            y_col="value",
            color_col="cause_name",
            horizon=filters_state.forecast_horizon,
        )
        raw_table_df = split_df.copy()
        if index == 0:
            first_forecast_df = forecast_df

        fig = exporter.create_forecast_chart(
            historical_df=historical_df,
            forecast_df=forecast_df,
            x_col="year",
            y_col="value",
            color_col="cause_name",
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
            export_title = i18n("export_settings") if not title else f"{i18n('export_settings')} · {split_value}"
            with st.expander(export_title):
                exporter.render_download_buttons(
                    fig,
                    unique_id=f"forecast_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"forecast_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key="line",
                        subtab_key="line_subnav",
                        subtab_label_key="tab_line_forecast",
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        {
                            "historical": historical_df,
                            "forecast": forecast_df,
                        },
                        metadata={
                            "page_key": "line",
                            "chart_name": "forecast",
                            "split_value": split_value,
                        },
                    ),
                )

    with st.expander("Configuration"):
        from components.config_panel import render_config_panel
        from components.chart_config import ChartConfig

        chart_config = ChartConfig(
            config_dict={
                "name": "forecast",
                "chart_type": "forecast",
                "x_col": "year",
                "y_col": "value",
                "color_col": "cause_name",
                "x_title": i18n("col_year"),
                "y_title": i18n("col_value"),
                "legend_position": filters_state.legend_position,
                "show_confidence_interval": filters_state.show_confidence_interval,
                "legend_sort": filters_state.legend_sort,
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
                "forecast_horizon": filters_state.forecast_horizon,
            }
        )

        render_config_panel(chart_config, filters_state, unique_id="forecast")

    if split_dimension is None and not first_forecast_df.empty:
        st.subheader(i18n("subheader_forecast_details"))
        st.dataframe(
            first_forecast_df,
            use_container_width=True,
            hide_index=True,
        )
