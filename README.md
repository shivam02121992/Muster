# Muster

Yes — you can run this as a **Windows desktop app** and as an **Android app-like experience** by using a single Streamlit web app.

## What this project now provides
- Upload/browse an Excel file (`.xlsx` / `.xls`).
- Generate theory and/or practical muster PDFs.
- Download all generated PDFs as a single ZIP.
- Works on:
  - Windows (browser, or packaged as `.exe` later)
  - Android (open in browser; can be added to home screen)

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

Then open the shown URL in browser.

## Notes for Windows and Android
- **Windows**: Run with Python + Streamlit, or package later with tools like PyInstaller.
- **Android**: Host this app on a server/VPS and access from Chrome; use “Add to Home screen” for app-like usage.
