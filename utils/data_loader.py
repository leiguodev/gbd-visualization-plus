from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pandas as pd


class DataLoader:
    def __init__(self, file_path: str | Path):
        self.file_path = Path(file_path)
        self._df: pd.DataFrame | None = None

    def load(self) -> pd.DataFrame:
        if self._df is None:
            self._df = pd.read_parquet(self.file_path)
            if "value" in self._df.columns:
                self._df["value"] = pd.to_numeric(self._df["value"], errors="coerce")
            if "year" in self._df.columns:
                self._df["year"] = pd.to_numeric(self._df["year"], errors="coerce")
        return self._df

    @property
    def columns(self) -> list[str]:
        return list(self.load().columns)

    @property
    def shape(self) -> tuple[int, int]:
        return self.load().shape

    def get_unique_values(self, column: str) -> list[Any]:
        if column not in self.load().columns:
            return []
        return sorted(self.load()[column].dropna().unique().tolist())

    def filter(
        self,
        cause_names: list[str] | None = None,
        location_names: list[str] | None = None,
        sex_names: list[str] | None = None,
        measures: list[str] | None = None,
        metrics: list[str] | None = None,
        age_groups: list[str] | None = None,
        year_range: tuple[int, int] | None = None,
    ) -> pd.DataFrame:
        df = self.load()

        if cause_names:
            df = df[df["cause_name"].isin(cause_names)]
        if location_names:
            df = df[df["location_name"].isin(location_names)]
        if sex_names:
            df = df[df["sex_name"].isin(sex_names)]
        if measures:
            df = df[df["measure_name"].isin(measures)]
        if metrics:
            df = df[df["metric_name"].isin(metrics)]
        if age_groups:
            df = df[df["age_group_name"].isin(age_groups)]
        if year_range:
            df = df[(df["year"] >= year_range[0]) & (df["year"] <= year_range[1])]

        return df

    def get_summary_stats(self) -> dict[str, Any]:
        df = self.load()
        return {
            "total_rows": len(df),
            "unique_causes": df["cause_name"].nunique(),
            "year_range": (int(df["year"].min()), int(df["year"].max())),
            "age_groups": df["age_group_name"].nunique(),
            "measures": df["measure_name"].unique().tolist(),
            "metrics": df["metric_name"].unique().tolist(),
        }