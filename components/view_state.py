from __future__ import annotations

import json
from typing import Any

import pandas as pd
import streamlit as st

from components.chart_config import ChartConfig
from components.i18n import get_i18n, set_app_language


FILTER_SESSION_KEYS = {
    "cause_names": "filter_cause_names",
    "location_names": "filter_location_names",
    "sex_names": "filter_sex_names",
    "measures": "filter_measure",
    "metrics": "filter_metric",
    "age_groups": "filter_age_groups",
    "year_range": "filter_year_range",
    "top_n": "filter_top_n",
    "forecast_horizon": "filter_forecast_horizon",
    "chart_width": "sidebar_chart_width",
    "chart_height": "sidebar_chart_height",
    "export_width": "sidebar_export_width",
    "export_height": "sidebar_export_height",
    "legend_position": "filter_legend_position",
    "show_confidence_interval": "show_confidence_interval",
    "legend_sort": "filter_legend_sort",
    "auto_download_png": "sidebar_auto_download_png",
    "show_filter_caption": "filter_show_filter_caption",
    "user_annotation": "filter_user_annotation",
}


CHART_DATA_PREVIEW_ROWS = 500


def _normalize_json_value(value: Any) -> Any:
    if isinstance(value, pd.DataFrame):
        normalized_df = value.copy()
        normalized_df = normalized_df.where(pd.notna(normalized_df), None)
        return normalized_df.to_dict(orient="records")
    if isinstance(value, pd.Series):
        normalized_series = value.where(pd.notna(value), None)
        return normalized_series.tolist()
    if isinstance(value, dict):
        return {str(key): _normalize_json_value(val) for key, val in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_normalize_json_value(item) for item in value]
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    if hasattr(value, "__fspath__"):
        return str(value)
    return value


def build_json_bytes(payload: Any) -> bytes:
    return json.dumps(
        _normalize_json_value(payload),
        indent=2,
        ensure_ascii=False,
    ).encode("utf-8")


def filter_state_to_dict(filters_state) -> dict[str, Any]:
    return {
        "cause_names": filters_state.cause_names,
        "location_names": filters_state.location_names,
        "sex_names": filters_state.sex_names,
        "measures": filters_state.measures,
        "metrics": filters_state.metrics,
        "age_groups": filters_state.age_groups,
        "year_range": list(filters_state.year_range),
        "top_n": filters_state.top_n,
        "forecast_horizon": filters_state.forecast_horizon,
        "chart_width": filters_state.chart_width,
        "chart_height": filters_state.chart_height,
        "export_width": filters_state.export_width,
        "export_height": filters_state.export_height,
        "legend_position": filters_state.legend_position,
        "show_confidence_interval": filters_state.show_confidence_interval,
        "legend_sort": filters_state.legend_sort,
        "auto_download_png": filters_state.auto_download_png,
        "show_filter_caption": filters_state.show_filter_caption,
        "user_annotation": filters_state.user_annotation,
    }


def build_filter_config_payload(filters_state) -> dict[str, Any]:
    return {
        "version": 1,
        "app_lang": st.session_state.get("app_lang", "en-US"),
        "filters": filter_state_to_dict(filters_state),
    }


def build_chart_export_payload(
    chart_config: ChartConfig | dict[str, Any],
    filters_state,
    page_key: str,
    subtab_key: str | None = None,
    subtab_label_key: str | None = None,
    view_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    chart_dict = (
        chart_config.to_dict()
        if isinstance(chart_config, ChartConfig)
        else dict(chart_config)
    )
    return {
        "version": 1,
        "app_lang": st.session_state.get("app_lang", "en-US"),
        "navigation": {
            "page_key": page_key,
            "subtab_key": subtab_key,
            "subtab_label_key": subtab_label_key,
        },
        "chart": chart_dict,
        "filters": filter_state_to_dict(filters_state),
        "view_state": _normalize_json_value(view_state or {}),
    }


def build_chart_data_payload(
    data: pd.DataFrame | list[dict[str, Any]] | dict[str, Any],
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "metadata": _normalize_json_value(metadata or {}),
        "data": _normalize_json_value(data),
    }


def render_chart_data_table(
    data: pd.DataFrame | list[dict[str, Any]] | dict[str, Any],
    i18n,
) -> None:
    def _render_preview(df: pd.DataFrame, title: str | None = None) -> None:
        if df.empty:
            return
        preview_df = df.head(CHART_DATA_PREVIEW_ROWS)
        if title:
            st.caption(title)
        else:
            st.caption(i18n("chart_data_table"))
        st.caption(i18n("showing_rows", count=len(preview_df), total=len(df)))
        st.dataframe(preview_df, use_container_width=True, hide_index=True)

    if isinstance(data, pd.DataFrame):
        _render_preview(data)
        return

    if isinstance(data, list):
        if not data:
            return
        _render_preview(pd.DataFrame(data))
        return

    if isinstance(data, dict):
        for table_name, table_data in data.items():
            if isinstance(table_data, pd.DataFrame):
                _render_preview(table_data, f"{i18n('chart_data_table')} · {table_name}")
            elif isinstance(table_data, list) and table_data:
                _render_preview(pd.DataFrame(table_data), f"{i18n('chart_data_table')} · {table_name}")


def apply_imported_config(
    imported_config: dict[str, Any],
    page_names_by_key: dict[str, str],
) -> None:
    imported_lang = imported_config.get("app_lang")
    if imported_lang in {"en-US", "zh-Hans"}:
        st.session_state.app_lang = imported_lang
        set_app_language(imported_lang)

    filters = imported_config.get("filters", {})
    for filter_name, session_key in FILTER_SESSION_KEYS.items():
        if filter_name not in filters:
            continue
        value = filters[filter_name]
        if filter_name == "year_range":
            st.session_state[session_key] = tuple(value)
        elif filter_name in {"measures", "metrics"}:
            st.session_state[session_key] = value[0] if isinstance(value, list) and value else value
        else:
            st.session_state[session_key] = value

    navigation = imported_config.get("navigation", {})
    page_key = navigation.get("page_key")
    if page_key in page_names_by_key:
        st.session_state.selected_page = page_names_by_key[page_key]

    current_i18n = get_i18n()
    subtab_key = navigation.get("subtab_key")
    subtab_label_key = navigation.get("subtab_label_key")
    if subtab_key and subtab_label_key:
        st.session_state[subtab_key] = current_i18n(subtab_label_key)

    for session_key, value in imported_config.get("view_state", {}).items():
        st.session_state[session_key] = value