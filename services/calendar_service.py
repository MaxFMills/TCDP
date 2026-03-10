"""ICS calendar file generation for office hours bookings."""

from datetime import datetime, timedelta


def generate_ics(
    title: str,
    date_str: str,
    start_time_str: str,
    end_time_str: str,
    location: str | None = None,
    description: str | None = None,
    organizer_name: str | None = None,
    attendee_name: str | None = None,
) -> str:
    """Generate an .ics (iCalendar) file as a string.

    Args:
        title: Event title
        date_str: Date in YYYY-MM-DD format
        start_time_str: Start time in HH:MM (24h) format
        end_time_str: End time in HH:MM (24h) format
        location: Optional location string
        description: Optional description
        organizer_name: Name of the organizer (chair)
        attendee_name: Name of the attendee (constituent)

    Returns:
        ICS file content as a string
    """
    start_dt = datetime.strptime(f"{date_str} {start_time_str}", "%Y-%m-%d %H:%M")
    end_dt = datetime.strptime(f"{date_str} {end_time_str}", "%Y-%m-%d %H:%M")
    now = datetime.utcnow()

    def _fmt(dt: datetime) -> str:
        return dt.strftime("%Y%m%dT%H%M%S")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//TCDP//Office Hours//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"DTSTART:{_fmt(start_dt)}",
        f"DTEND:{_fmt(end_dt)}",
        f"DTSTAMP:{_fmt(now)}Z",
        f"UID:tcdp-{date_str}-{start_time_str}-{id(title)}@tcdp",
        f"SUMMARY:{title}",
    ]

    if location:
        lines.append(f"LOCATION:{location}")

    desc_parts = []
    if description:
        desc_parts.append(description)
    if organizer_name:
        desc_parts.append(f"With: {organizer_name}")
    if attendee_name:
        desc_parts.append(f"Booked by: {attendee_name}")
    if desc_parts:
        desc_text = "\\n".join(desc_parts)
        lines.append(f"DESCRIPTION:{desc_text}")

    lines.append("STATUS:CONFIRMED")
    lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")

    return "\r\n".join(lines)


def generate_booking_ics(slot, booking, chair) -> str:
    """Generate an ICS file for a specific office hours booking.

    Args:
        slot: OfficeHoursSlot object
        booking: OfficeHoursBooking object
        chair: PrecinctChair object

    Returns:
        ICS file content as a string
    """
    title = f"Office Hours — {chair.full_name} (Precinct {chair.precinct_number or '?'})"

    description = ""
    if booking.topic:
        description = f"Topic: {booking.topic}"

    return generate_ics(
        title=title,
        date_str=slot.date,
        start_time_str=slot.start_time,
        end_time_str=slot.end_time,
        location=slot.location,
        description=description,
        organizer_name=chair.full_name,
        attendee_name=booking.constituent_name,
    )
