from __future__ import annotations

import streamlit as st

from components.i18n import get_i18n


def render_data_table(data, filters_state):
    i18n = get_i18n()

    st.title(i18n("data_table_title"))
    st.caption(i18n("data_table_description"))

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

    st.dataframe(
        filtered_df,
        use_container_width=True,
        hide_index=True,
    )

    st.caption(f"{i18n('total_rows').format(count=len(filtered_df))}")