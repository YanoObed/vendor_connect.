from django import template

register = template.Library()

@register.filter
def completed_statuses(current_status):
    """
    Returns a list of completed steps before the given status.
    'CANCELLED' is treated as an immediate terminal state (no steps completed).
    """
    steps = ["PENDING", "RECEIVED", "IN_PROGRESS", "DELIVERED"]

    if current_status == "CANCELLED":
        return []  # No steps considered "completed"

    if current_status in steps:
        idx = steps.index(current_status)
        return steps[:idx]

    return []

@register.filter
def labelify(value):
    """Converts something like 'IN_PROGRESS' to 'In progress'."""
    return value.replace('_', ' ').capitalize()

