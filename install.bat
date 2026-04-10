@echo off

cls

color a

echo installing all requirements
echo.
echo this may take a moment
timeout /t 1 >nul

color 6

pip install -r requirements.txt

cls

echo all done you can close this window.
pause >nul

exit