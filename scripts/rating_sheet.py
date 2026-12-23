#!/usr/bin/env python3
"""Rating sheet for two team members (uv run --with openpyxl python scripts/rating_sheet.py). One tab per rater."""
import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
rows = [r for r in json.loads((ROOT / "eval/results/r2.json").read_text()) if r["rag"]["status"] == "answered"]
wb = Workbook()
info = wb.active
info.title = "How to rate"
for line in ["BioLit: is the science right?", "",
             f"{len(rows)} answers. Two members rate all of them separately, each on their own tab, without comparing notes.",
             "Read the question and the answer, then check the answer against the passages beside it.", "",
             "2 = correct, and the passages support it", "1 = partly correct, or something important is missing or unsupported",
             "0 = wrong, or the passages do not support it", "",
             "Write a short note whenever you give 0 or 1. The results below fill in by themselves.", ""]:
    info.append([line])
n = len(rows) + 1
a, b = f"'Rater A'!E2:E{n}", f"'Rater B'!E2:E{n}"
for label, f in [("Rated by A", f"=COUNT({a})"), ("Rated by B", f"=COUNT({b})"),
                 ("Average A (out of 2)", f'=IFERROR(AVERAGE({a}),"")'), ("Average B (out of 2)", f'=IFERROR(AVERAGE({b}),"")'),
                 ("Same rating given (of answers rated by both)",
                  f'=IFERROR(SUMPRODUCT(({a}={b})*({a}<>"")*({b}<>""))/SUMPRODUCT(({a}<>"")*({b}<>"")),"")')]:
    info.append([label, f])
info["B16"].number_format = "0%"
info["B14"].number_format = info["B15"].number_format = "0.00"
info["A1"].font = Font(bold=True, size=16)
info.column_dimensions["A"].width = 95
for name in ("Rater A", "Rater B"):
    ws = wb.create_sheet(name)
    ws.append(["ID", "Question", "BioLit's answer", "Passages it cites", "Rating (0, 1, 2)", "Note"])
    for r in rows:
        src = "\n\n".join(f"[S{s['n']}] {s['title']} ({s['year']})\n{s['url']}\n{s['text']}" for s in r["rag"]["sources"])
        ws.append([r["case"]["id"], r["case"]["question"], r["rag"]["text"], src[:32000], None, None])
    for col, w in zip("ABCDEF", (7, 32, 70, 90, 12, 36)):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[row[0].row].height = 380
    for c in ws[1]:
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="A63A22")
    dv = DataValidation(type="list", formula1='"0,1,2"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"E2:E{n}")
    ws.conditional_formatting.add(f"E2:E{n}", CellIsRule(operator="equal", formula=["0"], fill=PatternFill("solid", bgColor="F2A38C")))
    ws.freeze_panes = "C2"
out = ROOT / "round2_deliverables" / "BioLit_Rating_Sheet.xlsx"
wb.save(out)
print(out, len(rows), "answers")
