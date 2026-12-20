from io import BytesIO

import pandas as pd
import pytest

from core.fea_audit import component_source_audit, reference_preview_allowed, source_audit_findings
from core.fea_results import FEAResultImportError, read_csibridge_force_workbook


def workbook(with_optional=True, bad_unit=False, steps=("Max", "Min"), blank_row=False):
    headers = ["BridgeObj", "SectCutNum", "Distance", "LocType", "OutputCase", "CaseType", "StepType", "P", "V2", "T", "M3"]
    units = ["Text", "Unitless", "m", "Text", "Text", "Text", "Text", "KN", "KN", "KN-m", "KN-m"]
    if with_optional:
        headers += ["V3", "M2"]
        units += ["N" if bad_unit else "KN", "KN-m"]
    records = []
    for i, step in enumerate(steps):
        if i and blank_row:
            records.append([None] * len(headers))
        r = ["B2_SPAN2", 1, 0, "After", "ULS", "Combination", step, -10-i, 20-i, 10-i, 30-i]
        if with_optional:
            r += [42-i, 300-i]
        records.append(r)
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        pd.DataFrame([["TABLE: Bridge Object Forces"], headers, units, *records]).to_excel(
            writer, sheet_name="Bridge Object Forces", header=False, index=False)
    return output.getvalue()


def parse(**kwargs):
    return read_csibridge_force_workbook(workbook(**kwargs), filename="test.xlsx", stage="uls")


def test_additional_component_roundtrip_and_excel_row_trace():
    p = parse(blank_row=True)
    assert set(p["units"]) >= {"M2", "V3"}
    assert {r["SourceRow"] for r in p["records"]} == {4, 6}
    rows = component_source_audit(p, ("M2",))
    assert rows[0]["Value"] == 299
    assert rows[0]["Source row"] == 6
    assert rows[1]["Value"] == 300
    assert rows[1]["Source state"] == "COMPONENT ENVELOPE"


def test_old_workbook_additional_missing_not_zero():
    p = parse(with_optional=False)
    assert component_source_audit(p, ("M2",))[0]["Value"] is None


def test_optional_units_validated():
    with pytest.raises(FEAResultImportError, match="Unsupported FEA units"):
        parse(bad_unit=True)


@pytest.mark.parametrize("steps", [("Max",), ("Min",), ("Max", "Min", "")])
def test_incomplete_or_mixed_step_type_rejected(steps):
    with pytest.raises(FEAResultImportError, match="both Max and Min"):
        parse(steps=steps)


def test_source_code_metadata_review_not_import_failure():
    p = parse()
    p["program_control"] = {"BridgeCode": "AASHTO LRFD 2014"}
    findings = source_audit_findings({"uls": p}, {"bridge_object": "B2_SPAN2", "design_code": "AASHTO LRFD 2020"})
    assert any("2014" in x["Evidence"] and "2020" in x["Evidence"] for x in findings)
    assert any("300.000" in x["Evidence"] for x in findings)


def test_reference_preview_never_active_for_imported_sources_or_new_span():
    project = {"name": "BG40", "bridge_object": "B2_SPAN1", "span_m": 40.0}
    assert reference_preview_allowed(project, {})
    assert not reference_preview_allowed(project, {"uls": parse()})
    assert not reference_preview_allowed({**project, "name": "BG45"}, {})
    assert not reference_preview_allowed({**project, "span_m": 43.525}, {})
