from __future__ import annotations

import streamlit as st


def render_subnav(options: list[str], key: str) -> str:
    return st.radio(
        label="Sub Navigation",
        options=options,
        key=key,
        horizontal=True,
        label_visibility="collapsed",
    )