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


def _apply_heatmap_display_size(fig, filters_state) -> None:
    fig.update_layout(
        width=filters_state.chart_width,
        height=filters_state.chart_height,
    )


def _render_heatmap_panel(
    exporter,
    filters_state,
    i18n,
    filtered_df,
    x_col,
    y_col,
    x_title,
    y_title,
    aggregation,
    unique_id,
    config_payload,
    data_metadata,
):
    use_full_year_range = x_col == "year"
    year1_df = filtered_df if use_full_year_range else filtered_df[filtered_df["year"] == st.session_state.heatmap_year]
    heatmap_df1 = (
        year1_df.groupby([y_col, x_col])
        .agg({"value": aggregation})
        .reset_index()
    )

    if st.session_state.heatmap_compare_mode and not use_full_year_range:
        year2_df = filtered_df[filtered_df["year"] == st.session_state.heatmap_compare_year]
        heatmap_df2 = (
            year2_df.groupby([y_col, x_col])
            .agg({"value": aggregation})
            .reset_index()
        )

        all_values = heatmap_df1["value"].tolist() + heatmap_df2["value"].tolist()
        zmin, zmax = min(all_values), max(all_values)

        col_left, col_right = st.columns(2)
        with col_left:
            st.subheader(f"Year {st.session_state.heatmap_year}")
            fig1 = exporter.create_heatmap(
                df=heatmap_df1,
                x_col=x_col,
                y_col=y_col,
                z_col="value",
                x_title=x_title,
                y_title=y_title,
                zmin=zmin,
                zmax=zmax,
            )
            _apply_heatmap_display_size(fig1, filters_state)
            st.plotly_chart(
                fig1,
                use_container_width=False,
                width=filters_state.chart_width,
                height=filters_state.chart_height,
            )
            render_chart_data_table(year1_df, i18n)
            with st.expander(i18n("export_settings")):
                exporter.render_download_buttons(
                    fig1,
                    unique_id=f"{unique_id}_year1",
                    file_name_prefix=f"{unique_id}_year1",
                    config_payload=config_payload,
                    data_payload=build_chart_data_payload(
                        heatmap_df1,
                        metadata={**data_metadata, "year": st.session_state.heatmap_year},
                    ),
                )

        with col_right:
            st.subheader(f"Year {st.session_state.heatmap_compare_year}")
            fig2 = exporter.create_heatmap(
                df=heatmap_df2,
                x_col=x_col,
                y_col=y_col,
                z_col="value",
                x_title=x_title,
                y_title=y_title,
                zmin=zmin,
                zmax=zmax,
            )
            _apply_heatmap_display_size(fig2, filters_state)
            st.plotly_chart(
                fig2,
                use_container_width=False,
                width=filters_state.chart_width,
                height=filters_state.chart_height,
            )
            render_chart_data_table(year2_df, i18n)
            with st.expander(i18n("export_settings")):
                exporter.render_download_buttons(
                    fig2,
                    unique_id=f"{unique_id}_year2",
                    file_name_prefix=f"{unique_id}_year2",
                    config_payload=config_payload,
                    data_payload=build_chart_data_payload(
                        heatmap_df2,
                        metadata={
                            **data_metadata,
                            "year": st.session_state.heatmap_compare_year,
                        },
                    ),
                )
    else:
        fig = exporter.create_heatmap(
            df=heatmap_df1,
            x_col=x_col,
            y_col=y_col,
            z_col="value",
            x_title=x_title,
            y_title=y_title,
        )
        _apply_heatmap_display_size(fig, filters_state)

        st.plotly_chart(
            fig,
            use_container_width=False,
            width=filters_state.chart_width,
            height=filters_state.chart_height,
        )
        render_chart_data_table(year1_df, i18n)

        with st.expander(i18n("export_settings")):
            exporter.render_download_buttons(
                fig,
                unique_id=unique_id,
                file_name_prefix=unique_id,
                config_payload=config_payload,
                data_payload=build_chart_data_payload(
                    heatmap_df1,
                    metadata={
                        **data_metadata,
                        **({"year": st.session_state.heatmap_year} if not use_full_year_range else {}),
                    },
                ),
            )


def render_heatmap(data, filters_state):
    i18n = get_i18n()
    exporter = ChartExporter(i18n, legend_position=filters_state.legend_position)

    st.title(i18n("heatmap_title"))
    st.caption(i18n("heatmap_description"))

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

    years = sorted(filtered_df["year"].unique())
    min_year, max_year = int(min(years)), int(max(years))

    if "heatmap_play" not in st.session_state:
        st.session_state.heatmap_play = False
    if "heatmap_year" not in st.session_state:
        st.session_state.heatmap_year = min_year
    if "heatmap_interval" not in st.session_state:
        st.session_state.heatmap_interval = 1.0
    if "heatmap_compare_mode" not in st.session_state:
        st.session_state.heatmap_compare_mode = False
    if "heatmap_compare_year" not in st.session_state:
        st.session_state.heatmap_compare_year = max_year

    col1, col2, col3, col4 = st.columns([1, 2, 1, 1])
    with col1:
        if st.button(
            "▶ Play" if not st.session_state.heatmap_play else "⏸ Pause",
            key="heatmap_play_btn",
        ):
            st.session_state.heatmap_play = not st.session_state.heatmap_play
            if st.session_state.heatmap_play:
                if st.session_state.heatmap_year >= max_year:
                    st.session_state.heatmap_year = min_year
    with col2:
        st.slider(
            "Year",
            min_value=min_year,
            max_value=max_year,
            value=st.session_state.heatmap_year,
            step=1,
            key="heatmap_year",
        )
    with col3:
        st.number_input(
            "Interval (s)",
            min_value=0.2,
            max_value=5.0,
            value=st.session_state.heatmap_interval,
            step=0.1,
            key="heatmap_interval",
        )
    with col4:
        aggregation = st.selectbox(
            i18n("filter_aggregation"),
            options=["mean", "sum"],
            index=0,
            key="heatmap_aggregation",
        )

    dimension_labels = {
        **get_dimension_labels(i18n),
        "year": i18n("col_year"),
    }
    axis_col1, axis_col2 = st.columns(2)
    with axis_col1:
        x_dimension = st.selectbox(
            i18n("heatmap_x_axis"),
            options=list(dimension_labels.keys()),
            format_func=lambda key: dimension_labels[key],
            index=2,
            key="heatmap_x_dimension",
        )
    with axis_col2:
        y_options = [key for key in dimension_labels.keys() if key != x_dimension]
        default_y_index = 0
        if "cause_name" in y_options:
            default_y_index = y_options.index("cause_name")
        y_dimension = st.selectbox(
            i18n("heatmap_y_axis"),
            options=y_options,
            format_func=lambda key: dimension_labels[key],
            index=default_y_index,
            key="heatmap_y_dimension",
        )
    split_dimension = render_split_dimension_selector(i18n, "heatmap")

    compare_mode = st.checkbox(
        i18n("compare_mode"),
        value=st.session_state.get("heatmap_compare_mode", False),
        key="heatmap_compare_mode",
    )

    if compare_mode:
        st.slider(
            i18n("compare_year"),
            min_value=min_year,
            max_value=max_year,
            value=st.session_state.heatmap_compare_year,
            step=1,
            key="heatmap_compare_year",
        )

    if st.session_state.heatmap_play:
        import time

        time.sleep(st.session_state.heatmap_interval)
        next_year = st.session_state.heatmap_year + 1
        if next_year > max_year:
            next_year = min_year
            st.session_state.heatmap_play = False
        st.session_state.heatmap_year = next_year
        st.rerun()

    export_view_state = {
        "heatmap_year": st.session_state.heatmap_year,
        "heatmap_aggregation": aggregation,
        "heatmap_compare_mode": st.session_state.heatmap_compare_mode,
        "heatmap_compare_year": st.session_state.heatmap_compare_year,
        "heatmap_x_dimension": x_dimension,
        "heatmap_y_dimension": y_dimension,
        "split_dimension_heatmap": split_dimension or "__none__",
    }
    split_groups = get_split_groups(filtered_df, split_dimension)
    for split_value, split_df in split_groups:
        title = format_split_group_title(i18n, split_dimension, split_value)
        if title:
            st.subheader(title)

        unique_suffix = sanitize_key_fragment(split_value) if split_value else "combined"
        unique_id = f"heatmap_{x_dimension}_{y_dimension}_{unique_suffix}"
        chart_export_config = {
            "name": "heatmap",
            "chart_type": "heatmap",
            "x_col": x_dimension,
            "y_col": y_dimension,
            "z_col": "value",
            "x_title": dimension_labels[x_dimension],
            "y_title": dimension_labels[y_dimension],
            "aggregation": aggregation,
            "default_width": filters_state.chart_width,
            "default_height": filters_state.chart_height,
            "split_dimension": split_dimension,
        }
        _render_heatmap_panel(
            exporter,
            filters_state,
            i18n,
            split_df,
            x_col=x_dimension,
            y_col=y_dimension,
            x_title=dimension_labels[x_dimension],
            y_title=dimension_labels[y_dimension],
            aggregation=aggregation,
            unique_id=unique_id,
            config_payload=build_chart_export_payload(
                chart_export_config,
                filters_state,
                page_key="heatmap",
                view_state=export_view_state,
            ),
            data_metadata={
                "page_key": "heatmap",
                "chart_name": "heatmap",
                "x_dimension": x_dimension,
                "y_dimension": y_dimension,
                "split_value": split_value,
            },
        )

    with st.expander("Configuration"):
        from components.config_panel import render_config_panel
        from components.chart_config import ChartConfig

        chart_config = ChartConfig(
            config_dict={
                "name": "heatmap",
                "chart_type": "heatmap",
                "x_col": x_dimension,
                "y_col": y_dimension,
                "z_col": "value",
                "x_title": dimension_labels[x_dimension],
                "y_title": dimension_labels[y_dimension],
                "legend_position": filters_state.legend_position,
                "default_width": filters_state.chart_width,
                "default_height": filters_state.chart_height,
            }
        )

        render_config_panel(chart_config, filters_state, unique_id="heatmap")
