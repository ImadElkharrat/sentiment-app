@echo off
setlocal
set "SENTIMENT_MODELE=%~dp0Lib\site-packages\sentiment_app\modele\sentiment.joblib"
"%~dp0python\python.exe" -m sentiment_app.cli %*
exit /b %ERRORLEVEL%
