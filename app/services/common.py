from typing import Any, Mapping

def apply_updates(instance: Any, updates: Mapping[str, Any]) -> bool:
    """Apply the provided field values to a SQLAlchemy model instance,
    only when they differ from current values. Returns True if any field changed.

    Notes:
    - Comparison is shallow and uses Python equality.
    - Callers should pre-clean and normalize types (e.g., enums, dates) before passing.
    """
    changed = False
    for field, value in updates.items():
        if getattr(instance, field) != value:
            setattr(instance, field, value)
            changed = True
    return changed



