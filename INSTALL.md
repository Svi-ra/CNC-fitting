# Setting up CNC-fitting on a new computer

Everything here runs on Windows 10 / 11, x64. The converters need only
Python; the order check adds a few optional pieces, each of which only
improves something — nothing below is required to start.

| What | Needed for | Without it |
| --- | --- | --- |
| Python 3.10+ (3.8+ for the converters alone) | everything | nothing runs |
| `cadquery-ocp` (Open CASCADE) | the exact 3D mesh in the order check | `mapbox-earcut` meshes instead |
| `mapbox-earcut` | the 3D mesh where OCCT is missing | bodies drawn as boxes, no bores |
| LibreDWG `dwgread.exe` | a `.dwg` model in the order check | export the model to DXF |
| Rhino 8 | a `.3dm` / STEP model in the order check, the Grasshopper components | use DXF; the components live in Rhino anyway |
| Microsoft Edge or Google Chrome | the assembly scheme's PDF | the PDF button fails; the rest works |
| Excel (Windows) | `CutListImport.bas` | — |

## 1. Python

1. Install Python 3.10 or newer, **64-bit**, from
   [python.org](https://www.python.org/downloads/windows/). In the
   installer tick **Add python.exe to PATH**. Avoid the Microsoft Store
   build: the desktop shortcut needs a real `pythonw.exe`.
2. Check it in a new PowerShell window:

   ```powershell
   python --version
   ```

   If this opens the Microsoft Store, turn off the `python.exe` /
   `python3.exe` aliases in *Settings → Apps → Advanced app settings → App
   execution aliases* and open a new window.

## 2. The repository

```powershell
git clone https://github.com/Svi-ra/CNC-fitting.git D:\CNC-fitting
```

Without git: *Code → Download ZIP* on GitHub, and unpack it anywhere. The
path may be anything; the examples below use `D:\CNC-fitting`.

## 3. Python packages (for the 3D view)

```powershell
python -m pip install -r D:\CNC-fitting\Tools\requirements.txt
```

This installs Open CASCADE's Python bindings (`cadquery-ocp`; with the
VTK and matplotlib it brings along, several hundred MB) and `mapbox-earcut`
with `numpy`. Check that both meshers load:

```powershell
python -c "import sys; sys.path.insert(0, r'D:\CNC-fitting\Tools'); import dwg_dump; print(dwg_dump.mesher())"
```

It prints `occt` (Open CASCADE), `earcut` (fallback only) or `None`
(bodies as boxes).

**No internet on the shop PC?** On a computer with the same Python version,
download the wheels and carry the folder over:

```powershell
python -m pip download -r D:\CNC-fitting\Tools\requirements.txt -d C:\wheels
```

```powershell
python -m pip install --no-index --find-links C:\wheels -r D:\CNC-fitting\Tools\requirements.txt
```

## 4. Optional: DWG models (LibreDWG)

A DXF model is read directly. For a `.dwg`, download a `win64` build of
LibreDWG from its [releases](https://github.com/LibreDWG/libredwg/releases)
and unpack it so that `dwgread.exe` sits at

```
%LOCALAPPDATA%\CNC-fitting\libredwg\<version>\dwgread.exe
```

(for example `...\libredwg\0.13.3\dwgread.exe`; the newest version folder
wins), or put `dwgread.exe` on `PATH`.

## 5. Optional: Rhino 8

Only for models that are neither DXF nor DWG, and for the Grasshopper
components. Install Rhino 8 in its default folder
(`C:\Program Files\Rhino 8`). The order check sends its reader to a running
Rhino through RhinoCode: if Rhino is open but does not answer, close its
start window, run the `ScriptEditor` command once and check again.

The Grasshopper components (`Tools/gh_*.py`) are pasted into Rhino 8
Script components set to Python 3 — see
[Tools/README.md](Tools/README.md#grasshopper-component).

## 6. Start

### Order check in the browser

Make the desktop shortcut once:

```powershell
powershell -ExecutionPolicy Bypass -File D:\CNC-fitting\Tools\make_desktop_shortcut.ps1
```

Then double-click **«Проверка заказа»**. The page opens at
`http://127.0.0.1:8765/`; the server serves this computer only and stops
about two minutes after the last tab closes. Other ways to start it:

```powershell
D:\CNC-fitting\Tools\check_order_ui.cmd
```

```powershell
python D:\CNC-fitting\Tools\check_order_ui.py --port 8766 --no-browser
```

The page's top-right pill says how the model will be read and meshed
(hover it). An order folder holds `Detaliere\` (cut lists), `Gaurire\`
(MPR programs) and `3d_model\` (the model). The user guide is
[Docs/check-order-ui.md](Docs/check-order-ui.md) (in Russian).

### Order check on the command line

```powershell
python D:\CNC-fitting\Tools\check_order.py C:\orders\1863-A
```

### DXF → MPR

```powershell
python D:\CNC-fitting\Tools\dxf2mpr.py C:\parts -r -o C:\out --log C:\out\convert-log.csv
```

Or drag DXF files or a folder onto `Tools\dxf2mpr.cmd`.

## 7. Where things are kept

| Path | What |
| --- | --- |
| `%LOCALAPPDATA%\CNC-fitting\cache\` | each model read once, as JSON and GLB, keyed by file path, size and time. Safe to delete; it is rebuilt. A model read before OCCT was installed is re-read automatically. |
| `%LOCALAPPDATA%\CNC-fitting\libredwg\` | LibreDWG, if installed as above |

## 8. Troubleshooting

| Symptom | Fix |
| --- | --- |
| `python` opens the Microsoft Store | step 1: turn off the app execution aliases |
| Pill says «Модель без Rhino, 3D упрощённо» | step 3, then **Перечитать модель** on the page |
| `dwg_dump.mesher()` prints `earcut` | `cadquery-ocp` did not install: check `python -m pip show cadquery-ocp`; Python must be 64-bit, 3.10+ |
| DWG not read | step 4, or export the model to DXF |
| Page does not open, port busy | `python Tools\check_order_ui.py --port 8766` |
| PDF of the scheme fails | install Edge or Chrome |
| Rhino open but «не принимает скрипты» | step 5: `ScriptEditor` once |
