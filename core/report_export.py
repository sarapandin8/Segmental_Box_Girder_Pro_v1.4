"""Prepare coherent, immutable DRAFT export bundles for a single project revision.

The identity is deliberately strict: any project-content, mode, or UI load epoch
change invalidates the cached file. It is not an engineering acceptance stamp.
"""
from dataclasses import dataclass
from copy import deepcopy
from hashlib import sha256
import json
import csv
from io import StringIO
from core.design_summary import snapshot, display_rows
from core.design_review_report import _render_review_docx
from core.report_style import REPORT_MODES

RELEASE = "COMMERCIAL.SMARTWORKFLOW.2.HF1"


def project_revision(project):
    # Hash the actual payload, not just project name, source-file hashes, or UI
    # report mode. Do not run schema migration or write derived data here.
    return sha256(json.dumps(project,sort_keys=True,separators=(",",":"),
                              ensure_ascii=False,default=None).encode("utf-8")).hexdigest()


def _md(value):
    # Escape markup from project-controlled references; keep one row per entry.
    import html
    return html.escape(str(value)).replace("\\","\\\\").replace("|","\\|").replace("\r"," ").replace("\n"," ")


def _md_table(rows):
    if not rows:return "(None)"
    keys=list(rows[0])
    return "\n".join(["| "+" | ".join(map(_md,keys))+" |",
                     "| "+" | ".join(["---"]*len(keys))+" |"]+
                    ["| "+" | ".join(_md(row[k]) for k in keys)+" |" for row in rows])


def markdown_summary(project, summary, revision, mode):
    p=project["project"]
    lines=[f"# Segmental Box Girder Pro — {RELEASE}",
           summary["status"],
           f"Project: {_md(p.get('name','—'))} / {_md(p.get('bridge_object','—'))}",
           f"Nominal span: {_md(p.get('span_m','—'))} m",
           f"Design basis: {_md(p.get('design_code','—'))}",
           f"Word format: {REPORT_MODES[mode][0]}",
           f"Prepared project snapshot SHA-256: {revision}",
           "Current local reviews only. No single project D/C. Missing, stale or unresolved results are not zero or pass.",
           "## Input and analysis readiness",
           _md_table(display_rows(summary["sources"])),
           "## Governing reviewed comparisons",
           _md_table(display_rows(summary["checks"])),
           "## CSiBridge run reconciliation",
           "Recorded run: "+_md(summary["recorded_run"] or "Not reconciled"),
           _md_table(summary["connections"]),
           "## Outstanding design scope",
           "\n".join("- "+_md(note) for note in summary["outstanding"])]
    return "\n\n".join(lines)+"\n"


def _csv_value(value):
    # Spreadsheet-safe text; keep actual numeric cells numeric (including zero).
    if value is None:return ""
    if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")):
        return "'"+value
    return value


def register_csv(summary,revision=None):
    """Preserve unrounded metric and unit; missing numeric fields stay empty."""
    fields=["Register","Chapter","Check","Status","Value","Unit","Governing",
            "Coverage","Reference","Project snapshot SHA-256"]
    buf=StringIO(newline="")
    writer=csv.DictWriter(buf,fieldnames=fields)
    writer.writeheader()
    for group,key in (("Source readiness","sources"),("Local comparison","checks")):
        for r in summary[key]:
            row=dict(r,Register=group)
            row["Project snapshot SHA-256"]=revision
            writer.writerow({k:_csv_value(row.get(k)) for k in fields})
    for r in summary["connections"]:
        row={"Register":"Analysis run reconciliation","Chapter":r["Chapter"],"Check":r["Source"],
             "Status":r["Connection"],"Coverage":r["Evidence"],"Reference":r["Reference"],
             "Project snapshot SHA-256":revision}
        writer.writerow({k:_csv_value(row.get(k)) for k in fields})
    return buf.getvalue().encode("utf-8-sig")


@dataclass(frozen=True)
class PreparedReport:
    revision: str
    mode: str
    epoch: int
    word: bytes
    markdown: str
    csv: bytes


def prepare_report(project,mode,epoch=0):
    if mode not in REPORT_MODES:raise ValueError("Unknown report mode.")
    # Work on a snapshot, never modify active edits. This also ensures all files
    # are generated from identical records after the same source-gate evaluation.
    frozen=deepcopy(project)
    revision=project_revision(frozen)
    summary=snapshot(frozen)
    word=_render_review_docx(frozen,summary,mode=mode,revision=revision)
    if project_revision(frozen)!=revision:
        raise ValueError("Report renderer changed the project snapshot; no report prepared.")
    if project_revision(project)!=revision:
        raise ValueError("Project changed during generation; prepare again.")
    return PreparedReport(revision,mode,epoch,word,
                          markdown_summary(frozen,summary,revision,mode),
                          register_csv(summary,revision))


def prepared_is_current(prepared,project,mode,epoch=0):
    if not isinstance(prepared,PreparedReport) or (mode,epoch)!=(prepared.mode,prepared.epoch):
        return False
    return prepared.revision==project_revision(project)
