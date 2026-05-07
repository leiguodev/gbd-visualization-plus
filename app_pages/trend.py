from __future__ import annotations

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
from components.view_state import build_chart_data_payload, build_chart_export_payload, render_chart_data_table


def render_trend(data, filters_state, show_header: bool = True):
    i18n = get_i18n()
    exporter = ChartExporter(
        i18n,
        legend_position=filters_state.legend_position,
        show_confidence_interval=filters_state.show_confidence_interval,
        legend_sort=filters_state.legend_sort,
    )

    if show_header:
        st.title(i18n("trend_title"))
        st.caption(i18n("trend_description"))

    dimension_labels = get_dimension_labels(i18n)
    group_by = st.selectbox(
        i18n("group_by_dimension"),
        options=list(dimension_labels.keys()),
        format_func=lambda key: dimension_labels[key],
        index=0,
        key="trend_group_by",
    )
    split_dimension = render_split_dimension_selector(i18n, "trend")
    chart_export_config = {
        "name": "trend",
        "chart_type": "line",
        "x_col": "year",
        "y_col": "value",
        "color_col": group_by,
        "x_title": i18n("col_year"),
        "y_title": i18n("col_value"),
        "legend_position": filters_state.legend_position,
        "show_confidence_interval": filters_state.show_confidence_interval,
        "legend_sort": filters_state.legend_sort,
        "split_dimension": split_dimension,
        "default_width": filters_state.chart_width,
        "default_height": filters_state.chart_height,
    }
    export_view_state = {
        "trend_group_by": group_by,
        "split_dimension_trend": split_dimension or "__none__",
    }

    if group_by == "cause_name" and not filters_state.cause_names:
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

    import pandas as pd
    filtered_df = filtered_df.copy()
    filtered_df["value"] = pd.to_numeric(filtered_df["value"], errors="coerce")
    split_groups = get_split_groups(filtered_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    for index, (split_value, split_df) in enumerate(split_groups):
        aggregated = (
            split_df.groupby(["year", group_by]).agg({"value": "mean"}).reset_index()
        )
        trend_data = exporter.linear_regression_forecast(
            df=aggregated,
            x_col="year",
            y_col="value",
            color_col=group_by,
            horizon=0,
        )

        trend_df = aggregated
        upper_col = None
        lower_col = None
        if not trend_data.empty and filters_state.show_confidence_interval:
            trend_df = aggregated.merge(
                trend_data[["year", group_by, "upper", "lower"]],
                on=["year", group_by],
                how="left",
            )
            upper_col = "upper"
            lower_col = "lower"

        raw_table_df = split_df.copy()

        fig = exporter.create_line_chart(
            df=trend_df,
            x_col="year",
            y_col="value",
            color_col=group_by,
            x_title=i18n("col_year"),
            y_title=i18n("col_value"),
            upper_col=upper_col,
            lower_col=lower_col,
            sort_by_value=filters_state.legend_sort == "by_value",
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
                    unique_id=f"trend_{group_by}_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"trend_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key="line",
                        subtab_key="line_subnav",
                        subtab_label_key="tab_line_trend",
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        trend_df,
                        metadata={
                            "page_key": "line",
                            "chart_name": "trend",
                            "group_by": group_by,
                            "split_value": split_value,
                        },
                    ),
                )

    if filters_state.show_filter_caption:
        location_str = (
            ", ".join(filters_state.location_names)
            if filters_state.location_names
            else "All"
        )
        sex_str = (
            ", ".join(filters_state.sex_names) if filters_state.sex_names else "All"
        )
        measure_str = filters_state.measures[0] if filters_state.measures else "N/A"
        metric_str = filters_state.metrics[0] if filters_state.metrics else "N/A"
        age_group_str = (
            ", ".join(filters_state.age_groups) if filters_state.age_groups else "All"
        )

        st.markdown(
            f"**Filter:** Location: {location_str} | Sex: {sex_str} | Measure: {measure_str} | Metric: {metric_str} | Age Group: {age_group_str}"
        )

    if filters_state.user_annotation:
        st.markdown(f"*Note: {filters_state.user_annotation}*")

    with st.expander("Configuration"):
        from components.config_panel import render_config_panel
        from components.chart_config import ChartConfig

        chart_config = ChartConfig(
            config_dict={
                "name": "trend",
                "chart_type": "line",
                "x_col": "year",
                "y_col": "value",
                "color_col": group_by,
                "x_title": i18n("col_year"),
                "y_title": i18n("col_value"),
                "legend_position": filters_state.legend_position,
                "show_confidence_interval": filters_state.show_confidence_interval,
                "legend_sort": filters_state.legend_sort,
                "split_dimension": split_dimension,
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
            }
        )

        render_config_panel(chart_config, filters_state, unique_id="trend")
