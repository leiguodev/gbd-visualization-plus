from __future__ import annotations

import re

import pandas as pd
import streamlit as st


SPLIT_NONE = "__none__"


def get_dimension_labels(i18n) -> dict[str, str]:
    return {
        "cause_name": i18n("filter_cancer"),
        "sex_name": i18n("filter_sex"),
        "location_name": i18n("filter_location"),
        "age_group_name": i18n("filter_age_group"),
    }


def render_split_dimension_selector(i18n, key_suffix: str) -> str | None:
    dimension_labels = get_dimension_labels(i18n)
    selected_value = st.selectbox(
        i18n("split_charts_by"),
        options=[SPLIT_NONE, *dimension_labels.keys()],
        format_func=lambda value: i18n("split_charts_none") if value == SPLIT_NONE else dimension_labels[value],
        key=f"split_dimension_{key_suffix}",
    )
    return None if selected_value == SPLIT_NONE else selected_value


def get_split_groups(df: pd.DataFrame, split_dimension: str | None) -> list[tuple[str | None, pd.DataFrame]]:
    if not split_dimension:
        return [(None, df)]

    split_groups: list[tuple[str, pd.DataFrame]] = []
    split_values = sorted(df[split_dimension].dropna().unique().tolist())
    for split_value in split_values:
        split_groups.append((str(split_value), df[df[split_dimension] == split_value]))
    return split_groups


def format_split_group_title(i18n, split_dimension: str | None, split_value: str | None) -> str:
    if not split_dimension or split_value is None:
        return ""
    return f"{get_dimension_labels(i18n)[split_dimension]}: {split_value}"


def sanitize_key_fragment(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z_-]+", "_", value)