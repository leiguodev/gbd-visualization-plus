from __future__ import annotations

import streamlit as st

from components.charts import ChartExporter
from components.i18n import get_i18n


def render_age_trend(data, filters_state, show_header: bool = True):
    i18n = get_i18n()
    exporter = ChartExporter(i18n, legend_position=filters_state.legend_position, show_confidence_interval=filters_state.show_confidence_interval, legend_sort=filters_state.legend_sort)

    if show_header:
        st.title(i18n("age_trend_title"))
        st.caption(i18n("age_trend_description"))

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

    tab1, tab2, tab3 = st.tabs([
        i18n("tab_age_group_trends"),
        i18n("tab_change_analysis"),
        i18n("tab_proportion_chart"),
    ])

    with tab1:
        st.subheader(i18n("subheader_trends_by_age_group"))

        trend_df = (
            filtered_df.groupby(["year", "age_group_name"])
            .agg({"value": "mean"})
            .reset_index()
        )

        fig = exporter.create_line_chart(
            df=trend_df,
            x_col="year",
            y_col="value",
            color_col="age_group_name",
            x_title=i18n("col_year"),
            y_title=i18n("col_value"),
        )

        st.plotly_chart(
            fig,
            use_container_width=False,
            width=filters_state.chart_width,
            height=filters_state.chart_height,
        )

        with st.expander(i18n("export_settings")):
            exporter.render_download_buttons(fig, unique_id="age_trend_tab1")

    with tab2:
        st.subheader(i18n("subheader_change_by_age_group"))

        summary_stats = data.get_summary_stats()
        min_year, max_year = summary_stats["year_range"]

        first_year_df = filtered_df[filtered_df["year"] == min_year]
        last_year_df = filtered_df[filtered_df["year"] == max_year]

        first_agg = first_year_df.groupby("age_group_name")["value"].mean().reset_index()
        first_agg.columns = ["age_group_name", "value_first"]

        last_agg = last_year_df.groupby("age_group_name")["value"].mean().reset_index()
        last_agg.columns = ["age_group_name", "value_last"]

        change_df = first_agg.merge(last_agg, on="age_group_name")
        change_df["change_abs"] = change_df["value_last"] - change_df["value_first"]
        change_df["change_pct"] = (
            (change_df["value_last"] - change_df["value_first"]) / change_df["value_first"] * 100
        ).round(2)

        change_df = change_df.sort_values("change_pct", ascending=False)

        fig = exporter.create_bar_chart(
            df=change_df,
            x_col="age_group_name",
            y_col="change_pct",
            orientation="v",
            x_title=i18n("col_age_group"),
            y_title=i18n("col_change_pct"),
        )

        st.plotly_chart(
            fig,
            use_container_width=False,
            width=filters_state.chart_width,
            height=filters_state.chart_height,
        )

        st.divider()

        st.dataframe(
            change_df.rename(columns={
                "age_group_name": i18n("col_age_group"),
                "value_first": i18n("col_value_first", year=min_year),
                "value_last": i18n("col_value_last", year=max_year),
                "change_abs": i18n("col_absolute_change"),
                "change_pct": i18n("col_change_pct"),
            }),
            use_container_width=True,
            hide_index=True,
        )

        with st.expander(i18n("export_settings")):
            exporter.render_download_buttons(fig, unique_id="age_trend_tab2")

    with tab3:
        st.subheader(i18n("subheader_proportion_by_age_group"))

        yearly_totals = (
            filtered_df.groupby(["year", "age_group_name"])
            .agg({"value": "sum"})
            .reset_index()
        )

        yearly_all = filtered_df.groupby("year")["value"].transform("sum")
        yearly_totals["proportion"] = (yearly_totals["value"] / yearly_all * 100).round(2)

        stacked_df = (
            yearly_totals.groupby(["year", "age_group_name"])["proportion"]
            .sum()
            .reset_index()
        )

        fig = exporter.create_area_chart(
            df=stacked_df,
            x_col="year",
            y_col="proportion",
            color_col="age_group_name",
            x_title=i18n("col_year"),
            y_title="Proportion (%)",
        )

        st.plotly_chart(
            fig,
            use_container_width=False,
            width=filters_state.chart_width,
            height=filters_state.chart_height,
        )

        with st.expander(i18n("export_settings")):
            exporter.render_download_buttons(fig, unique_id="age_trend_tab3")

        st.divider()

        young_age_groups = [ag for ag in filtered_df["age_group_name"].unique() if any(x in ag.lower() for x in ["0-4", "5-9", "10-14", "15-19", "20-24", "25-29", "30-34"])]
        old_age_groups = [ag for ag in filtered_df["age_group_name"].unique() if any(x in ag.lower() for x in ["60-64", "65-69", "70-74", "75-79", "80-84", "85", "90"])]

        if young_age_groups and old_age_groups:
            st.subheader(i18n("subheader_young_vs_old"))

            young_df = filtered_df[filtered_df["age_group_name"].isin(young_age_groups)]
            old_df = filtered_df[filtered_df["age_group_name"].isin(old_age_groups)]

            young_yearly = young_df.groupby("year")["value"].sum().reset_index()
            young_yearly.columns = ["year", "young_value"]

            old_yearly = old_df.groupby("year")["value"].sum().reset_index()
            old_yearly.columns = ["year", "old_value"]

            ratio_df = young_yearly.merge(old_yearly, on="year")
            ratio_df["ratio"] = (ratio_df["young_value"] / ratio_df["old_value"]).round(4)

            fig_ratio = exporter.create_line_chart(
                df=ratio_df,
                x_col="year",
                y_col="ratio",
                x_title=i18n("col_year"),
                y_title=i18n("col_ratio"),
            )

            st.plotly_chart(
                fig_ratio,
                use_container_width=False,
                width=filters_state.chart_width,
                height=filters_state.chart_height,
            )

            with st.expander(i18n("export_settings")):
                exporter.render_download_buttons(fig_ratio, unique_id="age_trend_ratio")

            st.divider()

            st.dataframe(
                ratio_df.rename(columns={
                    "year": i18n("col_year"),
                    "young_value": i18n("col_young_value"),
                    "old_value": i18n("col_old_value"),
                    "ratio": i18n("col_ratio"),
                }),
                use_container_width=True,
                hide_index=True,
            )

    if filters_state.show_filter_caption:
        location_str = ", ".join(filters_state.location_names) if filters_state.location_names else "All"
        sex_str = ", ".join(filters_state.sex_names) if filters_state.sex_names else "All"
        measure_str = filters_state.measures[0] if filters_state.measures else "N/A"
        metric_str = filters_state.metrics[0] if filters_state.metrics else "N/A"
        age_group_str = ", ".join(filters_state.age_groups) if filters_state.age_groups else "All"

        st.markdown(
            f"**Filter:** Location: {location_str} | Sex: {sex_str} | Measure: {measure_str} | Metric: {metric_str} | Age Group: {age_group_str}"
        )

    if filters_state.user_annotation:
        st.markdown(f"*Note: {filters_state.user_annotation}*")