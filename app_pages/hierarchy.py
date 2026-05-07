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


def render_hierarchy_page(data, filters_state):
    i18n = get_i18n()
    exporter = ChartExporter(i18n, legend_position=filters_state.legend_position)

    st.title(i18n("nav_hierarchy"))
    st.caption(i18n("hierarchy_page_description"))

    dimension_labels = get_dimension_labels(i18n)
    hierarchy_dimension = st.selectbox(
        i18n("hierarchy_dimension"),
        options=list(dimension_labels.keys()),
        format_func=lambda key: dimension_labels[key],
        index=0,
        key="hierarchy_dimension_select",
    )
    split_dimension = render_split_dimension_selector(i18n, "hierarchy")
    aggregation = st.selectbox(
        i18n("filter_aggregation"),
        options=["sum", "mean"],
        index=0,
        key="hierarchy_aggregation",
    )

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
    options = [i18n("nav_pie"), i18n("nav_treemap"), i18n("nav_sunburst")]
    selected_tab = render_subnav(options, key="hierarchy_subnav")
    tab_label_lookup = {
        i18n("nav_pie"): "nav_pie",
        i18n("nav_treemap"): "nav_treemap",
        i18n("nav_sunburst"): "nav_sunburst",
    }
    export_view_state = {
        "hierarchy_dimension_select": hierarchy_dimension,
        "hierarchy_aggregation": aggregation,
        "split_dimension_hierarchy": split_dimension or "__none__",
    }
    split_groups = get_split_groups(filtered_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    for index, (split_value, split_df) in enumerate(split_groups):
        hierarchy_df = (
            split_df.groupby(hierarchy_dimension)
            .agg({"value": aggregation})
            .reset_index()
            .dropna(subset=[hierarchy_dimension, "value"])
        )
        raw_table_df = split_df[split_df[hierarchy_dimension].isin(hierarchy_df[hierarchy_dimension].tolist())].copy()

        if selected_tab == i18n("nav_pie"):
            fig = exporter.create_pie_chart(
                df=hierarchy_df,
                values_col="value",
                names_col=hierarchy_dimension,
            )
            export_key = "hierarchy_pie"
            chart_export_config = {
                "name": "pie",
                "chart_type": "pie",
                "values_col": "value",
                "names_col": hierarchy_dimension,
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
                "aggregation": aggregation,
                "split_dimension": split_dimension,
            }
        elif selected_tab == i18n("nav_treemap"):
            fig = exporter.create_treemap(
                df=hierarchy_df,
                path_col=hierarchy_dimension,
                values_col="value",
            )
            export_key = "hierarchy_treemap"
            chart_export_config = {
                "name": "treemap",
                "chart_type": "treemap",
                "path_col": hierarchy_dimension,
                "values_col": "value",
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
                "aggregation": aggregation,
                "split_dimension": split_dimension,
            }
        else:
            fig = exporter.create_sunburst(
                df=hierarchy_df,
                path_col=hierarchy_dimension,
                values_col="value",
            )
            export_key = "hierarchy_sunburst"
            chart_export_config = {
                "name": "sunburst",
                "chart_type": "sunburst",
                "path_col": hierarchy_dimension,
                "values_col": "value",
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
                "aggregation": aggregation,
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
                        page_key="hierarchy",
                        subtab_key="hierarchy_subnav",
                        subtab_label_key=tab_label_lookup[selected_tab],
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        hierarchy_df,
                        metadata={
                            "page_key": "hierarchy",
                            "chart_name": export_key,
                            "split_value": split_value,
                        },
                    ),
                )

    with st.expander(i18n("plotly_recommendations")):
        st.markdown(
            "\n".join(
                [
                    f"- {i18n('plotly_reco_line')}",
                    f"- {i18n('plotly_reco_bar')}",
                    f"- {i18n('plotly_reco_distribution')}",
                    f"- {i18n('plotly_reco_hierarchy')}",
                ]
            )
        )