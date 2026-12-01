#!/bin/sh
uvicorn backend.main:app --host 127.0.0.1 --port 8000 &
exec streamlit run frontend/app.py --server.address 0.0.0.0 --server.port 8501 --browser.serverAddress localhost
