#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
check_order.py -- run every check on one order folder and return a single
report: the cut list, the MPR programs and the 3D model, alone and against
each other. The browser page (check_order_ui.py) shows this report; from the
command line it prints it, or writes it as JSON.

    <order>\Detaliere\*.xlsx    cut lists          check_banding.py
    <order>\Gaurire\*.mpr       programs           check_mpr.py, check_banding.py
    <order>\3d_model\*.dxf      model              check_model.py (DXF read directly)

Usage:
    python check_order.py C:\orders\1863-A
    python check_order.py C:\orders\1863-A --json report.json

Exit code: 0 clean, 1 warnings only, 2 errors.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_banding as CB  # noqa: E402
import check_model as CM  # noqa: E402
import check_mpr as CMPR  # noqa: E402
from msgs import M, translations  # noqa: E402

CHECKS = {
    "banding": "Кромка: спецификация ↔ программы",
    "mpr": "Программа ЧПУ",
    "model": "3D-модель",
}
CODES = {
    "list": "Общий лист ↔ листы по материалам", "cells": "Ячейки кромки",
    "name": "Имя программы", "mark": "Метка кромки", "size": "Размер программы",
    "side": "Сторона кромки", "read": "Чтение файла",
    "solid": "Тело модели", "attr": "Атрибуты модели", "thick": "Толщина материала",
    "overlap": "Пересечение деталей", "mate": "Ответное отверстие",
    "match": "Модель ↔ спецификация", "qty": "Количество", "band": "Кромка в модели",
    "bandclosed": "Кромка на закрытом ребре",
    "holes": "Отверстия: модель ↔ программа", "noprog": "Нет программы",
    "struct": "Структура файла", "coords": "Координаты", "depth": "Глубина",
    "dia": "Диаметр", "groove": "Паз", "contour": "Контур", "pocket": "Выборка", "fastener": "Присадка ↔ отверстия", "runner": "Направляющие ящиков", "attr": "Атрибуты модели",
}

# check_mpr.py speaks English: its messages, pattern -> (Russian, Romanian), code.
# The English is check_mpr's own text.
MPR_RU = [
    (r"^LF line endings.*", "окончания строк LF — woodWOP откроет программу как пустую заготовку",
     "terminații de rând LF — woodWOP va deschide programul ca semifabricat gol", "struct"),
    (r"^mixed line endings: (\d+) LF but only (\d+) CRLF", r"смешанные окончания строк: \1 LF, из них CRLF только \2",
     r"terminații de rând amestecate: \1 LF, dintre care CRLF doar \2", "struct"),
    (r"^does not end with '!'", "файл не заканчивается на «!»", "fișierul nu se termină cu „!”", "struct"),
    (r"^does not start with '\[H'", "файл не начинается с «[H»", "fișierul nu începe cu „[H”", "struct"),
    (r"^no _BSX/_BSY/_BSZ in the data head", "в заголовке нет _BSX/_BSY/_BSZ", "antetul nu are _BSX/_BSY/_BSZ", "struct"),
    (r"^implausible part size (.*)", r"неправдоподобный размер детали \1", r"dimensiune de piesă neplauzibilă \1", "struct"),
    (r"^WerkStck (\w+)=(\S+) but header says (\S+)", r"WerkStck: \1=\2, а в заголовке \3",
     r"WerkStck: \1=\2, iar în antet \3", "struct"),
    (r"^(\w+): (XA|YA|XE|YE|ZA)=(\S+) outside 0\.\.(\S+)", r"\1: \2=\3 вне детали (0…\4)",
     r"\1: \2=\3 în afara piesei (0…\4)", "coords"),
    (r"^(\w+): TI=(\S+) deeper than the (\S+) mm part", r"\1: глубина \2 больше толщины детали \3 мм",
     r"\1: adâncimea \2 depășește grosimea piesei de \3 mm", "depth"),
    (r"^(\w+): TI=(\S+) is not positive", r"\1: глубина \2 не положительная", r"\1: adâncimea \2 nu e pozitivă", "depth"),
    (r"^(\w+): DU=(\S+) outside (\S+)\.\.(\S+) mm", r"\1: диаметр \2 вне диапазона \3…\4 мм",
     r"\1: diametrul \2 în afara intervalului \3…\4 mm", "dia"),
    (r"^BohrHoriz: unknown BM=(.*)", r"BohrHoriz: неизвестное направление BM=\1", r"BohrHoriz: direcție necunoscută BM=\1", "struct"),
    (r"^Nuten: TI=(\S+) saws through the (\S+) mm part", r"паз глубиной \1 пропиливает деталь \2 мм насквозь",
     r"canalul de adâncime \1 taie piesa de \2 mm de tot", "groove"),
    (r"^Nuten: NB=(\S+) is not a width", r"паз: ширина NB=\1 недопустима", r"canal: lățimea NB=\1 nu e validă", "groove"),
    (r"^Nuten: start and end are the same point", "паз: начало и конец в одной точке",
     "canal: începutul și sfârșitul sunt în același punct", "groove"),
    (r"^Konturfraesen (references|starts at) missing element (.*)", r"контур ссылается на несуществующий элемент \2",
     r"conturul trimite la un element inexistent \2", "contour"),
]


def _mpr_ru(msg):
    """check_mpr's English message -> (message in three languages, code)."""
    for pat, ru, ro, code in MPR_RU:
        if re.match(pat, msg):
            m = M(re.sub(pat, ru, msg), re.sub(pat, ro, msg), msg)
            return m, code
    return M(msg, msg, msg), "struct"


def mpr_findings(files, nr_of):
    out = []
    for f in files:
        try:
            with open(f, "rb") as fh:
                raw = fh.read()
        except OSError as exc:
            out.append({"level": "error", "check": "mpr", "code": "read", "part": nr_of.get(f),
                        "file": f, "msg": M("не удалось прочитать: %s", "nu s-a putut citi: %s", "could not read: %s", str(exc))})
            continue
        txt = raw.decode("cp1252", errors="replace").replace("\r\n", "\n")
        issues, _n = CMPR.check_text(txt, 1.0, 60.0)
        for msg in CMPR.check_bytes(raw) + issues:
            ru, code = _mpr_ru(msg)
            out.append({"level": "error", "check": "mpr", "code": code, "part": nr_of.get(f),
                        "file": f, "msg": ru})
    return out


def run(order, model_json=None, use_model=True):
    t0 = time.time()
    order = os.path.abspath(order)
    report = {"order": order, "name": os.path.basename(order.rstrip("\\/")),
              "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"), "sources": {}, "findings": [],
              "parts": []}
    if not os.path.isdir(order):
        report["fatal"] = M("папка не найдена: %s", "dosarul nu există: %s", "folder not found: %s", order)
        report["fatal_tr"] = translations(report["fatal"])
        return report

    xlsx = CB.find_cut_lists(order)
    b = CB.collect(order)
    progs = CB.find_programs(b["mpr_dir"])
    report["sources"]["xlsx"] = {"files": [os.path.basename(x) for x in xlsx],
                                 "lines": len(b["lines"]),
                                 "status": "ok" if xlsx else "absent"}
    report["sources"]["mpr"] = {"count": len(progs), "dir": b["mpr_dir"],
                                "status": "ok" if progs else "absent"}
    findings = list(b["findings"])

    nr_of = {f: nr for nr, fs in b["programs"].items() for f in fs}
    findings += mpr_findings(progs, nr_of)

    if use_model:
        data = None
        if model_json:
            with open(model_json, encoding="utf-8") as fh:
                data = json.load(fh)
        try:
            m = CM.collect(order, data, banding=b)
        except Exception as exc:  # a broken model must not hide the rest
            m = {"status": "not_checked", "reason": M("ошибка при проверке модели: %s", "eroare la verificarea modelului: %s",
                                     "the model check failed: %s", str(exc)),
                 "findings": [], "model": None}
        report["sources"]["model"] = {"status": m["status"],
                                      "reason": m.get("reason") or (M("в папке нет 3D-модели (3d_model\\*.dxf)",
                                                                      "dosarul nu are model 3D (3d_model\\*.dxf)",
                                                                      "the folder has no 3D model (3d_model\\*.dxf)")
                                                                    if m["status"] == "absent" else None),
                                      "file": m.get("model"), "bodies": m.get("bodies"),
                                      "reader": m.get("reader")}
        report["sources"]["model"]["reason_tr"] = translations(report["sources"]["model"]["reason"])
        if m.get("glb"):
            report["model3d"] = {"url": "/model/%s" % os.path.basename(m["glb"]),
                                 "approx": bool(m.get("glb_approx")),
                                 "bodies": m.get("body_list", []),
                                 "hardware": [{k: h[k] for k in ("i", "name", "category", "layer")}
                                              for h in m.get("hardware", [])],
                                 "fasteners": m.get("fasteners", [])}
        report["sources"]["model"]["hardware"] = len(m.get("hardware", []))
        findings += m["findings"]
        if m["status"] == "not_checked":
            findings.append({"level": "info", "check": "model", "code": "read", "part": None,
                             "file": m.get("model"), "msg": M("модель не проверена: %s", "modelul nu a fost verificat: %s",
                                     "the model was not checked: %s", m["reason"])})
    else:
        report["sources"]["model"] = {"status": "skipped"}

    for nr in b["unchecked"]:
        findings.append({"level": "info", "check": "banding", "code": "noprog", "part": nr,
                         "file": None, "msg": M("кромка есть, но программы нет — метки сверить не с чем",
                                  "are cant, dar nu are program — marcajele nu au cu ce fi comparate",
                                  "banded, but no program — no marks to compare")})

    for f in findings:
        f["check_name"] = CHECKS.get(f["check"], f["check"])
        f["code_name"] = CODES.get(f["code"], f["code"])
        f["file_name"] = os.path.basename(f["file"]) if f.get("file") else None
        f["msg_tr"] = translations(f["msg"])          # the browser page's Romanian and English
    order_lv = {"error": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda f: (CB.sort_nr(f["part"]) if f["part"] else (-1, ""),
                                 order_lv.get(f["level"], 3)))
    report["findings"] = findings

    lines = sorted(b["lines"], key=lambda l: CB.sort_nr(l["nr"]))
    for l in lines:
        lv = {f["level"] for f in findings if f["part"] == l["nr"]}
        report["parts"].append({
            "nr": l["nr"], "name": l["name"], "material": l["material"],
            "L": CB._num(l["L"]), "W": CB._num(l["W"]), "qty": CB._num(l["qty"]),
            "edges": [e for e in CB.EDGES if l["edges"][e]],
            "programs": [os.path.basename(f) for f in b["programs"].get(l["nr"], [])],
            "level": "error" if "error" in lv else "warning" if "warning" in lv else
                     "info" if "info" in lv else "ok"})
    report["counts"] = {k: sum(1 for f in findings if f["level"] == k) for k in ("error", "warning", "info")}
    report["duration"] = round(time.time() - t0, 1)
    return report


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="Check an order folder: cut list, programs, model.")
    ap.add_argument("order")
    ap.add_argument("--json", help="write the report here")
    ap.add_argument("--model-json", help="use this rhino_dump.py output instead of asking Rhino")
    ap.add_argument("--no-model", action="store_true", help="skip the 3D model")
    a = ap.parse_args(argv)
    r = run(a.order, a.model_json, not a.no_model)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(r, fh, ensure_ascii=False, indent=1)
    if r.get("fatal"):
        print(r["fatal"])
        return 2
    tags = {"error": "ОШИБКА", "warning": "ВНИМАНИЕ", "info": "инфо"}
    for f in r["findings"]:
        print("%-8s %-5s %-34s %s%s" % (tags[f["level"]], f["part"] or "", f["code_name"], f["msg"],
                                        "  [%s]" % f["file_name"] if f["file_name"] else ""))
    c = r["counts"]
    print("\nошибок: %d, предупреждений: %d, инфо: %d  (%s с)" % (c["error"], c["warning"], c["info"], r["duration"]))
    return 2 if c["error"] else 1 if c["warning"] else 0


if __name__ == "__main__":
    sys.exit(main())
