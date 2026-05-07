from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


_app_lang: str = "en-US"


class I18n:
    _instance: I18n | None = None
    _translations: dict[str, Any] = {}

    def __new__(cls, lang: str = "en-US"):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_translations(lang)
        return cls._instance

    def _load_translations(self, lang: str) -> None:
        plugin_dir = Path(__file__).parent.parent
        locales_dir = plugin_dir / "locales"

        fallback_file = locales_dir / "en-US.json"
        lang_file = locales_dir / f"{lang}.json"

        self._translations = {}

        if fallback_file.exists():
            with open(fallback_file, "r", encoding="utf-8") as f:
                self._translations.update(json.load(f))

        if lang_file.exists() and lang_file != fallback_file:
            with open(lang_file, "r", encoding="utf-8") as f:
                self._translations.update(json.load(f))

    def t(self, key: str, **kwargs: Any) -> str:
        text = self._translations.get(key, key)
        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, ValueError):
                return text
        return text

    def __call__(self, key: str, **kwargs: Any) -> str:
        return self.t(key, **kwargs)


def set_app_language(lang: str) -> None:
    global _app_lang
    _app_lang = lang
    I18n._instance = None


def get_i18n() -> I18n:
    return I18n(_app_lang)


def is_chinese() -> bool:
    return _app_lang.startswith("zh")