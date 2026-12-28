import html
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import httpx

from backend.core.config import settings


def format_itinerary_html(itinerary: dict) -> str:
    destination = html.escape(str(itinerary.get("destination", "")))
    duration_days = html.escape(str(itinerary.get("duration_days", "")))
    travelers = html.escape(str(itinerary.get("number_of_travelers", "")))
    overview = html.escape(str(itinerary.get("overview", "")))

    costs = itinerary.get("cost_breakdown", {})
    cost_rows = "".join(
        f"<li><strong>{html.escape(k.replace('_', ' ').title())}:</strong> INR {html.escape(str(v))}</li>"
        for k, v in costs.items()
    )

    day_blocks = []
    for day in itinerary.get("days", []):
        activities_html = "".join(
            f"<li><strong>{html.escape(str(act.get('name', '')))}</strong> "
            f"(INR {html.escape(str(act.get('estimated_cost_inr', 0)))}): "
            f"{html.escape(str(act.get('description', '')))}</li>"
            for act in day.get("activities", [])
        )
        day_blocks.append(
            f"<h3>Day {html.escape(str(day.get('day_number', '')))}: "
            f"{html.escape(str(day.get('theme', '')))} "
            f"(Est. INR {html.escape(str(day.get('estimated_day_cost_inr', 0)))})</h3>"
            f"<ul>{activities_html}</ul>"
        )

    tips_html = "".join(
        f"<li>{html.escape(str(tip))}</li>"
        for tip in itinerary.get("practical_tips", [])
    )
    assumptions_html = "".join(
        f"<li>{html.escape(str(item))}</li>"
        for item in itinerary.get("assumptions", [])
    )

    return (
        f"<h1>TripWise Itinerary: {destination}</h1>"
        f"<p><strong>Duration:</strong> {duration_days} days | "
        f"<strong>Travelers:</strong> {travelers}</p>"
        f"<p>{overview}</p>"
        f"<h2>Cost Breakdown</h2><ul>{cost_rows}</ul>"
        f"<h2>Daily Plan</h2>{''.join(day_blocks)}"
        f"<h2>Practical Tips</h2><ul>{tips_html}</ul>"
        f"<h2>Assumptions</h2><ul>{assumptions_html}</ul>"
    )


def send_itinerary_email(to_email: str, itinerary: dict) -> dict:
    destination = str(itinerary.get("destination", "Your Trip"))
    subject = f"Your TripWise Itinerary for {destination}"
    html_body = format_itinerary_html(itinerary)

    if settings.SMTP_EMAIL and settings.SMTP_APP_PASSWORD:
        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = f"TripWise <{settings.SMTP_EMAIL}>"
        message["To"] = to_email
        message.attach(MIMEText(html_body, "html", "utf-8"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as server:
            server.login(settings.SMTP_EMAIL, settings.SMTP_APP_PASSWORD)
            server.sendmail(settings.SMTP_EMAIL, [to_email], message.as_string())

        return {"provider": "smtp", "id": None}

    if not settings.RESEND_API_KEY:
        raise ValueError("No email provider is configured")

    payload = {
        "from": settings.RESEND_FROM_EMAIL,
        "to": [to_email],
        "subject": subject,
        "html": html_body,
    }

    response = httpx.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=15.0,
    )
    response.raise_for_status()
    data = response.json()
    return {"provider": "resend", "id": data.get("id")}
