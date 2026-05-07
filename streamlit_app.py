from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

import streamlit as st

from app_pages.bar import render_bar_page
from app_pages.data_table import render_data_table
from app_pages.distribution import render_distribution_page
from app_pages.heatmap import render_heatmap
from app_pages.hierarchy import render_hierarchy_page
from app_pages.line import render_line_page
from app_pages.overview import render_overview
from app_pages.ranking import render_ranking_page
from app_pages.scatter import render_scatter_page
from components.filters import GlobalFilters
from components.i18n import get_i18n, set_app_language
from components.view_state import apply_imported_config, build_filter_config_payload
from utils.data_loader import DataLoader


DATA_DIR = Path(__file__).resolve().parent / "data"


def _perform_soft_restart() -> None:
    preserved_keys = {
        "app_lang": st.session_state.get("app_lang", "en-US"),
    }

    for key in list(st.session_state.keys()):
        del st.session_state[key]

    for key, value in preserved_keys.items():
        st.session_state[key] = value

    st.cache_data.clear()
    st.cache_resource.clear()


def _render_sidebar_system_controls(i18n) -> None:
    st.sidebar.divider()
    st.sidebar.caption(i18n("system_controls"))
    st.sidebar.caption(i18n("soft_restart_hint"))

    if st.sidebar.button(i18n("soft_restart_button"), key="sidebar_soft_restart"):
        st.session_state["pending_soft_restart"] = True
        st.rerun()


def _sync_sidebar_config_editor(current_config_json: str) -> None:
    editor_key = "sidebar_json_config_editor"
    source_key = "sidebar_json_config_editor_source"

    if editor_key not in st.session_state:
        st.session_state[editor_key] = current_config_json
        st.session_state[source_key] = current_config_json
        return

    if st.session_state.get(source_key) == st.session_state.get(editor_key):
        st.session_state[editor_key] = current_config_json
        st.session_state[source_key] = current_config_json


def _render_sidebar_json_config(i18n, filters_state, page_names_by_key: dict[str, str]) -> None:
    current_config = build_filter_config_payload(filters_state)
    current_config_json = json.dumps(current_config, indent=2, ensure_ascii=False)
    _sync_sidebar_config_editor(current_config_json)

    st.sidebar.divider()
    st.sidebar.caption(i18n("json_config_panel"))
    st.sidebar.text_area(
        i18n("json_config_textarea_label"),
        key="sidebar_json_config_editor",
        height=240,
    )

    if st.sidebar.button(i18n("json_config_apply_button"), key="sidebar_json_config_apply"):
        try:
            imported_config_json = st.session_state["sidebar_json_config_editor"]
            imported_config = json.loads(imported_config_json)
            st.session_state["pending_imported_config"] = imported_config
            st.session_state["pending_imported_config_json"] = imported_config_json
            st.rerun()
        except json.JSONDecodeError as exc:
            st.sidebar.error(i18n("import_chart_invalid_json", error=str(exc)))

    uploaded_config = st.sidebar.file_uploader(
        i18n("upload_chart_json"),
        type=["json"],
        key="sidebar_import_file",
    )
    if st.sidebar.button(i18n("json_config_import_button"), key="sidebar_import_apply"):
        if uploaded_config is None:
            st.sidebar.warning(i18n("import_chart_missing_file"))
        else:
            try:
                imported_config_json = uploaded_config.getvalue().decode("utf-8")
                imported_config = json.loads(imported_config_json)
                st.session_state["pending_imported_config"] = imported_config
                st.session_state["pending_imported_config_json"] = imported_config_json
                st.rerun()
            except json.JSONDecodeError as exc:
                st.sidebar.error(i18n("import_chart_invalid_json", error=str(exc)))

    st.sidebar.download_button(
        i18n("json_config_export_button"),
        data=current_config_json.encode("utf-8"),
        file_name="gbd_visualization_plus_filters.json",
        mime="application/json",
        key="sidebar_export_current_config",
    )


def _render_nav_bar(page_names: list[str], selected_page: str) -> str:
    cols = st.columns(len(page_names))
    for idx, (col, name) in enumerate(zip(cols, page_names)):
        is_selected = name == selected_page
        if col.button(
            f"**{name}**" if is_selected else name,
            key=f"nav_{idx}",
            use_container_width=True,
        ):
            return name
    return selected_page


def _save_uploaded_parquet(uploaded_file) -> Path:
    file_bytes = uploaded_file.getvalue()
    file_hash = hashlib.sha1(file_bytes).hexdigest()
    temp_dir = Path(tempfile.gettempdir()) / "gbd_visualization_plus_streamlit_cloud"
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = temp_dir / f"{file_hash}_{uploaded_file.name}"
    if not temp_path.exists():
        temp_path.write_bytes(file_bytes)
    return temp_path


def _list_local_parquet_files() -> list[Path]:
    if not DATA_DIR.exists():
        return []
    return sorted(DATA_DIR.glob("*.parquet"))


def _render_data_source_picker() -> Path | None:
    st.sidebar.caption("Data Source")

    local_parquet_files = _list_local_parquet_files()
    if local_parquet_files:
        selected_name = st.sidebar.selectbox(
            "Use a local parquet file from data/",
            options=[file.name for file in local_parquet_files],
            key="source_local_parquet_file",
        )
        selected_path = next(file for file in local_parquet_files if file.name == selected_name)
        st.sidebar.caption(f"Loaded local file: {selected_path.name}")
        return selected_path

    uploaded_file = st.sidebar.file_uploader(
        "Upload a parquet file",
        type=["parquet"],
        key="source_parquet_file",
    )

    if uploaded_file is None:
        st.info("Add a .parquet file under data/ or upload one in the sidebar to start exploring the dashboard.")
        return None

    data_path = _save_uploaded_parquet(uploaded_file)
    st.sidebar.caption(f"Loaded upload: {uploaded_file.name}")
    return data_path


def main() -> None:
    st.set_page_config(
        page_title="GBD Visualization Plus",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    if "app_lang" not in st.session_state:
        st.session_state.app_lang = "en-US"

    set_app_language(st.session_state.app_lang)
    i18n = get_i18n()

    pending_soft_restart = st.session_state.pop("pending_soft_restart", False)
    if pending_soft_restart:
        _perform_soft_restart()
        st.rerun()

    data_file = _render_data_source_picker()
    if data_file is None:
        return

    data = DataLoader(data_file)
    try:
        data.load()
    except Exception as exc:
        st.error(f"Failed to load parquet file: {exc}")
        return

    page_keys = ["overview", "line", "ranking", "bar", "heatmap", "scatter", "distribution", "hierarchy", "data"]
    page_names = [
        i18n("nav_overview"),
        i18n("nav_line"),
        i18n("nav_ranking"),
        i18n("nav_bar"),
        i18n("nav_heatmap"),
        i18n("nav_scatter"),
        i18n("nav_distribution"),
        i18n("nav_hierarchy"),
        i18n("nav_data"),
    ]
    page_names_by_key = dict(zip(page_keys, page_names))

    pending_imported_config = st.session_state.pop("pending_imported_config", None)
    pending_imported_config_json = st.session_state.pop("pending_imported_config_json", None)
    if pending_imported_config is not None:
        apply_imported_config(pending_imported_config, page_names_by_key)
        if pending_imported_config_json is not None:
            st.session_state["sidebar_json_config_editor"] = pending_imported_config_json
            st.session_state["sidebar_json_config_editor_source"] = pending_imported_config_json

    filters = GlobalFilters(data, i18n)
    filters_state = filters.render()

    _render_sidebar_system_controls(i18n)
    _render_sidebar_json_config(i18n, filters_state, page_names_by_key)

    if "selected_page" not in st.session_state:
        st.session_state.selected_page = page_names[0]

    selected_page = _render_nav_bar(page_names, st.session_state.selected_page)
    if selected_page != st.session_state.selected_page:
        st.session_state.selected_page = selected_page
        st.rerun()

    selected_page_key = page_keys[page_names.index(st.session_state.selected_page)]

    if selected_page_key == "overview":
        render_overview(data, filters_state)
    elif selected_page_key == "line":
        render_line_page(data, filters_state)
    elif selected_page_key == "ranking":
        render_ranking_page(data, filters_state)
    elif selected_page_key == "bar":
        render_bar_page(data, filters_state)
    elif selected_page_key == "heatmap":
        render_heatmap(data, filters_state)
    elif selected_page_key == "scatter":
        render_scatter_page(data, filters_state)
    elif selected_page_key == "distribution":
        render_distribution_page(data, filters_state)
    elif selected_page_key == "hierarchy":
        render_hierarchy_page(data, filters_state)
    elif selected_page_key == "data":
        render_data_table(data, filters_state)


if __name__ == "__main__":
    main()