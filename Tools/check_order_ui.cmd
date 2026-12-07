@echo off
rem The order check in a browser: starts the local server without a console
rem window and opens the page. A second start only opens the page again.
where pythonw >nul 2>nul && (start "" pythonw "%~dp0check_order_ui.py" & exit /b)
start "" python "%~dp0check_order_ui.py"
