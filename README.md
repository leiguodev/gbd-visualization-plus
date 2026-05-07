# GBD Visualization Plus for Streamlit Cloud

This directory is a standalone Streamlit app extracted from the OpenDRP plugin.

## What is included

- `streamlit_app.py`: standalone Streamlit entrypoint
- `app.py`: backward-compatible wrapper that delegates to `streamlit_app.py`
- `app_pages/`: page-level chart views
- `components/`: shared chart, filter, i18n, and export helpers
- `utils/`: parquet loader
- `data/`: optional local parquet files
- `locales/`: English and Simplified Chinese translations
- `requirements.txt`: dependencies for Streamlit Cloud

## How to use this as a separate GitHub repository

1. Create a new GitHub repository.
2. Copy the contents of this directory into the new repository root.
3. Push the repository to GitHub.
4. In Streamlit Cloud, create a new app from that repository.
5. Set the main file path to `streamlit_app.py`.

## Data input

This standalone version does not rely on OpenDRP's `DATA_FILE_PATH` environment variable.

It supports two data-loading modes:

- put one or more `.parquet` files under `data/` and select one in the sidebar
- or upload a `.parquet` file in the sidebar

- open the app
- select a local file from `data/`, or upload one in the sidebar
- the dashboard loads from the uploaded file

## Recommended repository layout

```text
streamlit_app.py
app.py
requirements.txt
README.md
app_pages/
components/
utils/
locales/
data/
```

## Local run

```bash
pip install -r requirements.txt
streamlit run app.py
streamlit run streamlit_app.py
```

## Notes

- `pyarrow` is required for parquet loading.
- `kaleido` is required for PNG/PDF export.
- Uploaded parquet files are written to a temporary directory at runtime.
- Files placed in `data/` are available directly in the app sidebar.
- This standalone build keeps the current interactive features, including JSON config import/export and soft restart.
