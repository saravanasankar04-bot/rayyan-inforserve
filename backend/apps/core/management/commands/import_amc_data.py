import re
from datetime import date, datetime, time
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import connection
from django.utils import timezone

from apps.accounts.models import ActiveSession, Department, SecurityEvent, User
from apps.ai_intel.engine import generate_ai_business_report, run_ai_audit
from apps.ai_intel.models import AIFinding, AIReport
from apps.audit.models import AuditLog, BackupRecord
from apps.audit.services import log_audit
from apps.billing.models import BillingDocument, BillingLineItem, Expense, Payment
from apps.customers.models import Customer, CustomerComplaint, CustomerContact, CustomerInteraction
from apps.documents.models import Document, DocumentVersion
from apps.tasks.models import Task

from .amc_data import HOLD_AMC_ROWS, NO_NEED_AMC_ROWS, WITH_GST_ROWS, WITHOUT_GST_ROWS

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "febuary": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8, "auguest": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def parse_excel_date(raw: str) -> date | None:
    s = (raw or "").strip().lstrip(":").strip()
    if not s:
        return None
    s = re.sub(r"\s*-\s*", "-", s)
    s = re.sub(r"-+", "-", s)
    parts = re.split(r"[/.\-\s]+", s)
    parts = [p for p in parts if p]
    if len(parts) != 3:
        return None
    a, b, c = parts
    # Normalize 2-digit year
    if len(c) == 2 and c.isdigit():
        c = "20" + c
    if not c.isdigit():
        return None
    year = int(c)
    try:
        if b.lower() in MONTH_MAP:
            month = MONTH_MAP[b.lower()]
            day = int(a)
            return date(year, month, day)
        if a.isdigit() and b.isdigit():
            ai, bi = int(a), int(b)
            # Handle MM/DD/YYYY when second number > 12
            if bi > 12 and ai <= 12:
                return date(year, ai, bi)
            return date(year, bi, ai)
    except ValueError:
        return None
    return None


def normalize_name(name: str) -> str:
    n = re.sub(r"\s+", " ", (name or "").strip().lower())
    n = re.sub(r"[^a-z0-9]", "", n)
    return n


def split_phones(raw: str) -> tuple[str, str]:
    text = (raw or "").strip()
    if not text:
        return "", ""
    tokens = [t.strip() for t in re.split(r"[/,;]+", text) if t.strip()]
    cleaned = []
    for t in tokens:
        digits = re.sub(r"\D", "", t)
        if len(digits) >= 7:
            cleaned.append(t)
    if not cleaned:
        return text[:30], ""
    primary = cleaned[0][:30]
    alt = " / ".join(cleaned[1:])[:30] if len(cleaned) > 1 else ""
    return primary, alt


def parse_system_and_rate(raw: str) -> tuple[Decimal, Decimal]:
    """Best-effort extraction of (qty, annual_rate_per_system) from freeform Excel text."""
    s = (raw or "").strip()
    if not s:
        return Decimal("1"), Decimal("0")

    # Skip complex mixed-inventory strings that don't have a single unit AMC rate
    low = s.lower()
    if any(k in low for k in ["printer", "bio metric", "cctv", "surface pro", "access controller"]):
        return Decimal("1"), Decimal("0")

    # Look for a rate between 1000 and 10000
    rate_match = re.search(r"\b([1-9]\d{3})\b", s)
    if not rate_match:
        return Decimal("1"), Decimal("0")
    rate = Decimal(rate_match.group(1))

    # Avoid mistaking a year (2023..2027) for a rate
    if Decimal("2018") <= rate <= Decimal("2030") and "rs" not in low:
        return Decimal("1"), Decimal("0")

    # Special pattern: "1 desktop 2500 + LAPTOP 3000+ 2 NOS"
    if "desktop" in low and "laptop" in low and "3000" in low:
        return Decimal("1"), Decimal("0")

    # Quantity usually precedes the rate (first small integer 1..99)
    before = s[: rate_match.start()]
    qty_match = re.search(r"\b([1-9]\d?)\b", before)
    qty = Decimal(qty_match.group(1)) if qty_match else Decimal("1")
    return qty, rate


def infer_category(name: str, qty: Decimal) -> str:
    low = name.lower()
    if any(k in low for k in ["pvt", "ltd", "limited", "corporation", "hospital", "college"]) or qty >= 8:
        return "enterprise"
    if qty >= 3 or any(k in low for k in ["co.", "associates", "enterprises", "logistics", "logistic", "agencies", "clinic", "securities", "forex", "builders"]):
        return "mid_market"
    return "smb"


def clear_all_data():
    """Remove all dummy CRM/billing/audit records and keep only the clean admin account."""
    Payment.objects.all().delete()
    BillingLineItem.objects.all().delete()
    BillingDocument.objects.all().delete()
    Expense.objects.all().delete()
    DocumentVersion.objects.all().delete()
    Document.objects.all().delete()
    CustomerInteraction.objects.all().delete()
    CustomerComplaint.objects.all().delete()
    CustomerContact.objects.all().delete()
    Task.objects.all().delete()
    AIFinding.objects.all().delete()
    AIReport.objects.all().delete()
    SecurityEvent.objects.all().delete()
    ActiveSession.objects.all().delete()
    BackupRecord.objects.all().delete()
    Customer.objects.all().delete()

    # Clear immutable AuditLog rows safely during explicit full reset
    with connection.cursor() as cursor:
        cursor.execute(f"DELETE FROM {AuditLog._meta.db_table}")

    # Remove seeded dummy employees; keep/create clean primary admin login
    dummy_emails = [
        "priya@rayyaninforserve.com",
        "arjun@rayyaninforserve.com",
        "kavya@rayyaninforserve.com",
        "vikram@rayyaninforserve.com",
        "rohan@rayyaninforserve.com",
        "meera@rayyaninforserve.com",
    ]
    User.objects.filter(email__in=dummy_emails).delete()


class Command(BaseCommand):
    help = "Clear dummy data and import the real Rayyaan Infoserve AMC Excel workbook."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete all existing CRM/billing/dummy data before importing.",
        )

    def handle(self, *args, **options):
        if options["reset"]:
            self.stdout.write("Clearing all dummy data...")
            clear_all_data()

        # Ensure clean departments exist
        exec_dept, _ = Department.objects.get_or_create(
            code="EXEC", defaults={"name": "Executive & Admin", "description": "Leadership & governance"}
        )
        Department.objects.get_or_create(code="SVC", defaults={"name": "Service & AMC", "description": "Laptop, system & AMC delivery"})
        Department.objects.get_or_create(code="FIN", defaults={"name": "Finance & Billing", "description": "GST & Non-GST billing"})
        Department.objects.get_or_create(code="SEC", defaults={"name": "CCTV & Biometrics", "description": "Security installations"})

        admin = User.objects.filter(email="admin@rayyaninforserve.com").first()
        if not admin:
            admin = User.objects.create_superuser(
                email="admin@rayyaninforserve.com",
                password="Admin@12345",
                first_name="Rayyaan",
                last_name="Admin",
                job_title="Administrator",
                department=exec_dept,
            )

        status_priority = {"active": 3, "at_risk": 2, "inactive": 1, "churned": 0, "lead": 1}
        customer_cache: dict[str, Customer] = {
            normalize_name(c.display_name): c for c in Customer.objects.all()
        }

        def get_or_upsert_customer(name, address, contact, area, status, tag, raw_line, qty=Decimal("1")):
            clean_name = re.sub(r"\s+", " ", name.strip())
            key = normalize_name(clean_name)
            phone, alt_phone = split_phones(contact)
            low_name = clean_name.lower()
            is_shop = any(
                w in low_name
                for w in ["show room", "motors", "jewellery", "medicals", "traders", "batteries", "clinic", "store", "shop", "woods", "textiles", "granites", "hotel"]
            )
            is_corp = any(
                w in low_name
                for w in ["pvt", "ltd", "limited", "corporation", "software", "securities", "forex", "logistics", "logistic", "builders", "college", "trust", "roofing", "engineering", "engg"]
            )
            is_smb = any(
                w in low_name
                for w in ["co", "enterprises", "agencies", "works", "services", "service", "associates", "ware housing", "publisher", "networking", "exim", "impex", "group", "firm"]
            )
            if is_corp:
                cust_type = "corporate"
                is_company = True
            elif is_shop:
                cust_type = "shop"
                is_company = True
            elif is_smb:
                cust_type = "smb"
                is_company = True
            else:
                cust_type = "home"
                is_company = False
            c = customer_cache.get(key)
            if not c:
                c = Customer.objects.create(
                    customer_type=cust_type,
                    service_type="amc",
                    display_name=clean_name,
                    company_name=clean_name if is_company else "",
                    phone=phone,
                    alternate_phone=alt_phone,
                    billing_address=(address or "").strip(),
                    city="Chennai",
                    state="Tamil Nadu",
                    state_code="33",
                    country="India",
                    status=status,
                    category=infer_category(clean_name, qty),
                    industry="AMC Client",
                    source="Excel AMC Import",
                    tags=[t for t in ["AMC", tag, area.strip().title() if area.strip() else ""] if t],
                    requirements=raw_line,
                    notes=f"Contact raw: {contact}" if contact else "",
                    assigned_to=admin,
                    created_by=admin,
                    updated_by=admin,
                )
                customer_cache[key] = c
                if phone:
                    CustomerContact.objects.create(
                        customer=c,
                        name=clean_name,
                        designation="Primary Contact",
                        phone=phone,
                        is_primary=True,
                        created_by=admin,
                    )
            else:
                changed = False
                if status_priority.get(status, 0) > status_priority.get(c.status, 0):
                    c.status = status
                    changed = True
                if not c.billing_address and address.strip():
                    c.billing_address = address.strip()
                    changed = True
                if not c.phone and phone:
                    c.phone = phone
                    changed = True
                tags = list(c.tags or [])
                for t in ("AMC", tag, area.strip().title() if area.strip() else ""):
                    if t and t not in tags:
                        tags.append(t)
                        changed = True
                c.tags = tags
                if raw_line and raw_line not in (c.requirements or ""):
                    c.requirements = (c.requirements + "\n" + raw_line).strip()
                    changed = True
                if contact and contact not in (c.notes or ""):
                    c.notes = (c.notes + f"\nContact: {contact}").strip()
                    changed = True
                if changed:
                    c.updated_by = admin
                    c.save()
            return c

        today = timezone.localdate()
        inv_created = 0
        task_created = 0
        hist_created = 0

        def create_amc_records(customer, sheet_label, sno, start_d, end_d, systems_raw, status_raw, extra_note, is_gst):
            nonlocal inv_created, task_created
            qty, rate = parse_system_and_rate(systems_raw)
            is_done = (status_raw or "").strip().lower() in ("done", "renewed sep 26", "renewed")
            note_bits = [
                f"Sheet: {sheet_label}",
                f"S.No: {sno}" if sno else "",
                f"Systems: {systems_raw}" if systems_raw else "",
                f"Status: {status_raw}" if status_raw else "",
                f"Note: {extra_note}" if extra_note else "",
            ]
            notes_text = " | ".join(b for b in note_bits if b)

            # Log full contract history entry on timeline
            occurred_dt = timezone.make_aware(datetime.combine(start_d or today, time(10, 0)))
            CustomerInteraction.objects.create(
                customer=customer,
                employee=admin,
                interaction_type="service",
                subject=f"{'GST' if is_gst else 'Non-GST'} AMC Contract ({sno or '—'})",
                summary=f"{notes_text} | Period: {start_d or '—'} to {end_d or '—'}",
                outcome=status_raw or "Active / Pending Confirmation",
                occurred_at=occurred_dt,
                created_by=admin,
                updated_by=admin,
            )

            # Create BillingDocument invoice when a rate is present
            if rate > 0:
                issue = start_d or today
                due = end_d or issue
                inv_status = "paid" if is_done else ("overdue" if end_d and end_d < today else "sent")
                inv = BillingDocument.objects.create(
                    doc_type="invoice",
                    customer=customer,
                    status="sent" if not is_done else "paid",
                    issue_date=issue,
                    due_date=due,
                    place_of_supply="Tamil Nadu",
                    place_of_supply_code="33",
                    is_gst_applicable=is_gst,
                    notes=notes_text,
                    terms="Annual Maintenance Contract — Chennai service coverage.",
                    created_by=admin,
                    updated_by=admin,
                    approved_by=admin if is_done else None,
                    approved_at=timezone.now() if is_done else None,
                )
                desc = f"AMC Service ({systems_raw.strip()})" if systems_raw.strip() else "Annual Maintenance Contract"
                BillingLineItem.objects.create(
                    document=inv,
                    description=desc[:250],
                    hsn_sac="998713",
                    quantity=qty,
                    unit_price=rate,
                    tax_rate=Decimal("18.00") if is_gst else Decimal("0.00"),
                )
                inv.recalculate_totals(save=True)
                if is_done and inv.total_amount > 0:
                    Payment.objects.create(
                        invoice=inv,
                        customer=customer,
                        amount=inv.total_amount,
                        payment_date=issue,
                        method="bank_transfer",
                        reference_number=f"AMC-{'GST' if is_gst else 'NET'}-{sno or inv_created+1}",
                        notes=f"Marked '{status_raw}' in Excel workbook.",
                        created_by=admin,
                        updated_by=admin,
                    )
                elif inv_status == "overdue":
                    inv.status = "overdue"
                    inv.save(update_fields=["status"])
                inv_created += 1

            # Create AMC renewal task for every contract with an end date
            if end_d:
                due_dt = timezone.make_aware(datetime.combine(end_d, time(10, 0)))
                days_left = (end_d - today).days
                prio = "urgent" if days_left < 0 else ("high" if days_left <= 30 else "medium")
                Task.objects.create(
                    title=f"AMC Renewal: {customer.display_name}" + (f" ({systems_raw[:35]})" if systems_raw else ""),
                    description=notes_text,
                    task_type="renewal",
                    priority=prio,
                    status="pending",
                    customer=customer,
                    assigned_to=admin,
                    due_at=due_dt,
                    reminder_at=due_dt - timezone.timedelta(days=15),
                    created_by=admin,
                    updated_by=admin,
                )
                task_created += 1

        # 1. Sheet: With Gst-new 2065 (43 rows)
        for sno, name, address, contact, area, month, start_raw, end_raw, systems_raw, status_raw, extra_note in WITH_GST_ROWS:
            start_d = parse_excel_date(start_raw)
            end_d = parse_excel_date(end_raw)
            qty, _ = parse_system_and_rate(systems_raw)
            raw_line = f"[With GST #{sno}] {start_raw} → {end_raw} | {systems_raw}" + (f" | {status_raw}" if status_raw else "") + (f" | {extra_note}" if extra_note else "")
            cust = get_or_upsert_customer(name, address, contact, area, "active", "With GST", raw_line, qty)
            create_amc_records(cust, "With Gst-new 2065", sno, start_d, end_d, systems_raw, status_raw, extra_note, is_gst=True)

        # 2. Sheet: With Out Gst-new 1750 (16 rows)
        for sno, name, address, contact, area, month, start_raw, end_raw, systems_raw in WITHOUT_GST_ROWS:
            start_d = parse_excel_date(start_raw)
            end_d = parse_excel_date(end_raw)
            qty, _ = parse_system_and_rate(systems_raw)
            raw_line = f"[Without GST #{sno}] {start_raw} → {end_raw} | {systems_raw}"
            cust = get_or_upsert_customer(name, address, contact, area, "active", "Without GST", raw_line, qty)
            create_amc_records(cust, "With Out Gst-new 1750", sno, start_d, end_d, systems_raw, "", "", is_gst=False)

        # 3. Sheet: Hold amc (2 rows)
        for month, name, address, contact, area, start_raw, end_raw, systems_raw in HOLD_AMC_ROWS:
            start_d = parse_excel_date(start_raw)
            end_d = parse_excel_date(end_raw)
            raw_line = f"[Hold AMC] {start_raw} → {end_raw} | {systems_raw}"
            cust = get_or_upsert_customer(name, address, contact, area, "at_risk", "Hold AMC", raw_line)
            CustomerInteraction.objects.create(
                customer=cust,
                employee=admin,
                interaction_type="note",
                subject="AMC On Hold",
                summary=f"Sheet: Hold amc | Area: {area or '—'} | Period: {start_raw or '—'} to {end_raw or '—'} | Systems: {systems_raw}",
                outcome="On Hold",
                occurred_at=timezone.make_aware(datetime.combine(start_d or today, time(10, 0))),
                created_by=admin,
                updated_by=admin,
            )
            hist_created += 1

        # 4. Sheet: No need AMC (95 rows)
        for sno, month, name, address, contact, area, start_raw, end_raw, systems_raw, status_raw, extra_note in NO_NEED_AMC_ROWS:
            start_d = parse_excel_date(start_raw)
            raw_line = f"[No Need AMC #{sno}] {start_raw} → {end_raw} | {systems_raw}" + (f" | {status_raw}" if status_raw else "")
            cust = get_or_upsert_customer(name, address, contact, area, "inactive", "No Need AMC", raw_line)
            CustomerInteraction.objects.create(
                customer=cust,
                employee=admin,
                interaction_type="note",
                subject=f"Past AMC Record — No Renewal (#{sno or '—'})",
                summary=f"Sheet: No need AMC | Area: {area or '—'} | Period: {start_raw or '—'} to {end_raw or '—'} | Systems: {systems_raw} {extra_note}".strip(),
                outcome=status_raw or "No need AMC",
                occurred_at=timezone.make_aware(datetime.combine(start_d or today, time(10, 0))),
                created_by=admin,
                updated_by=admin,
            )
            hist_created += 1

        # Audit entry + run AI BI engine on real data
        log_audit(
            actor=admin,
            action="database.amc_imported",
            entity_type="System",
            entity_id="excel-amc",
            summary=f"Imported real AMC workbook: {Customer.objects.count()} customers, {inv_created} AMC invoices, {task_created} renewal tasks, {hist_created} historical logs.",
        )
        audit_res = run_ai_audit()
        report = generate_ai_business_report(report_type="on_demand", created_by=admin)

        self.stdout.write(
            self.style.SUCCESS(
                f"Real AMC import complete!\n"
                f"  Users: {User.objects.count()} (admin@rayyaninforserve.com / Admin@12345)\n"
                f"  Unique Customers: {Customer.objects.count()} "
                f"(active={Customer.objects.filter(status='active').count()}, "
                f"at_risk={Customer.objects.filter(status='at_risk').count()}, "
                f"inactive={Customer.objects.filter(status='inactive').count()})\n"
                f"  AMC Invoices: {inv_created} | Renewal Tasks: {task_created} | Hold/Past Logs: {hist_created}\n"
                f"  AI Findings on real data: {audit_res['total_open_findings']} | Report: '{report.period_label}'"
            )
        )
