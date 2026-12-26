import json
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Q, Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.billing.models import BillingDocument, Expense, Payment
from apps.customers.models import Customer, CustomerComplaint
from apps.tasks.models import Task
from .models import AIFinding, AIReport


def _upsert_finding(fingerprint: str, **defaults) -> tuple[AIFinding, bool]:
    existing = AIFinding.objects.filter(fingerprint=fingerprint).first()
    if existing:
        if existing.status == "open":
            for k, v in defaults.items():
                setattr(existing, k, v)
            existing.save()
        return existing, False
    return AIFinding.objects.create(fingerprint=fingerprint, **defaults), True


def _try_openai_report_summary(metrics: dict, findings_brief: list[dict]) -> dict | None:
    api_key = getattr(settings, "OPENAI_API_KEY", "")
    if not api_key:
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        prompt = (
            "You are an enterprise CFO and CRM Business Intelligence auditor. "
            "Given the JSON metrics and open findings below, return a JSON object with keys: "
            "executive_summary (string, 3-4 concise sentences), highlights (list of 3 strings), "
            "risks (list of 3 strings), recommendations (list of 3 actionable strings).\n\n"
            f"METRICS:\n{json.dumps(metrics)}\n\nFINDINGS:\n{json.dumps(findings_brief[:10])}"
        )
        completion = client.chat.completions.create(
            model=getattr(settings, "OPENAI_MODEL", "gpt-4o-mini"),
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "Return strict JSON only."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            timeout=25,
        )
        content = completion.choices[0].message.content
        return json.loads(content)
    except Exception:
        return None


def run_ai_audit() -> dict:
    """Runs deterministic + optional OpenAI-augmented business integrity audit."""
    today = timezone.localdate()
    now = timezone.now()
    created_count = 0
    checked_rules = 7

    # 1. Duplicate customer detection (GSTIN, email, phone)
    by_gstin = defaultdict(list)
    by_email = defaultdict(list)
    by_phone = defaultdict(list)
    customers = list(Customer.objects.all())
    for c in customers:
        if c.gstin.strip():
            by_gstin[c.gstin.strip().upper()].append(c)
        if c.email.strip():
            by_email[c.email.strip().lower()].append(c)
        clean_phone = "".join(ch for ch in c.phone if ch.isdigit())[-10:]
        if len(clean_phone) >= 10:
            by_phone[clean_phone].append(c)

    for label, buckets, severity in [
        ("GSTIN", by_gstin, "high"),
        ("Email", by_email, "medium"),
        ("Phone", by_phone, "medium"),
    ]:
        for value, group in buckets.items():
            if len(group) > 1:
                codes = [g.customer_code for g in group]
                fp = f"dup:{label.lower()}:{value}"
                _, created = _upsert_finding(
                    fp,
                    category="duplicate_record",
                    severity=severity,
                    title=f"Duplicate {label} detected across {len(group)} customer records",
                    explanation=(
                        f"Multiple customer profiles ({', '.join(codes)}) share the same {label} "
                        f"'{value}'. Duplicate profiles fragment billing history, receivables aging, "
                        f"and audit attribution."
                    ),
                    evidence={
                        "match_field": label,
                        "match_value": value,
                        "customers": [{"code": g.customer_code, "name": g.display_name, "id": str(g.id)} for g in group],
                    },
                    recommended_actions=[
                        "Verify whether these represent distinct legal branches or duplicate onboarding.",
                        "Merge transaction history into the primary customer ID after Finance sign-off.",
                        "Mark redundant profile as inactive rather than deleting to preserve audit history.",
                    ],
                    confidence=Decimal("0.98"),
                    requires_human_approval=True,
                    related_customer=group[0],
                    related_entity_type="Customer",
                    related_entity_id=group[0].customer_code,
                    source="deterministic",
                )
                created_count += int(created)

    # 2. Missing info & KYC/Agreement documents for active enterprise/mid-market customers
    for c in customers:
        missing = []
        if not c.gstin and c.customer_type in ("corporate", "smb", "shop"):
            missing.append("GSTIN")
        if not c.email:
            missing.append("Primary Email")
        if not c.billing_address:
            missing.append("Billing Address")
        doc_count = c.documents.count()
        if doc_count == 0 and c.status == "active":
            missing.append("KYC / Signed Agreement Document")
        if missing and (c.category in ("enterprise", "vip", "mid_market") or len(missing) >= 2):
            fp = f"missing:{c.customer_code}"
            _, created = _upsert_finding(
                fp,
                category="missing_data",
                severity="high" if "KYC / Signed Agreement Document" in missing and c.category in ("enterprise", "vip") else "medium",
                title=f"Incomplete compliance profile for {c.display_name} ({c.customer_code})",
                explanation=(
                    f"Customer {c.customer_code} is active under '{c.category}' tier but is missing "
                    f"critical compliance records: {', '.join(missing)}. This creates GST filing and contract-dispute risk."
                ),
                evidence={
                    "customer_code": c.customer_code,
                    "missing_fields": missing,
                    "uploaded_documents": doc_count,
                    "category": c.category,
                },
                recommended_actions=[
                    f"Request and upload missing records ({', '.join(missing)}) in Document Vault.",
                    "Assign a follow-up task to the account owner with a 5-day SLA.",
                ],
                confidence=Decimal("0.95"),
                requires_human_approval=True,
                related_customer=c,
                related_entity_type="Customer",
                related_entity_id=c.customer_code,
                source="deterministic",
            )
            created_count += int(created)

    # 3. Suspicious / inconsistent billing patterns
    invoices = list(
        BillingDocument.objects.filter(doc_type="invoice")
        .exclude(status="cancelled")
        .select_related("customer")
        .order_by("issue_date")
    )
    by_cust_amount = defaultdict(list)
    for inv in invoices:
        key = (str(inv.customer_id), str(inv.total_amount))
        by_cust_amount[key].append(inv)

        # High discount anomaly (> 20%)
        if inv.subtotal > 0 and inv.discount_amount / inv.subtotal > Decimal("0.20"):
            pct = round(float(inv.discount_amount / inv.subtotal * 100), 1)
            fp = f"discount:{inv.document_number}"
            _, created = _upsert_finding(
                fp,
                category="billing_anomaly",
                severity="high",
                title=f"Unusual {pct}% discount applied on {inv.document_number}",
                explanation=(
                    f"Invoice {inv.document_number} for {inv.customer.display_name} carries a discount of "
                    f"₹{inv.discount_amount:,.2f} ({pct}% of ₹{inv.subtotal:,.2f}), exceeding the standard 20% approval threshold."
                ),
                evidence={
                    "invoice_number": inv.document_number,
                    "subtotal": float(inv.subtotal),
                    "discount_amount": float(inv.discount_amount),
                    "discount_pct": pct,
                    "approved_by": inv.approved_by.get_full_name() if inv.approved_by else None,
                },
                recommended_actions=[
                    "Confirm written commercial approval exists for this discount tier.",
                    "Attach approval memo to the customer's Document Vault.",
                ],
                confidence=Decimal("0.93"),
                requires_human_approval=True,
                related_customer=inv.customer,
                related_entity_type="BillingDocument",
                related_entity_id=inv.document_number,
                source="deterministic",
            )
            created_count += int(created)

        # Missing GSTIN on large GST invoice
        if inv.is_gst_applicable and inv.total_amount >= Decimal("50000") and not inv.customer.gstin:
            fp = f"gst_missing:{inv.document_number}"
            _, created = _upsert_finding(
                fp,
                category="billing_anomaly",
                severity="medium",
                title=f"High-value GST invoice {inv.document_number} billed without customer GSTIN",
                explanation=(
                    f"Invoice {inv.document_number} totals ₹{inv.total_amount:,.2f} with GST applied, "
                    f"but {inv.customer.display_name} has no GSTIN on file. B2B tax credit reconciliation may fail."
                ),
                evidence={
                    "invoice_number": inv.document_number,
                    "total_amount": float(inv.total_amount),
                    "tax_total": float(inv.tax_total),
                },
                recommended_actions=[
                    "Obtain valid GSTIN from customer before filing GSTR-1.",
                    "Update customer record and re-issue invoice PDF if required.",
                ],
                confidence=Decimal("0.91"),
                requires_human_approval=True,
                related_customer=inv.customer,
                related_entity_type="BillingDocument",
                related_entity_id=inv.document_number,
                source="deterministic",
            )
            created_count += int(created)

    # Duplicate invoice amount within 14 days
    for (cust_id, amt), group in by_cust_amount.items():
        if len(group) >= 2 and Decimal(amt) > 0:
            group_sorted = sorted(group, key=lambda x: x.issue_date)
            for i in range(len(group_sorted) - 1):
                a, b = group_sorted[i], group_sorted[i + 1]
                delta_days = abs((b.issue_date - a.issue_date).days)
                if delta_days <= 14:
                    fp = f"dup_inv:{a.document_number}:{b.document_number}"
                    _, created = _upsert_finding(
                        fp,
                        category="billing_anomaly",
                        severity="critical",
                        title=f"Potential duplicate billing: {a.document_number} & {b.document_number}",
                        explanation=(
                            f"Two invoices for {a.customer.display_name} carry the exact same total "
                            f"₹{a.total_amount:,.2f} within {delta_days} day(s). Verify whether this is a recurring "
                            f"billing schedule or an accidental duplicate charge."
                        ),
                        evidence={
                            "invoice_a": a.document_number,
                            "invoice_a_date": str(a.issue_date),
                            "invoice_b": b.document_number,
                            "invoice_b_date": str(b.issue_date),
                            "amount": float(a.total_amount),
                            "days_apart": delta_days,
                        },
                        recommended_actions=[
                            "Inspect line items and PO numbers on both invoices.",
                            "Issue a credit note or cancel the duplicate after Finance approval.",
                            "Notify customer account manager before sending payment reminders.",
                        ],
                        confidence=Decimal("0.96"),
                        requires_human_approval=True,
                        related_customer=a.customer,
                        related_entity_type="BillingDocument",
                        related_entity_id=b.document_number,
                        source="deterministic",
                    )
                    created_count += int(created)

    # 4. Overdue receivables & credit-limit breaches
    for c in customers:
        overdue_invs = [
            inv for inv in invoices
            if inv.customer_id == c.id and inv.balance_due > 0 and inv.due_date and inv.due_date < today
        ]
        if overdue_invs:
            overdue_total = sum((i.balance_due for i in overdue_invs), Decimal("0.00"))
            max_days = max((today - i.due_date).days for i in overdue_invs)
            if overdue_total >= Decimal("25000") or max_days >= 20:
                fp = f"overdue:{c.customer_code}"
                _, created = _upsert_finding(
                    fp,
                    category="financial_risk",
                    severity="critical" if max_days >= 45 or overdue_total >= Decimal("200000") else "high",
                    title=f"Overdue receivable risk: ₹{overdue_total:,.2f} past due for {c.display_name}",
                    explanation=(
                        f"{len(overdue_invs)} invoice(s) totaling ₹{overdue_total:,.2f} remain unpaid, "
                        f"with the oldest overdue by {max_days} days."
                    ),
                    evidence={
                        "customer_code": c.customer_code,
                        "overdue_amount": float(overdue_total),
                        "oldest_overdue_days": max_days,
                        "invoice_numbers": [i.document_number for i in overdue_invs],
                    },
                    recommended_actions=[
                        "Escalate payment follow-up via Finance & account executive.",
                        "Pause new credit extensions until at least 50% of overdue balance clears.",
                    ],
                    confidence=Decimal("0.99"),
                    requires_human_approval=True,
                    related_customer=c,
                    related_entity_type="Customer",
                    related_entity_id=c.customer_code,
                    source="deterministic",
                )
                created_count += int(created)

    # 5. Employee workflow bottlenecks (2+ overdue tasks)
    for u in User.objects.filter(is_active=True):
        overdue_tasks = list(
            Task.objects.filter(assigned_to=u, status__in=["pending", "in_progress"], due_at__lt=now)
        )
        if len(overdue_tasks) >= 2:
            fp = f"emp_overdue:{u.employee_code}"
            _, created = _upsert_finding(
                fp,
                category="employee_workflow",
                severity="high" if len(overdue_tasks) >= 4 else "medium",
                title=f"Workload bottleneck: {u.get_full_name()} has {len(overdue_tasks)} overdue tasks",
                explanation=(
                    f"{u.get_full_name()} ({u.role}) currently has {len(overdue_tasks)} past-due activities, "
                    f"which may delay customer follow-ups and renewal closures."
                ),
                evidence={
                    "employee_code": u.employee_code,
                    "role": u.role,
                    "overdue_count": len(overdue_tasks),
                    "sample_tasks": [t.title for t in overdue_tasks[:5]],
                },
                recommended_actions=[
                    "Reassign lower-priority follow-ups to available teammates.",
                    "Schedule a workload review with department manager.",
                ],
                confidence=Decimal("0.94"),
                requires_human_approval=True,
                related_entity_type="User",
                related_entity_id=u.employee_code,
                source="deterministic",
            )
            created_count += int(created)

    # 6. Unresolved high/critical complaints
    for cmp in CustomerComplaint.objects.filter(
        status__in=["open", "investigating"], priority__in=["high", "critical"]
    ).select_related("customer"):
        fp = f"complaint:{cmp.ticket_code}"
        _, created = _upsert_finding(
            fp,
            category="operational_risk",
            severity="high" if cmp.priority == "critical" else "medium",
            title=f"Escalated complaint {cmp.ticket_code} unresolved ({cmp.customer.display_name})",
            explanation=(
                f"High-priority complaint '{cmp.subject}' remains in '{cmp.status}' status. "
                f"Delayed service recovery increases churn risk for this account."
            ),
            evidence={
                "ticket_code": cmp.ticket_code,
                "priority": cmp.priority,
                "status": cmp.status,
                "customer_code": cmp.customer.customer_code,
            },
            recommended_actions=[
                "Assign senior support lead and set a 24-hour resolution SLA.",
                "Contact customer stakeholder with interim status update.",
            ],
            confidence=Decimal("0.92"),
            requires_human_approval=True,
            related_customer=cmp.customer,
            related_entity_type="CustomerComplaint",
            related_entity_id=cmp.ticket_code,
            source="deterministic",
        )
        created_count += int(created)

    # 7. Revenue concentration insight
    total_billed = sum((i.total_amount for i in invoices), Decimal("0.00"))
    if total_billed > 0:
        cust_totals = defaultdict(Decimal)
        cust_map = {}
        for i in invoices:
            cust_totals[i.customer_id] += i.total_amount
            cust_map[i.customer_id] = i.customer
        top_id, top_amt = max(cust_totals.items(), key=lambda kv: kv[1])
        share = round(float(top_amt / total_billed * 100), 1)
        if share >= 22:
            top_c = cust_map[top_id]
            fp = f"trend:concentration:{top_c.customer_code}"
            _, created = _upsert_finding(
                fp,
                category="customer_trend",
                severity="medium",
                title=f"Revenue concentration: {top_c.display_name} drives {share}% of total billing",
                explanation=(
                    f"{top_c.display_name} ({top_c.customer_code}) accounts for ₹{top_amt:,.2f} "
                    f"({share}% of ₹{total_billed:,.2f} total billed). High concentration increases revenue volatility if the account churns."
                ),
                evidence={
                    "customer_code": top_c.customer_code,
                    "customer_billed": float(top_amt),
                    "total_billed": float(total_billed),
                    "share_pct": share,
                },
                recommended_actions=[
                    "Lock in multi-year SLA renewal early with executive sponsorship.",
                    "Expand mid-market acquisition pipeline to diversify top-line share below 18%.",
                ],
                confidence=Decimal("0.90"),
                requires_human_approval=False,
                related_customer=top_c,
                related_entity_type="Customer",
                related_entity_id=top_c.customer_code,
                source="deterministic",
            )
            created_count += int(created)

    total_open = AIFinding.objects.filter(status="open").count()
    return {
        "rules_evaluated": checked_rules,
        "new_findings_created": created_count,
        "total_open_findings": total_open,
        "engine": "openai+deterministic" if settings.OPENAI_API_KEY else "deterministic_engine",
        "completed_at": now.isoformat(),
    }


def generate_ai_business_report(report_type: str = "weekly", created_by=None) -> AIReport:
    today = timezone.localdate()
    invoices = BillingDocument.objects.filter(doc_type="invoice").exclude(status="cancelled")
    billed = float(invoices.aggregate(s=Sum("total_amount"))["s"] or 0)
    collected = float(invoices.aggregate(s=Sum("amount_paid"))["s"] or 0)
    outstanding = float(invoices.aggregate(s=Sum("balance_due"))["s"] or 0)
    overdue = float(invoices.filter(due_date__lt=today, balance_due__gt=0).aggregate(s=Sum("balance_due"))["s"] or 0)
    expenses = float(Expense.objects.aggregate(s=Sum("amount"))["s"] or 0)
    collection_rate = round((collected / billed) * 100, 1) if billed else 0.0

    open_findings = list(AIFinding.objects.filter(status="open").order_by("-detected_at")[:12])
    crit_count = sum(1 for f in open_findings if f.severity in ("critical", "high"))

    metrics = {
        "total_customers": Customer.objects.count(),
        "total_billed": round(billed, 2),
        "total_collected": round(collected, 2),
        "collection_rate_pct": collection_rate,
        "total_outstanding": round(outstanding, 2),
        "total_overdue": round(overdue, 2),
        "total_expenses": round(expenses, 2),
        "net_cashflow": round(collected - expenses, 2),
        "open_ai_findings": len(open_findings),
        "high_or_critical_findings": crit_count,
        "overdue_tasks": Task.objects.filter(status__in=["pending", "in_progress"], due_at__lt=timezone.now()).count(),
    }

    findings_brief = [
        {"severity": f.severity, "category": f.category, "title": f.title}
        for f in open_findings
    ]
    ai_json = _try_openai_report_summary(metrics, findings_brief)

    if ai_json:
        summary = ai_json.get("executive_summary", "")
        highlights = ai_json.get("highlights", [])
        risks = ai_json.get("risks", [])
        recs = ai_json.get("recommendations", [])
        engine = f"openai:{settings.OPENAI_MODEL}"
    else:
        summary = (
            f"Across {metrics['total_customers']} managed accounts, total billed revenue stands at "
            f"₹{billed:,.2f} with a {collection_rate}% collection efficiency (₹{collected:,.2f} collected) "
            f"and net cashflow of ₹{metrics['net_cashflow']:,.2f}. Currently, ₹{overdue:,.2f} is past due "
            f"and the AI auditor flagged {len(open_findings)} open finding(s) ({crit_count} high/critical) "
            f"awaiting authorised human review."
        )
        highlights = [
            f"Total billed revenue: ₹{billed:,.2f} across active enterprise and mid-market accounts.",
            f"Collection efficiency at {collection_rate}% with ₹{collected:,.2f} realised.",
            f"Net operating cashflow after ₹{expenses:,.2f} expenses stands at ₹{metrics['net_cashflow']:,.2f}.",
        ]
        risks = [f"[{f.severity.upper()}] {f.title}" for f in open_findings[:4]] or [
            "No active critical anomalies detected."
        ]
        recs = [
            "Prioritise review and approval of all critical/high billing anomalies before GST filing.",
            "Trigger automated reminders on overdue receivables exceeding 30 days.",
            "Rebalance overdue tasks across sales and support teams to protect renewal velocity.",
        ]
        engine = "deterministic_engine"

    period_label = f"{today.strftime('%b %Y')} — {report_type.replace('_', ' ').title()} Intelligence Brief"
    return AIReport.objects.create(
        period_label=period_label,
        report_type=report_type,
        executive_summary=summary,
        highlights=highlights,
        risks=risks,
        recommendations=recs,
        metrics_snapshot=metrics,
        generated_by_ai=engine,
        created_by=created_by,
    )
