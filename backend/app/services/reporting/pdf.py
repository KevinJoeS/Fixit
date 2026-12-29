"""Lays out the diagnostic report as an A4 PDF."""

import io
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Flowable,
    Frame,
    Image,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

FONTS = Path(__file__).resolve().parents[2] / "assets" / "fonts"
REGULAR, BOLD, FALLBACK = "FixItText", "FixItText-Bold", "FixItFallback"

INK = colors.HexColor("#17211F")
MUTED = colors.HexColor("#52605C")
LINE = colors.HexColor("#CFD8D4")
WASH = colors.HexColor("#EEF3F1")
TEAL = colors.HexColor("#0F5C55")
RED = colors.HexColor("#A3211B")
RED_WASH = colors.HexColor("#FCEDEB")

MARGIN = 20 * mm
WIDTH = A4[0] - 2 * MARGIN

STATUS_LABELS = {
    "supported": "Supported",
    "professional_inspection": "Requires professional inspection",
    "possible": "Possible",
    "unknown": "Unknown",
    "less_likely": "Less likely",
    "ruled_out": "Ruled out",
}
CONDITION_LABELS = {"like_new": "Like new", "good": "Good", "worn": "Worn", "damaged": "Damaged"}
WARRANTY_LABELS = {"active": "Active", "expired": "Expired", "none": "None", "unknown": "Not known"}
SOURCE_LABELS = {"description": "Taken from your description", "device": "Taken from the device details"}
COST_SOURCE_LABELS = {
    "technician_quote": "technician's quote",
    "seen_price": "price you looked up",
    "user_estimate": "your own estimate",
}


def _register_fonts() -> None:
    if REGULAR in pdfmetrics.getRegisteredFontNames():
        return
    pdfmetrics.registerFont(TTFont(REGULAR, str(FONTS / "AtkinsonHyperlegibleNext-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(BOLD, str(FONTS / "AtkinsonHyperlegibleNext-Bold.ttf")))
    pdfmetrics.registerFont(TTFont(FALLBACK, str(FONTS / "DejaVuSans.ttf")))
    pdfmetrics.registerFontFamily(REGULAR, normal=REGULAR, bold=BOLD, italic=REGULAR, boldItalic=BOLD)


def text(value: Any) -> str:
    """Escapes user text and switches font for characters that the main font lacks."""
    glyphs = pdfmetrics.getFont(REGULAR).face.charToGlyph
    parts: list[str] = []
    run, run_missing = "", False
    for char in str(value if value is not None else ""):
        missing = ord(char) not in glyphs and not char.isspace()
        if missing != run_missing and run:
            parts.append(_run(run, run_missing))
            run = ""
        run, run_missing = run + char, missing
    if run:
        parts.append(_run(run, run_missing))
    return "".join(parts).replace("\n", "<br/>")


def _run(value: str, missing: bool) -> str:
    return f'<font name="{FALLBACK}">{escape(value)}</font>' if missing else escape(value)


def _style(name: str, **options: Any) -> ParagraphStyle:
    base = {"fontName": REGULAR, "fontSize": 10, "leading": 14.5, "textColor": INK}
    return ParagraphStyle(name, **{**base, **options})


STYLES = {
    "title": _style("title", fontName=BOLD, fontSize=21, leading=25, spaceAfter=4),
    "meta": _style("meta", fontSize=9, leading=13, textColor=MUTED),
    "h2": _style("h2", fontName=BOLD, fontSize=13.5, leading=17, spaceBefore=16, spaceAfter=6, keepWithNext=1),
    "h3": _style("h3", fontName=BOLD, fontSize=10.5, leading=14.5, spaceBefore=4, spaceAfter=2, keepWithNext=1),
    "body": _style("body", spaceAfter=5),
    "small": _style("small", fontSize=8.8, leading=12.4, textColor=MUTED),
    "cell": _style("cell", fontSize=9.4, leading=13),
    "cell_bold": _style("cell_bold", fontName=BOLD, fontSize=9.4, leading=13),
    "bullet": _style("bullet", leftIndent=11, bulletIndent=1, spaceAfter=2.5),
    "outcome": _style("outcome", fontName=BOLD, fontSize=15, leading=19, textColor=TEAL, spaceAfter=4),
    "alert": _style("alert", fontName=BOLD, fontSize=13, leading=17, textColor=RED, spaceAfter=3),
    "right": _style("right", fontSize=9, leading=13, textColor=MUTED, alignment=TA_RIGHT),
}


def para(value: Any, style: str = "body") -> Paragraph:
    return Paragraph(text(value), STYLES[style])


def bullets(items: list[str]) -> list[Paragraph]:
    return [Paragraph(text(item), STYLES["bullet"], bulletText="\u2022") for item in items]


def grid(rows: list[list[Any]], widths: list[float], *, header: bool = False) -> Table:
    table = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (0, -1), 0),
        ("RIGHTPADDING", (-1, 0), (-1, -1), 0),
    ]
    if header:
        style.append(("LINEBELOW", (0, 0), (-1, 0), 1, INK))
    table.setStyle(TableStyle(style))
    return table


def panel(content: list[Flowable], background: colors.Color, edge: colors.Color) -> Table:
    table = Table([[content]], colWidths=[WIDTH])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), background),
                ("BOX", (0, 0), (-1, -1), 0.75, edge),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return table


def _date(value: str) -> str:
    moment = datetime.fromisoformat(value)
    return f"{moment.day} {moment:%B %Y, %H:%M} UTC"


def _photo(data: bytes, max_width: float, max_height: float) -> Image:
    width, height = ImageReader(io.BytesIO(data)).getSize()
    scale = min(max_width / width, max_height / height)
    return Image(io.BytesIO(data), width=width * scale, height=height * scale)


def _facts(rows: list[tuple[str, Any]]) -> Table:
    body = [[para(label, "cell_bold"), para(value, "cell")] for label, value in rows if value not in (None, "")]
    return grid(body, [WIDTH * 0.32, WIDTH * 0.68])


class _Report:
    def __init__(self, title: str, snapshot: dict[str, Any], photos: dict[str, bytes]):
        self.title = title
        self.data = snapshot
        self.photos = photos
        self.story: list[Flowable] = []

    def add(self, *items: Flowable) -> None:
        self.story.extend(items)

    def heading(self, value: str) -> None:
        self.add(para(value, "h2"))

    def build(self) -> list[Flowable]:
        data = self.data
        self.add(para(self.title, "title"))
        self.add(para(f"Diagnostic report, {_date(data['generated_at'])}", "meta"), Spacer(1, 10))
        self._critical_alerts()
        self._recommendation()
        self._owner_and_device()
        self._problem()
        self._photos()
        self._safety()
        self._answers()
        self._faults()
        self._steps()
        self._costs()
        self._impact()
        self._open_points()
        return self.story

    def _alerts(self, severity: str) -> list[dict[str, Any]]:
        return [alert for alert in self.data["alerts"] if alert["severity"] == severity]

    @property
    def _unsafe(self) -> bool:
        return any(not alert["resolved_at"] for alert in self._alerts("critical"))

    def _critical_alerts(self) -> None:
        for alert in self._alerts("critical"):
            content = [
                para(f"Safety warning: {alert['title'][0].lower()}{alert['title'][1:]}", "alert"),
                para(alert["message"]),
                *bullets(alert["actions"]),
            ]
            if alert["resolved_at"]:
                content.append(para(f"Resolved: {alert['resolution']}", "small"))
            self.add(panel(content, RED_WASH, RED), Spacer(1, 8))

    def _safety(self) -> None:
        self.heading("Safety warnings")
        if self._alerts("critical"):
            stopped = self.data["status"] == "safety_stopped"
            effect = "stopped this check" if stopped else "applies to this device"
            self.add(para(f"The safety warning on the first page {effect}."))
        for alert in self._alerts("caution"):
            state = alert["resolution"] if alert["resolved_at"] else alert["message"]
            self.add(*bullets([f"{alert['title']}. {state}"]))
        if not self.data["alerts"]:
            self.add(para("No danger signs were reported during this check."))

    def _recommendation(self) -> None:
        result = self.data["recommendation"]
        content = [para("Final recommendation", "meta"), para(result["headline"], "outcome")]
        content += bullets(result["reasons"])
        content += [Spacer(1, 4), para(self.data["disclaimer"], "small")]
        self.add(panel(content, WASH, LINE))

    def _owner_and_device(self) -> None:
        owner, device = self.data["owner"], self.data["device"]
        age = f"{device['age_years']:g}"
        rows: list[tuple[str, Any]] = [
            ("Owner", owner["name"]),
            ("Device", f"{device['name']} ({device['category_name'].lower()})"),
            ("Age", f"About {age} year{'' if age == '1' else 's'}"),
            ("Condition", CONDITION_LABELS[device["condition"]]),
            ("Warranty", WARRANTY_LABELS[device["warranty_status"]]),
            ("Used for", device["usage_profile_label"]),
            ("Notes", device["usage_notes"]),
        ]
        rows += [
            (item["label"], f"{item['value']} {item['unit']}" if item["unit"] else item["value"])
            for item in device["specifications"]
        ]
        self.heading("Owner and device")
        self.add(_facts(rows))

    def _problem(self) -> None:
        problem = self.data["problem"]
        self.heading("Reported problem")
        self.add(para(f"\u201c{problem['description']}\u201d"))
        if problem["title"]:
            self.add(para(f"Checked as: {problem['title']} ({problem['group']})."))
        method = "a language model" if problem["extraction_method"] == "llm" else "FixIt's rules"
        self.add(para("Extracted symptoms", "h3"), para(f"Read from the description by {method}.", "small"))
        if problem["symptoms"]:
            self.add(
                *bullets([f"{item['label'].rstrip('.')} (\u201c{item['quote']}\u201d)" for item in problem["symptoms"]])
            )
        else:
            self.add(para("No specific symptom was recognised in the description."))

    def _photos(self) -> None:
        self.heading("Photos and visual inspection")
        images = self.data["images"]
        if not images:
            self.add(para("No photos were part of this check."))
            return
        for image in images:
            picture = self.photos.get(image["id"])
            left = _photo(picture, WIDTH * 0.34, 62 * mm) if picture else para("Photo not available", "small")
            table = Table([[left, self._analysis(image)]], colWidths=[WIDTH * 0.38, WIDTH * 0.62])
            table.setStyle(
                TableStyle(
                    [
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (0, -1), 0),
                        ("RIGHTPADDING", (-1, 0), (-1, -1), 0),
                        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                        ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ]
                )
            )
            self.add(table)

    @staticmethod
    def _analysis(image: dict[str, Any]) -> list[Flowable]:
        content: list[Flowable] = [para(image["view_label"], "h3")]
        analysis = image["analysis"]
        if not analysis:
            return [*content, para("This photo was not analysed.", "cell")]
        content.append(para(analysis["summary"], "cell"))
        for finding in analysis["findings"]:
            review = {"confirmed": "you confirmed it", "rejected": "you rejected it"}.get(
                finding["review"], "not confirmed"
            )
            certainty = "clearly visible" if finding["certainty"] == "visible" else "possible"
            content.append(para(f"{finding['label']}: {certainty}, {review}", "cell_bold"))
            content.append(para(finding["evidence"], "cell"))
            content.append(para(f"Uncertainty: {finding['uncertainty']}", "small"))
            if finding["confidence"] is None:
                content.append(para(finding["confidence_note"], "small"))
        source = f" ({analysis['model']})" if analysis["model"] else ""
        content.append(para(" ".join([*analysis["quality_notes"], *analysis["limitations"]]) + source, "small"))
        return content

    def _answers(self) -> None:
        self.heading("Questions and answers")
        if not self.data["answers"]:
            self.add(para("The check stopped before any question was answered."))
            return
        rows = [[para("Question", "cell_bold"), para("Answer", "cell_bold")]]
        for item in self.data["answers"]:
            answer = text(item["answer"])
            if item["source"] in SOURCE_LABELS:
                answer += f'<br/><font size="8.4" color="#52605C">{SOURCE_LABELS[item["source"]]}</font>'
            rows.append([para(item["question"], "cell"), Paragraph(answer, STYLES["cell"])])
        self.add(grid(rows, [WIDTH * 0.56, WIDTH * 0.44], header=True))

    def _faults(self) -> None:
        self.heading("Possible faults and their evidence")
        self.add(para(self.data["summary"]))
        writer = (
            "Written by a language model from the findings below." if self.data["summary_method"] == "llm" else None
        )
        if writer:
            self.add(para(writer, "small"))
        for fault in self.data["faults"]:
            supports = [item["statement"] for item in fault["evidence"] if item["direction"] == "supports"]
            against = [item["statement"] for item in fault["evidence"] if item["direction"] != "supports"]
            block: list[Flowable] = [para(f"{fault['name']}: {STATUS_LABELS[fault['status']].lower()}", "h3")]
            block.append(para(f"For: {' '.join(supports) if supports else 'no evidence.'}", "cell"))
            block.append(para(f"Against: {' '.join(against) if against else 'no evidence.'}", "cell"))
            # Reports from before this field existed list causes only.
            if not fault.get("explains_problem", True):
                block.append(para("Separate damage. It is not a known cause of the reported problem.", "cell"))
            if fault["uncertainties"]:
                block.append(para(" ".join(fault["uncertainties"]), "small"))
            self.add(KeepTogether([*block, Spacer(1, 5)]))

    def _steps(self) -> None:
        self.heading("Recommended next steps")
        if self._unsafe:
            text = "Follow the safety warning on the first page. Do nothing else until a professional has checked it."
            self.add(para(text))
            return
        own = [step["text"] for step in self.data["steps"] if step["who"] == "you"]
        technician = [step["text"] for step in self.data["steps"] if step["who"] == "technician"]
        if own:
            self.add(para("You can do this", "h3"), *bullets(own))
        if technician:
            self.add(para("Leave this to a technician", "h3"), *bullets(technician))

    def _costs(self) -> None:
        self.heading("Repair or replace")
        assessment = self.data["assessment"]
        if not assessment:
            self.add(para("No costs were entered for this check, so there is no comparison."))
            return
        if assessment["repair_options"]:
            self.add(para("Repair options", "h3"))
            options = [
                f"{option['fault']} ({STATUS_LABELS[option['status']].lower()}): {option['repair']}"
                for option in assessment["repair_options"]
            ]
            self.add(*bullets(options))
        rows = [[para("Factor", "cell_bold"), para("Repair", "cell_bold"), para("Replacement", "cell_bold")]]
        rows += [
            [para(row["factor"], "cell_bold"), para(row["repair"], "cell"), para(row["replacement"], "cell")]
            for row in assessment["comparison"]
        ]
        self.add(Spacer(1, 4), grid(rows, [WIDTH * 0.26, WIDTH * 0.37, WIDTH * 0.37], header=True))
        sources = []
        for key, label in (("repair_cost", "Repair cost"), ("replacement_cost", "Replacement cost")):
            if cost := assessment["inputs"].get(key):
                sources.append(f"{label}: {COST_SOURCE_LABELS[cost['source']]}.")
        if sources:
            self.add(Spacer(1, 4), para(" ".join(sources), "small"))
        if assessment["cost_ratio"] is not None:
            self.add(
                Spacer(1, 4),
                para(
                    f"Repair cost ratio: {assessment['cost_ratio']:g}%. This is the repair cost divided by the "
                    "replacement cost. It is one of several factors in the recommendation."
                ),
            )

    def _open_points(self) -> None:
        notes = list(self.data["uncertainties"])
        if self.data["assessment"]:
            notes += self.data["assessment"]["uncertainties"]
        self.heading("What is still uncertain")
        self.add(*(bullets(notes) if notes else [para("Nothing further was noted.")]))
        self.heading("Questions to ask a technician")
        self.add(*bullets(self.data["technician_questions"]))

    def _impact(self) -> None:
        assessment = self.data["assessment"]
        self.heading("E-waste estimate")
        if not assessment or not assessment["potential_waste_avoided_kg"]:
            self.add(
                para(
                    "No saving is estimated, because this report does not recommend a repair. If the device is "
                    "replaced, take it to an e-waste collection point or a take-back scheme."
                )
            )
            return
        self.add(
            para(
                f"If this device is repaired and stays in use, about {assessment['potential_waste_avoided_kg']:g} kg "
                "of electronic waste could be avoided for now. This is potential, not a confirmed saving."
            ),
            para(assessment["waste_basis"], "small"),
        )


def render_pdf(title: str, report_id: str, snapshot: dict[str, Any], photos: dict[str, bytes]) -> bytes:
    _register_fonts()

    def frame(canvas: Any, document: Any) -> None:
        canvas.saveState()
        top = A4[1] - 13 * mm
        canvas.setFont(BOLD, 13)
        canvas.setFillColor(TEAL)
        canvas.drawString(MARGIN, top, "FixIt")
        canvas.setFont(REGULAR, 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(A4[0] - MARGIN, top, f"Report {report_id[:8]}")
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN, top - 4 * mm, A4[0] - MARGIN, top - 4 * mm)
        canvas.drawString(
            MARGIN, 11 * mm, "AI-assisted preliminary assessment. Not a certified technician's diagnosis."
        )
        canvas.drawRightString(A4[0] - MARGIN, 11 * mm, f"Page {document.page}")
        canvas.restoreState()

    buffer = io.BytesIO()
    document = BaseDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=25 * mm,
        bottomMargin=20 * mm,
        title=title,
        author="FixIt",
        subject="AI-assisted preliminary device assessment",
    )
    body = Frame(MARGIN, 20 * mm, WIDTH, A4[1] - 45 * mm, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    document.addPageTemplates([PageTemplate(id="page", frames=[body], onPage=frame)])
    document.build(_Report(title, snapshot, photos).build())
    return buffer.getvalue()
