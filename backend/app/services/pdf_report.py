"""Branded NYDRIX AI PDF Report Generator using ReportLab and Matplotlib."""

import io
from datetime import datetime, timezone
from typing import List
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.db.models import (
    Alert,
    AttentionMetric,
    CognitiveMetric,
    DriverProfile,
    EnvironmentalCondition,
    FatigueMetric,
    MonitoringSession,
    Recommendation,
    User,
)


def _render_workload_chart(cog_metrics: List[CognitiveMetric], att_metrics: List[AttentionMetric]) -> io.BytesIO:
    fig, ax = plt.subplots(figsize=(7.2, 2.7), dpi=150)
    fig.patch.set_facecolor("#111111")
    ax.set_facecolor("#171717")

    if cog_metrics:
        xs = list(range(1, len(cog_metrics) + 1))
        ws = [m.workload_score for m in cog_metrics]
        ax.plot(xs, ws, color="#FF6B00", linewidth=2.2, label="Est. Workload (%)")
        ax.fill_between(xs, ws, color="#FF6B00", alpha=0.18)
        if att_metrics and len(att_metrics) == len(cog_metrics):
            att = [a.attention_score for a in att_metrics]
            ax.plot(xs, att, color="#38BDF8", linewidth=1.6, linestyle="--", label="Attention Score (%)")
    else:
        ax.text(0.5, 0.5, "No time-series metrics recorded", color="#A3A3A3", ha="center", va="center")

    ax.set_ylim(0, 105)
    ax.set_title("Cognitive Workload & Attention Trajectory", color="#FFFFFF", fontsize=10, pad=8)
    ax.set_xlabel("Sample Interval", color="#A3A3A3", fontsize=8)
    ax.set_ylabel("Score (%)", color="#A3A3A3", fontsize=8)
    ax.tick_params(colors="#A3A3A3", labelsize=8)
    ax.grid(color="#292929", linestyle="-", linewidth=0.6)
    for spine in ax.spines.values():
        spine.set_color("#292929")
    if cog_metrics:
        ax.legend(facecolor="#111111", edgecolor="#292929", labelcolor="#FFFFFF", fontsize=8)

    buf = io.BytesIO()
    plt.tight_layout()
    plt.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf


def generate_session_pdf_bytes(
    user: User,
    profile: DriverProfile | None,
    session: MonitoringSession,
    cog_metrics: List[CognitiveMetric],
    att_metrics: List[AttentionMetric],
    fat_metrics: List[FatigueMetric],
    env_conditions: List[EnvironmentalCondition],
    alerts: List[Alert],
    recommendations: List[Recommendation],
) -> bytes:
    """Render a complete NYDRIX AI PDF session report and return PDF bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"NYDRIX AI Report - {session.session_code}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "NydrixTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=colors.HexColor("#FF6B00"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "NydrixSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#525252"),
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "NydrixSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#111111"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "NydrixBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#222222"),
    )
    disclaimer_style = ParagraphStyle(
        "NydrixDisclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#7F1D1D"),
        backColor=colors.HexColor("#FEF2F2"),
        borderPadding=8,
    )

    story = []
    story.append(Paragraph("NYDRIX AI — Driver Cognitive Intelligence Report", title_style))
    story.append(
        Paragraph(
            f"Intelligence That Understands the Driver · Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            subtitle_style,
        )
    )

    # Disclaimer up front
    story.append(
        Paragraph(
            "<b>EXPERIMENTAL ESTIMATE DISCLAIMER:</b> All cognitive workload percentages, attention zone distributions, "
            "and fatigue indicators in this report are experimental estimates derived from indirect behavioural and contextual "
            "signals. They are NOT medical diagnoses, objective psychological measurements, or certified vehicle safety assessments.",
            disclaimer_style,
        )
    )
    story.append(Spacer(1, 8))

    # Driver & Session Summary Table
    story.append(Paragraph("1. Driver Profile & Session Overview", section_style))
    origin_label = "SIMULATED / DEMO SAMPLE" if session.is_simulated else "LIVE WEBCAM MONITORING"
    dur_min = round((session.duration_seconds or 0) / 60.0, 1)
    overview_data = [
        ["Driver Name", user.full_name, "Session ID", session.session_code],
        ["Email", user.email, "Data Origin", f"{session.session_type} ({origin_label})"],
        ["Vehicle Type", profile.vehicle_type if profile else "N/A", "Duration", f"{dur_min} minutes"],
        ["Avg Est. Workload", f"{(session.avg_workload or 0):.1f}%", "Peak Est. Workload", f"{(session.peak_workload or 0):.1f}%"],
        ["Avg Attention Score", f"{(session.avg_attention_score or 0):.1f}%", "Total Alerts", str(session.alert_count)],
    ]
    t = Table(overview_data, colWidths=[34 * mm, 56 * mm, 34 * mm, 54 * mm])
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F4F4F5")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F4F4F5")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D4D4D8")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 8))

    # Workload Chart
    story.append(Paragraph("2. Workload & Attention Trajectory", section_style))
    chart_buf = _render_workload_chart(cog_metrics, att_metrics)
    story.append(Image(chart_buf, width=175 * mm, height=65 * mm))
    story.append(Spacer(1, 6))

    # Attention & Fatigue Observations
    story.append(Paragraph("3. Attention & Fatigue Observations", section_style))
    if att_metrics:
        zones = {}
        for m in att_metrics:
            zones[m.attention_zone] = zones.get(m.attention_zone, 0) + 1
        zone_str = ", ".join(f"{k}: {round(v / len(att_metrics) * 100, 1)}%" for k, v in zones.items())
    else:
        zone_str = "No estimated visual attention samples recorded."

    if fat_metrics:
        avg_f = sum(f.fatigue_score for f in fat_metrics) / len(fat_metrics)
        prolonged_cnt = sum(1 for f in fat_metrics if f.prolonged_closure_event)
        fat_str = f"Average fatigue indicator: {avg_f:.1f}% · Prolonged eye-closure events: {prolonged_cnt}."
    else:
        fat_str = "No fatigue indicator samples recorded."

    story.append(Paragraph(f"<b>Estimated Visual Attention Zones:</b> {zone_str}", body_style))
    story.append(Paragraph(f"<b>Fatigue-Related Indicators (Non-Diagnostic):</b> {fat_str}", body_style))

    # Environmental Context
    story.append(Paragraph("4. Environmental Context", section_style))
    if env_conditions:
        ec = env_conditions[-1]
        story.append(
            Paragraph(
                f"Mode: {ec.source_mode} · Traffic: {ec.traffic_status} · Weather: {ec.weather_status} · "
                f"Visibility: {ec.visibility_status} · Road: {ec.road_complexity} · Complexity Score: {ec.complexity_score:.1f}/100.",
                body_style,
            )
        )
    else:
        story.append(Paragraph(session.environmental_summary or "Standard contextual profile.", body_style))

    # Alert History
    story.append(Paragraph("5. Adaptive Safety Alert History", section_style))
    if alerts:
        alert_rows = [["Time (UTC)", "Level", "Category", "Title"]]
        for al in alerts[:12]:
            ts_str = al.created_at.strftime("%H:%M:%S") if al.created_at else "-"
            alert_rows.append([ts_str, al.level, al.category, al.title])
        at = Table(alert_rows, colWidths=[26 * mm, 26 * mm, 30 * mm, 96 * mm])
        at.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#171717")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#FFFFFF")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D4D4D8")),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(at)
    else:
        story.append(Paragraph("No safety alerts were triggered during this session.", body_style))

    # Recommendations
    story.append(Paragraph("6. Personalized Safety Recommendations", section_style))
    if recommendations:
        for rec in recommendations[:6]:
            story.append(Paragraph(f"• <b>{rec.title}:</b> {rec.action_text}", body_style))
    else:
        story.append(
            Paragraph(
                "• Maintain regular rest breaks on drives exceeding 2 hours and recalibrate baseline if lighting changes.",
                body_style,
            )
        )

    doc.build(story)
    return buffer.getvalue()
