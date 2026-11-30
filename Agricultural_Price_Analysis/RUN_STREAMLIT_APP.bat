@echo off
cd /d "%~dp0"

echo Starting Agricultural Price Analysis...
echo Opening http://localhost:8502

python -m streamlit run streamlit_app/app.py --server.port 8502

pause
