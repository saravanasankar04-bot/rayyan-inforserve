from apps.core.security import get_client_ip
from .models import AuditLog


def log_audit(
    *,
    actor=None,
    action: str,
    entity_type: str,
    entity_id: str = "",
    summary: str = "",
    changes: dict | None = None,
    request=None,
    severity: str = "info",
    actor_email: str = "",
) -> AuditLog:
    ip = get_client_ip(request) if request else ""
    ua = (request.META.get("HTTP_USER_AGENT", "")[:300] if request else "")
    email = actor_email or (getattr(actor, "email", "") if actor else "system")
    return AuditLog.objects.create(
        actor=actor if (actor and getattr(actor, "is_authenticated", False)) else None,
        actor_email=email,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        summary=summary[:500],
        changes=changes or {},
        ip_address=ip,
        user_agent=ua,
        severity=severity,
    )


def verify_audit_chain() -> dict:
    logs = AuditLog.objects.order_by("sequence").iterator()
    expected_prev = "0" * 64
    checked = 0
    for entry in logs:
        checked += 1
        if entry.prev_hash != expected_prev:
            return {
                "valid": False,
                "checked": checked,
                "broken_at_sequence": entry.sequence,
                "reason": "Previous hash mismatch (chain broken or record removed).",
            }
        recomputed = entry.compute_hash()
        if entry.entry_hash != recomputed:
            return {
                "valid": False,
                "checked": checked,
                "broken_at_sequence": entry.sequence,
                "reason": "Entry hash mismatch (record contents altered).",
            }
        expected_prev = entry.entry_hash
    return {
        "valid": True,
        "checked": checked,
        "broken_at_sequence": None,
        "reason": "All audit records verified intact via SHA-256 hash chain.",
        "latest_hash": expected_prev if checked else None,
    }
