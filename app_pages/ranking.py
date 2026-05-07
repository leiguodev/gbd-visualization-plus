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


def _get_ranked_df(
    filtered_df: pd.DataFrame,
    ranking_dimension: str,
    split_dimension: str | None = None,
) -> pd.DataFrame:
    group_columns = ["year", ranking_dimension]
    rank_group_columns = ["year"]

    if split_dimension and split_dimension != ranking_dimension:
        group_columns.append(split_dimension)
        rank_group_columns.append(split_dimension)

    ranked_df = (
        filtered_df.groupby(group_columns)
        .agg({"value": "sum"})
        .reset_index()
    )
    ranked_df["rank"] = (
        ranked_df.groupby(rank_group_columns)["value"]
        .rank(method="dense", ascending=False)
        .astype(int)
    )
    return ranked_df


def render_ranking(
    data,
    filters_state,
    show_header: bool = True,
    page_key: str = "bar",
    subtab_key: str = "bar_subnav",
    subtab_label_key: str = "tab_bar_ranking",
    sort_by_value: bool = True,
):
    i18n = get_i18n()
    exporter = ChartExporter(
        i18n,
        legend_position=filters_state.legend_position,
        show_confidence_interval=filters_state.show_confidence_interval,
        legend_sort=filters_state.legend_sort,
    )

    if show_header:
        st.title(i18n("ranking_title"))
        st.caption(i18n("ranking_description"))

    dimension_labels = get_dimension_labels(i18n)
    ranking_dimension = st.selectbox(
        i18n("ranking_dimension"),
        options=list(dimension_labels.keys()),
        format_func=lambda key: dimension_labels[key],
        index=0,
        key="ranking_dimension_select",
    )
    split_dimension = render_split_dimension_selector(i18n, "ranking")
    chart_export_config = {
        "name": "ranking",
        "chart_type": "bar",
        "x_col": ranking_dimension,
        "y_col": "value",
        "orientation": "h",
        "x_title": i18n("col_value"),
        "y_title": dimension_labels[ranking_dimension],
        "legend_position": filters_state.legend_position,
        "default_width": filters_state.chart_width,
        "default_height": filters_state.chart_height,
        "top_n": filters_state.top_n,
        "split_dimension": split_dimension,
    }
    export_view_state = {
        "ranking_dimension_select": ranking_dimension,
        "split_dimension_ranking": split_dimension or "__none__",
    }

    if ranking_dimension == "cause_name" and not filters_state.cause_names:
        st.warning(i18n("select_cancer_prompt"))
        return

    filtered_df = _get_filtered_df(data, filters_state)
    if filtered_df.empty:
        st.warning(i18n("no_data"))
        return

    split_groups = get_split_groups(filtered_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    for index, (split_value, split_df) in enumerate(split_groups):
        aggregated_df = (
            split_df.groupby(ranking_dimension)
            .agg({"value": "sum"})
            .reset_index()
        )
        top_dimension_values = (
            aggregated_df.sort_values("value", ascending=False)
            .head(filters_state.top_n)[ranking_dimension]
            .tolist()
        )

        if sort_by_value:
            ranking_df = (
                aggregated_df[aggregated_df[ranking_dimension].isin(top_dimension_values)]
                .sort_values("value", ascending=True)
            )
        else:
            dimension_order = split_df[ranking_dimension].dropna().drop_duplicates().tolist()
            ranking_df = aggregated_df[aggregated_df[ranking_dimension].isin(top_dimension_values)].copy()
            ranking_df["__display_order"] = ranking_df[ranking_dimension].map(
                {value: idx for idx, value in enumerate(dimension_order)}
            )
            ranking_df = ranking_df.sort_values("__display_order").drop(columns=["__display_order"])

        raw_table_df = split_df[split_df[ranking_dimension].isin(top_dimension_values)].copy()

        fig = exporter.create_bar_chart(
            df=ranking_df,
            x_col=ranking_dimension,
            y_col="value",
            orientation="h",
            x_title=i18n("col_value"),
            y_title=dimension_labels[ranking_dimension],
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
                    unique_id=f"ranking_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"ranking_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key=page_key,
                        subtab_key=subtab_key,
                        subtab_label_key=subtab_label_key,
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        ranking_df,
                        metadata={
                            "page_key": page_key,
                            "chart_name": "ranking",
                            "split_value": split_value,
                        },
                    ),
                )

    with st.expander("Configuration"):
        from components.config_panel import render_config_panel
        from components.chart_config import ChartConfig
        
        chart_config = ChartConfig(config_dict={
            "name": "ranking",
            "chart_type": "bar",
            "x_col": ranking_dimension,
            "y_col": "value",
            "orientation": "h",
            "x_title": i18n("col_value"),
            "y_title": dimension_labels[ranking_dimension],
            "legend_position": filters_state.legend_position,
            "default_width": filters_state.chart_width,
            "default_height": filters_state.chart_height,
            "top_n": filters_state.top_n,
            "split_dimension": split_dimension,
        })
        
        render_config_panel(chart_config, filters_state, unique_id="ranking")


def _render_rank_change(data, filters_state):
    i18n = get_i18n()
    exporter = ChartExporter(
        i18n,
        legend_position=filters_state.legend_position,
        show_confidence_interval=filters_state.show_confidence_interval,
        legend_sort=filters_state.legend_sort,
    )
    dimension_labels = get_dimension_labels(i18n)
    ranking_dimension = st.selectbox(
        i18n("ranking_dimension"),
        options=list(dimension_labels.keys()),
        format_func=lambda key: dimension_labels[key],
        index=0,
        key="rank_change_dimension_select",
    )
    split_dimension = render_split_dimension_selector(i18n, "rank_change")

    filtered_df = _get_filtered_df(data, filters_state)
    if filtered_df.empty:
        st.warning(i18n("no_data"))
        return

    years = sorted(filtered_df["year"].dropna().unique().tolist())
    if len(years) < 2:
        st.warning(i18n("need_two_years"))
        return

    col1, col2 = st.columns(2)
    with col1:
        start_year = st.selectbox(
            i18n("compare_start_year"),
            options=years,
            index=0,
            key="rank_change_start_year",
        )
    with col2:
        end_year = st.selectbox(
            i18n("compare_end_year"),
            options=years,
            index=len(years) - 1,
            key="rank_change_end_year",
        )

    if start_year == end_year:
        st.warning(i18n("need_distinct_years"))
        return

    ranked_df = _get_ranked_df(filtered_df, ranking_dimension, split_dimension)
    split_groups = get_split_groups(ranked_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    export_view_state = {
        "rank_change_dimension_select": ranking_dimension,
        "rank_change_start_year": start_year,
        "rank_change_end_year": end_year,
        "split_dimension_rank_change": split_dimension or "__none__",
    }

    for index, (split_value, split_df) in enumerate(split_groups):
        year_slice = split_df[split_df["year"].isin([start_year, end_year])]
        focus_names = (
            year_slice[year_slice["year"] == end_year]
            .sort_values("rank", ascending=True)[ranking_dimension]
            .head(filters_state.top_n)
            .tolist()
        )
        rank_change_df = year_slice[year_slice[ranking_dimension].isin(focus_names)]
        raw_table_df = split_df[
            split_df["year"].isin([start_year, end_year])
            & split_df[ranking_dimension].isin(focus_names)
        ].copy()

        fig = exporter.create_slope_chart(
            df=rank_change_df,
            x_col="year",
            y_col="rank",
            color_col=ranking_dimension,
            x_title=i18n("col_year"),
            y_title=i18n("rank_axis_title"),
        )
        fig.update_layout(yaxis=dict(autorange="reversed", dtick=1))

        chart_export_config = {
            "name": "rank_change",
            "chart_type": "slope",
            "x_col": "year",
            "y_col": "rank",
            "color_col": ranking_dimension,
            "x_title": i18n("col_year"),
            "y_title": i18n("rank_axis_title"),
            "default_width": filters_state.chart_width,
            "default_height": filters_state.chart_height,
            "top_n": filters_state.top_n,
            "split_dimension": split_dimension,
        }

        target_container = chart_columns[index % 2] if split_dimension else st.container()
        with target_container:
            title = format_split_group_title(i18n, split_dimension, split_value)
            if title:
                st.subheader(title)
            unique_suffix = sanitize_key_fragment(split_value) if split_value else "combined"
            st.caption(i18n("ranking_change_caption", start_year=start_year, end_year=end_year))
            st.plotly_chart(
                fig,
                use_container_width=split_dimension is not None,
                width=None if split_dimension else filters_state.chart_width,
                height=filters_state.chart_height,
            )
            render_chart_data_table(raw_table_df, i18n)
            with st.expander(i18n("export_settings") if not title else f"{i18n('export_settings')} · {split_value}"):
                exporter.render_download_buttons(
                    fig,
                    unique_id=f"rank_change_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"rank_change_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key="ranking",
                        subtab_key="ranking_subnav",
                        subtab_label_key="tab_ranking_change",
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        rank_change_df,
                        metadata={
                            "page_key": "ranking",
                            "chart_name": "rank_change",
                            "split_value": split_value,
                        },
                    ),
                )


def _render_bump_chart(data, filters_state):
    i18n = get_i18n()
    exporter = ChartExporter(
        i18n,
        legend_position=filters_state.legend_position,
        show_confidence_interval=filters_state.show_confidence_interval,
        legend_sort=filters_state.legend_sort,
    )
    dimension_labels = get_dimension_labels(i18n)
    ranking_dimension = st.selectbox(
        i18n("ranking_dimension"),
        options=list(dimension_labels.keys()),
        format_func=lambda key: dimension_labels[key],
        index=0,
        key="bump_dimension_select",
    )
    split_dimension = render_split_dimension_selector(i18n, "ranking_bump")

    filtered_df = _get_filtered_df(data, filters_state)
    if filtered_df.empty:
        st.warning(i18n("no_data"))
        return

    ranked_df = _get_ranked_df(filtered_df, ranking_dimension, split_dimension)
    latest_year = int(ranked_df["year"].max())
    split_groups = get_split_groups(ranked_df, split_dimension)
    chart_columns = st.columns(2) if split_dimension else []
    export_view_state = {
        "bump_dimension_select": ranking_dimension,
        "split_dimension_ranking_bump": split_dimension or "__none__",
    }

    for index, (split_value, split_df) in enumerate(split_groups):
        focus_names = (
            split_df[split_df["year"] == latest_year]
            .sort_values("rank", ascending=True)[ranking_dimension]
            .head(filters_state.top_n)
            .tolist()
        )
        bump_df = split_df[split_df[ranking_dimension].isin(focus_names)]
        raw_table_df = filtered_df[
            filtered_df[ranking_dimension].isin(focus_names)
            & (filtered_df[split_dimension] == split_value if split_dimension else True)
        ].copy() if split_dimension else filtered_df[filtered_df[ranking_dimension].isin(focus_names)].copy()

        fig = exporter.create_line_chart(
            df=bump_df,
            x_col="year",
            y_col="rank",
            color_col=ranking_dimension,
            x_title=i18n("col_year"),
            y_title=i18n("rank_axis_title"),
            sort_by_value=filters_state.legend_sort == "by_value",
            sort_value_ascending=True,
        )
        max_rank = max(1, int(bump_df["rank"].max())) if not bump_df.empty else 1
        fig.update_yaxes(
            autorange="reversed",
            range=[max_rank + 0.5, 0.5],
            tickmode="linear",
            tick0=1,
            dtick=1,
        )

        chart_export_config = {
            "name": "bump_chart",
            "chart_type": "line",
            "x_col": "year",
            "y_col": "rank",
            "color_col": ranking_dimension,
            "x_title": i18n("col_year"),
            "y_title": i18n("rank_axis_title"),
            "default_width": filters_state.chart_width,
            "default_height": filters_state.chart_height,
            "top_n": filters_state.top_n,
            "split_dimension": split_dimension,
        }

        target_container = chart_columns[index % 2] if split_dimension else st.container()
        with target_container:
            title = format_split_group_title(i18n, split_dimension, split_value)
            if title:
                st.subheader(title)
            unique_suffix = sanitize_key_fragment(split_value) if split_value else "combined"
            st.caption(i18n("ranking_bump_caption", year=latest_year))
            st.plotly_chart(
                fig,
                use_container_width=split_dimension is not None,
                width=None if split_dimension else filters_state.chart_width,
                height=filters_state.chart_height,
            )
            render_chart_data_table(raw_table_df, i18n)
            with st.expander(i18n("export_settings") if not title else f"{i18n('export_settings')} · {split_value}"):
                exporter.render_download_buttons(
                    fig,
                    unique_id=f"ranking_bump_{split_dimension or 'none'}_{unique_suffix}",
                    file_name_prefix=f"ranking_bump_{unique_suffix}",
                    config_payload=build_chart_export_payload(
                        chart_export_config,
                        filters_state,
                        page_key="ranking",
                        subtab_key="ranking_subnav",
                        subtab_label_key="tab_ranking_bump",
                        view_state=export_view_state,
                    ),
                    data_payload=build_chart_data_payload(
                        bump_df,
                        metadata={
                            "page_key": "ranking",
                            "chart_name": "ranking_bump",
                            "split_value": split_value,
                        },
                    ),
                )


def render_ranking_page(data, filters_state):
    i18n = get_i18n()
    st.title(i18n("nav_ranking"))
    st.caption(i18n("ranking_page_description"))

    options = [
        i18n("tab_ranking_snapshot"),
        i18n("tab_ranking_change"),
        i18n("tab_ranking_bump"),
    ]
    selected_tab = render_subnav(options, key="ranking_subnav")

    if selected_tab == i18n("tab_ranking_snapshot"):
        render_ranking(
            data,
            filters_state,
            show_header=False,
            page_key="ranking",
            subtab_key="ranking_subnav",
            subtab_label_key="tab_ranking_snapshot",
            sort_by_value=True,
        )
    elif selected_tab == i18n("tab_ranking_change"):
        _render_rank_change(data, filters_state)
    else:
        _render_bump_chart(data, filters_state)