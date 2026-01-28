import os
import re
import tempfile
from pathlib import Path
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app.schemas import ResumeStructured
from app.services.llm import structure_resume_text
from app.settings import settings
from app.utils.docx_extract import extract_docx_text
from app.utils.pdf_convert import convert_docx_to_pdf
from app.utils.template import render_resume_docx


app = FastAPI(title="Resume PDF SaaS Demo")


_STATE_TZ: dict[str, str] = {
    "AL": "America/Chicago",
    "AK": "America/Anchorage",
    "AZ": "America/Phoenix",
    "AR": "America/Chicago",
    "CA": "America/Los_Angeles",
    "CO": "America/Denver",
    "CT": "America/New_York",
    "DC": "America/New_York",
    "DE": "America/New_York",
    "FL": "America/New_York",
    "GA": "America/New_York",
    "HI": "Pacific/Honolulu",
    "IA": "America/Chicago",
    "ID": "America/Denver",
    "IL": "America/Chicago",
    "IN": "America/Indiana/Indianapolis",
    "KS": "America/Chicago",
    "KY": "America/New_York",
    "LA": "America/Chicago",
    "MA": "America/New_York",
    "MD": "America/New_York",
    "ME": "America/New_York",
    "MI": "America/Detroit",
    "MN": "America/Chicago",
    "MO": "America/Chicago",
    "MS": "America/Chicago",
    "MT": "America/Denver",
    "NC": "America/New_York",
    "ND": "America/Chicago",
    "NE": "America/Chicago",
    "NH": "America/New_York",
    "NJ": "America/New_York",
    "NM": "America/Denver",
    "NV": "America/Los_Angeles",
    "NY": "America/New_York",
    "OH": "America/New_York",
    "OK": "America/Chicago",
    "OR": "America/Los_Angeles",
    "PA": "America/New_York",
    "RI": "America/New_York",
    "SC": "America/New_York",
    "SD": "America/Chicago",
    "TN": "America/Chicago",
    "TX": "America/Chicago",
    "UT": "America/Denver",
    "VA": "America/New_York",
    "VT": "America/New_York",
    "WA": "America/Los_Angeles",
    "WI": "America/Chicago",
    "WV": "America/New_York",
    "WY": "America/Denver",
}


def _timezone_from_location(location: str) -> tuple[str, ZoneInfo]:
    loc = (location or "").strip()
    m = re.search(r"\b([A-Z]{2})\b", loc)
    state = m.group(1) if m else ""
    tz_name = _STATE_TZ.get(state, "America/New_York")
    return tz_name, ZoneInfo(tz_name)


def _next_weekdays(start: datetime, count: int) -> list[datetime]:
    days: list[datetime] = []
    cur = start
    while len(days) < count:
        cur = cur + timedelta(days=1)
        if cur.weekday() < 5:
            days.append(cur)
    return days


def _format_availability(d1: datetime, d2: datetime, start_t: time, end_t: time) -> str:
    # Example style: "9 January to 10 January 10:00 AM to 12:00 PM"
    d1s = d1.strftime("%-d %B")
    d2s = d2.strftime("%-d %B")
    ts = datetime.combine(d1.date(), start_t).strftime("%-I:%M %p")
    te = datetime.combine(d1.date(), end_t).strftime("%-I:%M %p")
    return f"{d1s} to {d2s} {ts} to {te}"

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"] ,
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/process-file")
async def process_file(
    file: UploadFile = File(...),
    willing_to_relocate: str | None = Form(default=None),
):
    if not file.filename or not file.filename.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Please upload a .docx file")

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        in_path = tmp / "input.docx"
        rendered_docx = tmp / "rendered_resume.docx"
        out_pdf = tmp / "resume.pdf"

        content = await file.read()
        in_path.write_bytes(content)

        text = extract_docx_text(str(in_path))
        if not text:
            raise HTTPException(status_code=400, detail="Could not extract text from DOCX")

        try:
            structured: ResumeStructured = structure_resume_text(text)
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"LLM processing failed: {e}")

        companies = " ".join([(e.company or "") for e in structured.experience])
        companies_norm = re.sub(r"[^a-z0-9]+", " ", companies.lower()).strip()
        has_tcs = (
            "tata consultancy services" in companies_norm
            or re.search(r"\btcs\b", companies_norm) is not None
        )
        structured.former_tcs_employee_or_contractor = "Yes" if has_tcs else "No"

        try:
            tz_name, tz = _timezone_from_location(structured.location)
            now_local = datetime.now(tz)
            days = _next_weekdays(now_local, 4)
            d1 = days[0]
            d2 = days[-1]
            start_t = time(10, 0)
            end_t = time(12, 0)
            structured.interview_timezone = tz_name
            structured.interview_availability = _format_availability(d1, d2, start_t, end_t)
        except Exception:
            structured.interview_timezone = structured.interview_timezone or "America/New_York"
            structured.interview_availability = structured.interview_availability or ""

        if willing_to_relocate is not None:
            v = willing_to_relocate.strip()
            if v.lower() in {"yes", "y", "true", "1"}:
                structured.willing_to_relocate = "Yes"
            elif v.lower() in {"no", "n", "false", "0"}:
                structured.willing_to_relocate = "No"
            else:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid willing_to_relocate value. Use Yes or No.",
                )

        try:
            render_resume_docx(structured, str(rendered_docx))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Template rendering failed: {e}")

        try:
            convert_docx_to_pdf(str(rendered_docx), str(out_pdf))
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

        try:
            pdf_bytes = out_pdf.read_bytes()
        except FileNotFoundError:
            raise HTTPException(
                status_code=500,
                detail="PDF was not produced by the converter. Please ensure LibreOffice is installed and try again.",
            )

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="resume.pdf"',
                "Cache-Control": "no-store",
            },
        )
