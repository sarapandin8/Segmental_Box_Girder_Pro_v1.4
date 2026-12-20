"""Regression tests for original CSiBridge one-workbook tendon imports."""
from __future__ import annotations

from copy import deepcopy
from io import BytesIO
import ast
from pathlib import Path

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from core.tendon_layout import (
    read_tendon_workbook, build_tendon_layout_model, TendonWorkbook,
    read_tendon_general_table, read_tendon_vertical_table, read_tendon_horizontal_table,
)
from core.tendon_adoption import (
    adopt_tendon_model, build_tendon_source_trace, tendon_model_fingerprint,
)

SHEETS = {
    "general": "Bridge Obj 11 - Pre 1 - General",
    "vertical": "Bridge Obj 12 - Pre 2 - Vert",
    "horizontal": "Bridge Obj 13 - Pre 3 - Horiz",
}


def _tables() -> dict[str, pd.DataFrame]:
    general = pd.DataFrame([
        ["TABLE: Bridge Object Definitions 11 - Prestress 1 - General"],
        ["BridgeObj", "Tendon", "Material", "TendonArea", "Force", "JackFrom", "LoadType"],
        ["Text", "Text", "Text", "m2", "KN", "Text", "Text"],
        ["DEMO_SPAN", "T1-L", "A416Gr270", .00308, 4297, "Start", "Force"],
        ["DEMO_SPAN", "T1-R", "A416Gr270", .00308, 4297, "Start", "Force"],
    ])
    vertical = pd.DataFrame([
        ["TABLE: Bridge Object Definitions 12 - Prestress 2 - Vertical Layout"],
        ["BridgeObj", "Tendon", "SegType", "TendonDist", "VertOff"],
        ["Text", "Text", "Text", "m", "m"],
        *[["DEMO_SPAN", tendon, "Linear", x, y]
          for tendon in ("T1-L", "T1-R") for x,y in [(0,-1.5),(20,-2.5),(40,-1.5)]],
    ])
    horizontal = pd.DataFrame([
        ["TABLE: Bridge Object Definitions 13 - Prestress 3 - Horizontal Layout"],
        ["BridgeObj", "Tendon", "SegType", "TendonDist", "HorizOff"],
        ["Text", "Text", "Text", "m", "m"],
        *[["DEMO_SPAN", tendon, "Linear", x, off]
          for tendon,off in [("T1-L",1.2),("T1-R",-1.2)] for x in (0,20,40)],
    ])
    return {SHEETS["general"]: general, SHEETS["vertical"]: vertical, SHEETS["horizontal"]: horizontal}


def _xlsx(tables: dict[str, pd.DataFrame]) -> bytes:
    out = BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        pd.DataFrame([["TABLE: Program Control"],["ProgramName"],["Text"],["Synthetic"]]).to_excel(
            writer, sheet_name="Program Control", header=False, index=False)
        for sheet, frame in tables.items():
            frame.to_excel(writer, sheet_name=sheet, header=False, index=False)
    return out.getvalue()


def test_workbook_finds_all_three_sheets_independent_of_order_and_short_names():
    tables = _tables()
    wb = read_tendon_workbook(_xlsx(dict(reversed(list(tables.items())))), "demo.xlsx")
    assert wb.worksheets == SHEETS
    assert wb.bridge_object == "DEMO_SPAN"
    for kind, reader in [("general",read_tendon_general_table),("vertical",read_tendon_vertical_table),("horizontal",read_tendon_horizontal_table)]:
        assert_frame_equal(wb.tables[kind], reader(tables[SHEETS[kind]]))
    assert [len(wb.tables[k]) for k in SHEETS] == [2,6,6]
    assert wb.tables["general"]["Aps_mm2"].sum() == 6160
    assert wb.tables["general"]["Force"].sum() == 8594
    assert wb.tables["horizontal"]["horiz_off_m"].min() == -1.2
    model = build_tendon_layout_model(*wb.tables.values(), active_bridge_object=wb.bridge_object)
    assert model["valid"] and model["span_m"] == 40
    assert model["total_area_mm2"] == 6160
    assert model["dp_avg_midspan_m"] == 2.5
    assert len(model["profile_rows"]) == 6
    assert all(meta["filename"] == "demo.xlsx" and meta["sha256_12"] == wb.sha256_12
               for meta in wb.project_import_rows()["source_meta"].values())


@pytest.mark.parametrize("problem, expected", [
    ("missing", "Missing required"),
    ("duplicate_sheet", "Duplicate general"),
    ("wrong_area_unit", "TendonArea unit must be m2"),
    ("wrong_force_unit", "Force unit must be kn"),
    ("wrong_offset_unit", "HorizOff unit must be m"),
    ("blank_number", "non-numeric VertOff"),
    ("wrong_bridge", "Multiple or inconsistent BridgeObj"),
    ("missing_tendon", "tendon identities do not match"),
    ("duplicate_station", "duplicate tendon or station key"),
    ("mismatched_ends", "start/end stations do not match"),
    ("wrong_load_type", "LoadType = Force"),
])
def test_workbook_rejects_bad_source_before_any_import(problem, expected):
    t = _tables()
    g, v, h = (t[SHEETS[k]] for k in SHEETS)
    if problem == "missing": del t[SHEETS["horizontal"]]
    elif problem == "duplicate_sheet": t["copy of general"] = g.copy()
    elif problem == "wrong_area_unit": g.iloc[2,3] = "mm2"
    elif problem == "wrong_force_unit": g.iloc[2,4] = "N"
    elif problem == "wrong_offset_unit": h.iloc[2,4] = "mm"
    elif problem == "blank_number": v.iloc[3,4] = None
    elif problem == "wrong_bridge": h.iloc[3:,0] = "OTHER"
    elif problem == "missing_tendon": t[SHEETS["vertical"]] = v.iloc[:6]
    elif problem == "duplicate_station": t[SHEETS["vertical"]] = pd.concat([v,v.iloc[[3]]],ignore_index=True)
    elif problem == "mismatched_ends": h.iloc[5,3] = 39
    elif problem == "wrong_load_type": g.iloc[3,6] = "Stress"
    with pytest.raises(ValueError, match=expected):
        read_tendon_workbook(_xlsx(t))


def _app_apply(project):
    # Execute only the atomic workbook update function, without launching Streamlit.
    path = Path(__file__).resolve().parents[1] / "app.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_apply_tendon_workbook")
    g = {"D":project,"TendonWorkbook":TendonWorkbook,"Any":object,
         "build_tendon_layout_model":build_tendon_layout_model,
         "tendon_model_fingerprint":tendon_model_fingerprint,
         "build_tendon_source_trace":build_tendon_source_trace}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),"exec"),g)
    return g[node.name]


def test_workbook_apply_mismatch_atomic_and_replacement_preserves_adopted_trace():
    project = {"project":{"bridge_object":"OTHER"},"section":{"yt_from_top_m":0.8},
               "tendon_layout":{},"prestress":{}}
    apply = _app_apply(project)
    first = read_tendon_workbook(_xlsx(_tables()),"first.xlsx")
    before = deepcopy(project)
    with pytest.raises(ValueError, match="active project span"):
        apply(first)
    assert project == before
    project["project"]["bridge_object"]="DEMO_SPAN"
    model = apply(first)
    tl=project["tendon_layout"]
    adopt_tendon_model(tl,project["prestress"],model,y_t_from_top_m=.8)
    old=deepcopy(tl["adopted_model"])
    old_prestress=deepcopy(project["prestress"])
    changed = _tables()
    changed[SHEETS["general"]].iloc[3:,3]=.00336
    renamed = {"new general" if s==SHEETS["general"] else s:f for s,f in changed.items()}
    next_model=apply(read_tendon_workbook(_xlsx(renamed),"second.xlsx"))
    assert next_model["total_area_mm2"]==6720
    assert tl["adopted_model"]==old
    assert project["prestress"]==old_prestress
    assert build_tendon_source_trace(tl,next_model)[0]["Worksheet"]=="new general"
    trace=build_tendon_source_trace(tl,tl["adopted_model"])
    assert trace[0]["Worksheet"]==SHEETS["general"]
    assert trace[0]["Filename"]=="first.xlsx"
    assert trace[0]["Imported rows"]==2


def test_default_workbook_import_has_explicit_csibridge_source_guide_and_legacy_mode():
    src=(Path(__file__).resolve().parents[1]/"app.py").read_text(encoding="utf-8")
    for value in (
        "Orb / File → Export → Excel → Model Definition →",
        "Bridge Data → Bridge Object Data",
        "Bridge Object Definitions 11 - Prestress 1 - General",
        "Bridge Object Definitions 12 - Prestress 2 - Vertical Layout",
        "Bridge Object Definitions 13 - Prestress 3 - Horizontal Layout",
        '["Single Excel workbook", "Separate files (legacy)"]',
        "Import workbook and build tendon model",
    ):
        assert value in src
