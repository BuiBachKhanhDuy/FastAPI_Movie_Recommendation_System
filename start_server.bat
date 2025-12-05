@echo off
echo Activating virtual environment...
call venv\Scripts\activate.bat

echo.
echo Starting FastAPI server...
echo Backend will be available at: http://127.0.0.1:8000
echo API docs will be available at: http://127.0.0.1:8000/docs
echo.
echo Press CTRL+C to stop the server
echo.

uvicorn back_end.app:app --host 127.0.0.1 --port 8000 --reload

pause

