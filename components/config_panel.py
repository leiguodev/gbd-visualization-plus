from __future__ import annotations

import json
import streamlit as st
from components.chart_config import ChartConfig


def render_config_panel(
    config: ChartConfig,
    filters_state,
    unique_id: str = "",
) -> None:
    st.subheader("Configuration")

    tab1, tab2 = st.tabs(["Import", "Export"])

    with tab1:
        config_text = st.text_area(
            "Paste configuration JSON",
            height=150,
            key=f"config_import_{unique_id}",
        )
        if st.button("Apply Configuration", key=f"apply_config_{unique_id}"):
            try:
                full_config = json.loads(config_text)
                st.session_state[f"chart_config_{unique_id}"] = full_config.get(
                    "chart", {}
                )
                st.session_state[f"filters_config_{unique_id}"] = full_config.get(
                    "filters", {}
                )
                st.success(
                    "Configuration applied! Please adjust filters in sidebar if needed."
                )
            except json.JSONDecodeError as e:
                st.error(f"Invalid JSON: {e}")
            except Exception as e:
                st.error(f"Error applying config: {e}")

    with tab2:
        full_config = {
            "chart": config.to_dict(),
            "filters": {
                "cause_names": filters_state.cause_names,
                "location_names": filters_state.location_names,
                "sex_names": filters_state.sex_names,
                "measures": filters_state.measures,
                "metrics": filters_state.metrics,
                "age_groups": filters_state.age_groups,
                "year_range": list(filters_state.year_range),
            },
        }
        config_json = json.dumps(full_config, indent=2, ensure_ascii=False)
        st.code(config_json, language="json")
