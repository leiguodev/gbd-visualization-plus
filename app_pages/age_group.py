from __future__ import annotations

import streamlit as st

from components.charts import ChartExporter
from components.i18n import get_i18n


def render_age_group(data, filters_state, show_header: bool = True):
    i18n = get_i18n()
    exporter = ChartExporter(i18n, legend_position=filters_state.legend_position)

    if show_header:
        st.title(i18n("age_group_title"))
        st.caption(i18n("age_group_description"))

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

    if "age_group_play" not in st.session_state:
        st.session_state.age_group_play = False
    if "age_group_year" not in st.session_state:
        st.session_state.age_group_year = min_year
    if "age_group_interval" not in st.session_state:
        st.session_state.age_group_interval = 1.0

    col1, col2, col3, col4 = st.columns([1, 2, 1, 1])
    with col1:
        if st.button("▶ Play" if not st.session_state.age_group_play else "⏸ Pause", key="age_group_play_btn"):
            st.session_state.age_group_play = not st.session_state.age_group_play
            if st.session_state.age_group_play:
                if st.session_state.age_group_year >= max_year:
                    st.session_state.age_group_year = min_year
    with col2:
        selected_year = st.slider(
            "Year",
            min_value=min_year,
            max_value=max_year,
            value=st.session_state.age_group_year,
            step=1,
        )
        st.session_state.age_group_year = selected_year
    with col3:
        st.session_state.age_group_interval = st.number_input(
            "Interval (s)",
            min_value=0.2,
            max_value=5.0,
            value=st.session_state.age_group_interval,
            step=0.1,
        )
    with col4:
        aggregation = st.selectbox(
            i18n("filter_aggregation"),
            options=["mean", "sum"],
            index=0,
        )

    if st.session_state.age_group_play:
        import time
        time.sleep(st.session_state.age_group_interval)
        next_year = st.session_state.age_group_year + 1
        if next_year > max_year:
            next_year = min_year
            st.session_state.age_group_play = False
        st.session_state.age_group_year = next_year
        st.rerun()

    tab1, tab2 = st.tabs([
        i18n("subheader_pie_chart"),
        i18n("subheader_stacked_bar_chart"),
    ])

    year_df = filtered_df[filtered_df["year"] == st.session_state.age_group_year]
    import pandas as pd
    year_df["value"] = pd.to_numeric(year_df["value"], errors="coerce")

    with tab1:
        pie_df = (
            year_df.groupby("age_group_name")
            .agg({"value": aggregation})
            .reset_index()
        )
        fig_pie = exporter.create_pie_chart(
            df=pie_df,
            values_col="value",
            names_col="age_group_name",
        )
        st.plotly_chart(
            fig_pie,
            use_container_width=False,
            width=filters_state.chart_width,
            height=filters_state.chart_height,
        )
        with st.expander(i18n("export_settings")):
            exporter.render_download_buttons(fig_pie, unique_id="age_group_pie")

    with tab2:
        stacked_df = (
            year_df.groupby(["age_group_name", "cause_name"])
            .agg({"value": aggregation})
            .reset_index()
        )
        fig_bar = exporter.create_bar_chart(
            df=stacked_df,
            x_col="age_group_name",
            y_col="value",
            color_col="cause_name",
            x_title=i18n("col_age_group"),
            y_title=i18n("col_value"),
        )
        st.plotly_chart(
            fig_bar,
            use_container_width=False,
            width=filters_state.chart_width,
            height=filters_state.chart_height,
        )
        with st.expander(i18n("export_settings")):
            exporter.render_download_buttons(fig_bar, unique_id="age_group_bar")