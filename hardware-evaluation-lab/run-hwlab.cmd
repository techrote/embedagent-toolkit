@echo off
py -3.12 "%~dp0hwlab.py" %*
exit /b %ERRORLEVEL%
