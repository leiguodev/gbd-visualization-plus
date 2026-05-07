from __future__ import annotations

import streamlit as st

from components.i18n import get_i18n


def render_overview(data, filters_state):
    i18n = get_i18n()

    st.title(i18n("overview_title"))

    stats = data.get_summary_stats()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        i18n("overview_total_rows"),
        f"{stats['total_rows']:,}",
    )
    col2.metric(
        i18n("overview_unique_cancers"),
        f"{stats['unique_causes']}",
    )
    col3.metric(
        i18n("overview_year_range"),
        f"{stats['year_range'][0]} - {stats['year_range'][1]}",
    )
    col4.metric(
        i18n("overview_age_groups"),
        f"{stats['age_groups']}",
    )

    st.divider()

    st.subheader(i18n("overview_data_preview"))

    filtered_df = data.filter(
        cause_names=filters_state.cause_names,
        location_names=filters_state.location_names,
        sex_names=filters_state.sex_names,
        measures=filters_state.measures,
        metrics=filters_state.metrics,
        age_groups=filters_state.age_groups,
        year_range=filters_state.year_range,
    )

    st.dataframe(
        filtered_df.head(100),
        use_container_width=True,
        hide_index=True,
    )

    if len(filtered_df) > 100:
        total = len(filtered_df)
        st.caption(f"{i18n('showing_rows').format(count=100, total=total)}")