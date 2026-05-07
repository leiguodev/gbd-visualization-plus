from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import streamlit as st


@dataclass
class FilterState:
    cause_names: list[str]
    location_names: list[str]
    sex_names: list[str]
    measures: list[str]
    metrics: list[str]
    age_groups: list[str]
    year_range: tuple[int, int]
    top_n: int
    forecast_horizon: int
    chart_width: int
    chart_height: int
    export_width: int
    export_height: int
    legend_position: str
    show_confidence_interval: bool
    legend_sort: str
    auto_download_png: bool
    show_filter_caption: bool
    user_annotation: str


class GlobalFilters:
    def __init__(self, data, i18n):
        self.data = data
        self.i18n = i18n

    def render(self) -> FilterState:
        st.sidebar.caption(self.i18n("filter_global"))

        all_causes = self.data.get_unique_values("cause_name")
        cause_names = st.sidebar.multiselect(
            self.i18n("filter_cancer"),
            options=all_causes,
            default=all_causes,
            key="filter_cause_names",
        )

        all_locations = self.data.get_unique_values("location_name")
        location_names = st.sidebar.multiselect(
            self.i18n("filter_location"),
            options=all_locations,
            default=all_locations,
            key="filter_location_names",
        )

        all_sexes = self.data.get_unique_values("sex_name")
        sex_names = st.sidebar.multiselect(
            self.i18n("filter_sex"),
            options=all_sexes,
            default=all_sexes,
            key="filter_sex_names",
        )

        all_measures = self.data.get_unique_values("measure_name")
        measure = st.sidebar.selectbox(
            self.i18n("filter_measure"),
            options=all_measures,
            index=0,
            key="filter_measure",
        )

        all_metrics = self.data.get_unique_values("metric_name")
        metric = st.sidebar.selectbox(
            self.i18n("filter_metric"),
            options=all_metrics,
            index=0,
            key="filter_metric",
        )

        all_age_groups = self.data.get_unique_values("age_group_name")
        age_groups = st.sidebar.multiselect(
            self.i18n("filter_age_group"),
            options=all_age_groups,
            default=all_age_groups,
            key="filter_age_groups",
        )

        min_year, max_year = self.data.get_summary_stats()["year_range"]
        year_range = st.sidebar.slider(
            self.i18n("filter_year"),
            min_value=int(min_year),
            max_value=int(max_year),
            value=(int(min_year), int(max_year)),
            key="filter_year_range",
        )

        top_n = st.sidebar.slider(
            self.i18n("filter_top_n"),
            min_value=5,
            max_value=min(100, len(all_causes)),
            value=10,
            key="filter_top_n",
        )

        forecast_horizon = st.sidebar.slider(
            self.i18n("filter_forecast_horizon"),
            min_value=1,
            max_value=10,
            value=5,
            key="filter_forecast_horizon",
        )

        st.sidebar.divider()

        st.sidebar.caption(self.i18n("display_chart_size"))
        col1, col2 = st.sidebar.columns(2)
        with col1:
            chart_width = st.number_input(
                self.i18n("chart_width"),
                min_value=400,
                max_value=2400,
                value=900,
                step=50,
                key="sidebar_chart_width",
            )
        with col2:
            chart_height = st.number_input(
                self.i18n("chart_height"),
                min_value=300,
                max_value=1600,
                value=500,
                step=50,
                key="sidebar_chart_height",
            )

        st.sidebar.caption(self.i18n("export_default_size"))
        col3, col4 = st.sidebar.columns(2)
        with col3:
            export_width = st.number_input(
                self.i18n("chart_width"),
                min_value=400,
                max_value=2400,
                value=1200,
                step=50,
                key="sidebar_export_width",
            )
        with col4:
            export_height = st.number_input(
                self.i18n("chart_height"),
                min_value=300,
                max_value=1600,
                value=800,
                step=50,
                key="sidebar_export_height",
            )

        auto_download_png = st.sidebar.checkbox(
            self.i18n("auto_download_png_after_render"),
            value=False,
            key="sidebar_auto_download_png",
        )

        legend_position = st.sidebar.selectbox(
            "Legend Position",
            ["top", "bottom", "left", "right"],
            index=1,
            key="filter_legend_position",
        )

        show_confidence_interval = st.sidebar.checkbox(
            "Show Confidence Interval",
            value=True,
            key="show_confidence_interval",
        )

        legend_sort = st.sidebar.selectbox(
            "Legend Sort",
            ["alphabetical", "by_value"],
            index=0,
            key="filter_legend_sort",
        )

        show_filter_caption = st.sidebar.checkbox(
            self.i18n("show_filter_caption"),
            value=False,
            key="filter_show_filter_caption",
        )

        user_annotation = st.sidebar.text_input(
            self.i18n("user_annotation"),
            value="",
            placeholder="Add your notes here...",
            key="filter_user_annotation",
        )

        st.sidebar.caption("---")

        current_lang = st.session_state.get("app_lang", "en-US")
        new_lang = st.sidebar.selectbox(
            self.i18n("language"),
            ["en-US", "zh-Hans"],
            index=0 if current_lang == "en-US" else 1,
            key="filter_language",
        )
        if new_lang != current_lang:
            st.session_state.app_lang = new_lang
            from components.i18n import set_app_language
            set_app_language(new_lang)
            st.rerun()

        return FilterState(
            cause_names=cause_names,
            location_names=location_names,
            sex_names=sex_names,
            measures=[measure] if measure else [],
            metrics=[metric] if metric else [],
            age_groups=age_groups,
            year_range=year_range,
            top_n=top_n,
            forecast_horizon=forecast_horizon,
            chart_width=chart_width,
            chart_height=chart_height,
            export_width=export_width,
            export_height=export_height,
            legend_position=legend_position,
            show_confidence_interval=show_confidence_interval,
            legend_sort=legend_sort,
            auto_download_png=auto_download_png,
            show_filter_caption=show_filter_caption,
            user_annotation=user_annotation,
        )