@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
echo Starting Partner Company Monitoring System...
python -m streamlit run app.py
pause
