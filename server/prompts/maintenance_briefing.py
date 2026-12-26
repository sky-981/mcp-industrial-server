from uuid import UUID


def maintenance_briefing(machine_id: UUID) -> str:
    """Prepare a maintenance briefing for one machine."""
    return (
        f"Prepare a maintenance briefing for machine {machine_id}. "
        f"Read machine://{machine_id}/spec, then check machine status, "
        "maintenance history and plans, spare-parts stock and remaining useful life "
        "where available. Distinguish recorded facts from model estimates. "
        "Summarize recommended checks and flag any unavailable data."
    )
