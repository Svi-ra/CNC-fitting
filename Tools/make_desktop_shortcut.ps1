# make_desktop_shortcut.ps1 -- put "Проверка заказа" on the desktop.
#
# The shortcut starts check_order_ui.py with pythonw.exe (no console window);
# the page opens in the default browser. Run once per computer:
#
#     powershell -ExecutionPolicy Bypass -File make_desktop_shortcut.ps1
#
# The file is saved as UTF-8 with a BOM so Windows PowerShell 5.1 reads the
# Cyrillic name right.

$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "check_order_ui.py"
if (-not (Test-Path $script)) { throw "check_order_ui.py not found next to this script" }

# the real python.exe, not the Microsoft Store stub, then its pythonw.exe
$py = & python -c "import sys; print(sys.executable)" 2>$null
if (-not $py) { throw "Python not found on PATH" }
$pyw = Join-Path (Split-Path $py) "pythonw.exe"
if (-not (Test-Path $pyw)) { $pyw = $py }

$desktop = [Environment]::GetFolderPath("Desktop")
$lnk = Join-Path $desktop "Проверка заказа.lnk"
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut($lnk)
$s.TargetPath = $pyw
$s.Arguments = '"' + $script + '"'
$s.WorkingDirectory = $PSScriptRoot
$s.IconLocation = "$env:SystemRoot\System32\shell32.dll,22"
$s.Description = "Проверка заказа: спецификация, программы ЧПУ, 3D-модель"
$s.Save()
Write-Output "Shortcut: $lnk -> $pyw $script"
