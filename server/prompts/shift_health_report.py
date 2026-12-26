from datetime import date
from uuid import UUID


def shift_health_report(date: date, line_id: UUID) -> str:
    """Prepare a shift health report for one line and date."""
    return (
        f"Prepare a shift health report for production line {line_id} on "
        f"{date.isoformat()}. Use factory://layout to identify the line's machines. "
        "Summarize machine health, relevant maintenance and production quality. "
        "Label latest machine readings and all-time production totals separately "
        "from shift-specific evidence. Flag any missing shift data."
    )
