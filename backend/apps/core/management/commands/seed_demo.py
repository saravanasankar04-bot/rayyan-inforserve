from datetime import timedelta
from decimal import Decimal
import hashlib

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import Department, SecurityEvent, User
from apps.ai_intel.engine import generate_ai_business_report, run_ai_audit
from apps.audit.models import AuditLog, BackupRecord
from apps.audit.services import log_audit
from apps.billing.models import BillingDocument, BillingLineItem, Expense, Payment
from apps.customers.models import Customer, CustomerComplaint, CustomerContact, CustomerInteraction
from apps.documents.models import Document, DocumentVersion
from apps.tasks.models import Task


class Command(BaseCommand):
    help = "Seed realistic enterprise demo data for Rayyan Inforserve."

    def handle(self, *args, **options):
        if User.objects.filter(email="admin@rayyaninforserve.com").exists():
            self.stdout.write(self.style.WARNING("Demo data already exists. Skipping duplicate seed."))
            return

        today = timezone.localdate()
        now = timezone.now()

        # 1. Departments
        depts = {}
        for code, name, desc in [
            ("EXEC", "Executive & Admin", "Leadership, governance and compliance"),
            ("SALES", "Enterprise Sales", "New business acquisition & account management"),
            ("FIN", "Finance & Billing", "GST invoicing, collections and treasury"),
            ("SUP", "Customer Support", "Service delivery, SLA and escalation handling"),
            ("AUDIT", "Internal Audit & Risk", "Business integrity, controls and AI auditing"),
        ]:
            depts[code] = Department.objects.create(code=code, name=name, description=desc)

        # 2. Employees across all 6 roles
        admin = User.objects.create_superuser(
            email="admin@rayyaninforserve.com", password="Admin@12345",
            first_name="Rayyan", last_name="Siddiqui", job_title="Managing Director",
            phone="+91 98450 11001", department=depts["EXEC"],
        )
        manager = User.objects.create_user(
            email="priya@rayyaninforserve.com", password="Manager@12345",
            first_name="Priya", last_name="Nair", role="manager", job_title="VP Operations",
            phone="+91 98450 11002", department=depts["EXEC"],
        )
        finance = User.objects.create_user(
            email="arjun@rayyaninforserve.com", password="Finance@12345",
            first_name="Arjun", last_name="Mehta", role="finance", job_title="Senior Finance Officer",
            phone="+91 98450 11003", department=depts["FIN"],
        )
        sales1 = User.objects.create_user(
            email="kavya@rayyaninforserve.com", password="Sales@12345",
            first_name="Kavya", last_name="Reddy", role="sales", job_title="Enterprise Account Executive",
            phone="+91 98450 11004", department=depts["SALES"],
        )
        sales2 = User.objects.create_user(
            email="vikram@rayyaninforserve.com", password="Sales@12345",
            first_name="Vikram", last_name="Desai", role="sales", job_title="Key Account Manager",
            phone="+91 98450 11005", department=depts["SALES"],
        )
        support = User.objects.create_user(
            email="rohan@rayyaninforserve.com", password="Support@12345",
            first_name="Rohan", last_name="Kulkarni", role="support", job_title="Customer Success Lead",
            phone="+91 98450 11006", department=depts["SUP"],
        )
        auditor = User.objects.create_user(
            email="meera@rayyaninforserve.com", password="Auditor@12345",
            first_name="Meera", last_name="Iyer", role="auditor", job_title="Internal Risk Auditor",
            phone="+91 98450 11007", department=depts["AUDIT"],
        )

        # 3. Customers (with intentional subtle anomalies for AI Auditor!)
        customers_spec = [
            dict(display_name="Apex Logistics Pvt Ltd", company_name="Apex Logistics Pvt Ltd", primary_contact_name="Suresh Rao", email="accounts@apexlogistics.in", phone="+91 98440 20101", gstin="29AABCA1234F1Z2", pan="AABCA1234F", city="Bengaluru", state="Karnataka", state_code="29", postal_code="560001", billing_address="12 Residency Road, Shanthala Nagar", category="enterprise", status="active", industry="Logistics", credit_limit=1500000, assigned_to=sales1, days_ago=140),
            dict(display_name="Meridian Healthcare Systems", company_name="Meridian Healthcare Systems LLP", primary_contact_name="Dr. Ananya Sharma", email="finance@meridianhealth.in", phone="+91 98200 30202", gstin="27AABCM5678G1Z9", pan="AABCM5678G", city="Mumbai", state="Maharashtra", state_code="27", postal_code="400051", billing_address="Unit 802, One BKC, Bandra East", category="vip", status="active", industry="Healthcare", credit_limit=2000000, assigned_to=sales1, days_ago=120),
            dict(display_name="Kaveri Textile Exports", company_name="Kaveri Textile Exports", primary_contact_name="Karthik Murugan", email="billing@kaveritextiles.in", phone="+91 98422 40303", gstin="33AABCK9012H1Z4", pan="AABCK9012H", city="Coimbatore", state="Tamil Nadu", state_code="33", postal_code="641018", billing_address="45 Avinashi Road, Peelamedu", category="mid_market", status="active", industry="Manufacturing", credit_limit=800000, assigned_to=sales2, days_ago=105),
            dict(display_name="Deccan Solar Grids", company_name="Deccan Solar Grids Pvt Ltd", primary_contact_name="Nikhil Verma", email="procurement@deccansolar.in", phone="+91 98490 50404", gstin="36AABCD3456J1Z1", pan="AABCD3456J", city="Hyderabad", state="Telangana", state_code="36", postal_code="500081", billing_address="Plot 19, Cyber Towers Road, HITEC City", category="enterprise", status="active", industry="Renewable Energy", credit_limit=1200000, assigned_to=sales1, days_ago=92),
            # Intentional duplicate GSTIN with Apex Logistics!
            dict(display_name="Apex Logistics - South Hub", company_name="Apex Logistics South", primary_contact_name="Deepak Joshi", email="southhub@apexlogistics.in", phone="+91 98440 20109", gstin="29AABCA1234F1Z2", pan="AABCA1234F", city="Mysuru", state="Karnataka", state_code="29", postal_code="570016", billing_address="Industrial Estate, Hebbal", category="mid_market", status="active", industry="Logistics", credit_limit=400000, assigned_to=sales2, days_ago=70),
            # Intentional missing GSTIN & missing documents on enterprise account!
            dict(display_name="NovaCloud Retail India", company_name="NovaCloud Retail India Pvt Ltd", primary_contact_name="Tanvi Kapoor", email="ops@novacloud.in", phone="+91 98110 60505", gstin="", pan="", city="Gurugram", state="Haryana", state_code="06", postal_code="122002", billing_address="DLF Cyber Hub Tower C", category="enterprise", status="active", industry="Retail Tech", credit_limit=900000, assigned_to=sales2, days_ago=58),
            dict(display_name="Sahyadri Agro Foods", company_name="Sahyadri Agro Foods", primary_contact_name="Mahesh Patil", email="accounts@sahyadriagro.in", phone="+91 98230 70606", gstin="27AABCS7890K1Z7", pan="AABCS7890K", city="Pune", state="Maharashtra", state_code="27", postal_code="411004", billing_address="78 Fergusson College Road", category="mid_market", status="at_risk", industry="Food & FMCG", credit_limit=600000, assigned_to=sales2, days_ago=48),
            dict(display_name="BluePeak FinTech Labs", company_name="BluePeak FinTech Labs Pvt Ltd", primary_contact_name="Siddharth Rao", email="finance@bluepeak.io", phone="+91 98800 80707", gstin="29AABCB2233L1Z8", pan="AABCB2233L", city="Bengaluru", state="Karnataka", state_code="29", postal_code="560038", billing_address="100ft Road, Indiranagar", category="mid_market", status="active", industry="FinTech", credit_limit=750000, assigned_to=sales1, days_ago=35),
            dict(display_name="Coastal Marine Engineering", company_name="Coastal Marine Engg", primary_contact_name="Pradeep Shetty", email="info@coastalmarine.in", phone="+91 98455 90808", gstin="29AABCC6677M1Z3", pan="AABCC6677M", city="Mangaluru", state="Karnataka", state_code="29", postal_code="575003", billing_address="Old Port Road, Bunder", category="smb", status="active", industry="Engineering", credit_limit=350000, assigned_to=sales2, days_ago=22),
            dict(display_name="Vanguard Edutech Solutions", company_name="Vanguard Edutech", primary_contact_name="Shruti Menon", email="billing@vanguardedutech.in", phone="+91 98470 10909", gstin="32AABCV4455N1Z6", pan="AABCV4455N", city="Kochi", state="Kerala", state_code="32", postal_code="682030", billing_address="Infopark Phase 2, Kakkanad", category="smb", status="lead", industry="Education", credit_limit=250000, assigned_to=sales1, days_ago=9),
        ]

        created_customers = []
        for spec in customers_spec:
            pan = spec.pop("pan", "")
            days_ago = spec.pop("days_ago")
            c = Customer(created_by=admin, updated_by=admin, **spec)
            if pan:
                c.set_pan(pan)
            c.save()
            Customer.objects.filter(pk=c.pk).update(created_at=now - timedelta(days=days_ago))
            created_customers.append(c)

            CustomerContact.objects.create(
                customer=c, name=c.primary_contact_name, designation="Authorized Signatory",
                email=c.email, phone=c.phone, is_primary=True, created_by=admin,
            )

        c_apex, c_meridian, c_kaveri, c_deccan, c_apex_hub, c_nova, c_sahyadri, c_bluepeak, c_coastal, c_vanguard = created_customers

        # 4. Interactions & Complaints
        for cust, emp, itype, subj, summ, d_ago in [
            (c_apex, sales1, "meeting", "Q4 Enterprise Renewal Discussion", "Reviewed SLA uptime metrics (99.94%) and discussed expanding to 12 warehouse hubs.", 4),
            (c_meridian, sales1, "call", "Annual Compliance & HIPAA Bridge Review", "Confirmed audit documentation timeline and additional seat licenses.", 7),
            (c_kaveri, sales2, "email", "Quotation Follow-up for ERP Module", "Sent revised commercial breakdown with 18% GST schedule.", 10),
            (c_sahyadri, support, "service", "Billing Reconciliation Escalation", "Customer requested breakdown of August invoice line items prior to release.", 3),
            (c_nova, sales2, "whatsapp", "Onboarding Kickoff Sync", "Requested GST certificate and signed MSA before go-live.", 5),
            (c_bluepeak, sales1, "meeting", "API Webhook Integration Workshop", "Completed staging credential handover and test payload review.", 2),
        ]:
            CustomerInteraction.objects.create(
                customer=cust, employee=emp, interaction_type=itype,
                subject=subj, summary=summ, outcome="Next step scheduled",
                occurred_at=now - timedelta(days=d_ago), created_by=emp,
            )

        CustomerComplaint.objects.create(
            customer=c_sahyadri, assigned_to=support,
            subject="Delayed invoice dispute & data sync latency",
            description="Customer reports 15-minute sync lag on branch inventory dashboard and requested credit review.",
            priority="critical", status="investigating", created_by=support,
        )
        CustomerComplaint.objects.create(
            customer=c_kaveri, assigned_to=support,
            subject="Export PDF header formatting feedback",
            description="Requested PO reference field displayed more prominently in tax invoice PDF.",
            priority="medium", status="open", created_by=sales2,
        )

        # 5. Documents with Version History (skip c_nova intentionally so AI flags missing docs)
        def add_doc(cust, title, category, filename, body, days_ago, uploader, versions=1):
            doc = Document.objects.create(
                customer=cust, title=title, category=category,
                document_date=today - timedelta(days=days_ago),
                current_version=versions, notes=f"Verified {category} document for {cust.display_name}.",
                is_confidential=(category in ("agreement", "kyc")),
                created_by=uploader, updated_by=uploader,
            )
            for v in range(1, versions + 1):
                raw = f"{body}\nVersion: {v}\nCustomer: {cust.customer_code}\nIssued: {today - timedelta(days=days_ago)}\n".encode("utf-8")
                chk = hashlib.sha256(raw).hexdigest()
                DocumentVersion.objects.create(
                    document=doc, version_number=v,
                    file=ContentFile(raw, name=f"v{v}_{filename}"),
                    original_filename=f"v{v}_{filename}",
                    content_type="text/plain",
                    file_size=len(raw),
                    sha256_checksum=chk,
                    change_note="Initial upload" if v == 1 else "Updated annexure and countersigned terms",
                    uploaded_by=uploader,
                )

        add_doc(c_apex, "Master Service Agreement 2026", "agreement", "apex_msa_2026.txt", "Master Service Agreement between Rayyan Inforserve and Apex Logistics.", 115, sales1, versions=2)
        add_doc(c_apex, "GST Registration & PAN KYC", "kyc", "apex_kyc.txt", "Verified GSTIN 29AABCA1234F1Z2 and PAN certificate.", 114, finance)
        add_doc(c_meridian, "Enterprise Healthcare DPA", "agreement", "meridian_dpa.txt", "Data Processing Addendum & Confidentiality SLA.", 98, manager, versions=2)
        add_doc(c_kaveri, "Annual Maintenance Proposal", "quotation", "kaveri_amc.txt", "Commercial AMC scope and GST schedule.", 65, sales2)
        add_doc(c_deccan, "Solar SCADA Analytics Contract", "agreement", "deccan_contract.txt", "Signed scope of work for real-time telemetry.", 75, sales1)
        add_doc(c_sahyadri, "KYC Onboarding Pack", "kyc", "sahyadri_kyc.txt", "Company incorporation and GST document.", 45, support)
        add_doc(c_bluepeak, "Security Compliance Attestation", "report", "bluepeak_sec.txt", "Annual security and encryption compliance note.", 28, auditor)
        add_doc(c_coastal, "Signed Order Confirmation", "agreement", "coastal_order.txt", "Purchase order confirmation for CRM rollout.", 19, sales2)

        # 6. Billing Documents (Quotations, GST Invoices, Payments, Expenses)
        def make_invoice(cust, issue_days_ago, due_offset_days, items, discount=0, status="sent", paid_amount=0, pay_method="bank_transfer"):
            issue_d = today - timedelta(days=issue_days_ago)
            due_d = issue_d + timedelta(days=due_offset_days)
            inv = BillingDocument.objects.create(
                doc_type="invoice", customer=cust, status=status,
                issue_date=issue_d, due_date=due_d,
                place_of_supply=cust.state, place_of_supply_code=cust.state_code,
                is_gst_applicable=True, discount_amount=Decimal(str(discount)),
                notes="Thank you for your business with Rayyan Inforserve.",
                created_by=finance, updated_by=finance, approved_by=manager, approved_at=now - timedelta(days=max(issue_days_ago - 1, 0)),
            )
            for desc, hsn, qty, price, tax in items:
                BillingLineItem.objects.create(
                    document=inv, description=desc, hsn_sac=hsn,
                    quantity=Decimal(str(qty)), unit_price=Decimal(str(price)), tax_rate=Decimal(str(tax)),
                )
            inv.recalculate_totals(save=True)
            if paid_amount > 0:
                Payment.objects.create(
                    invoice=inv, customer=cust, amount=Decimal(str(paid_amount)),
                    payment_date=min(today, issue_d + timedelta(days=12)),
                    method=pay_method, reference_number=f"UTR{issue_d.strftime('%Y%m%d')}{inv.document_number[-4:]}",
                    notes="Settled via corporate treasury.", created_by=finance,
                )
            return inv

        inv1 = make_invoice(c_apex, 130, 30, [("Enterprise CRM License (Annual)", "998314", 1, 320000, 18), ("Cloud Onboarding & Data Migration", "998313", 1, 80000, 18)], paid_amount=472000)
        inv2 = make_invoice(c_meridian, 105, 30, [("AI BI Module & Analytics Suite", "998314", 1, 450000, 18), ("Dedicated Compliance Support", "998316", 1, 150000, 18)], paid_amount=708000)
        inv3 = make_invoice(c_kaveri, 85, 30, [("Multi-Branch CRM Rollout", "998314", 1, 210000, 18)], paid_amount=247800)
        inv4 = make_invoice(c_deccan, 68, 30, [("Telemetry Dashboard Customization", "998314", 1, 280000, 18)], paid_amount=150000)
        # Overdue high-value invoice for Sahyadri (triggers AI overdue risk!)
        inv5 = make_invoice(c_sahyadri, 62, 15, [("Enterprise CRM + GST Billing Suite", "998314", 1, 240000, 18)], status="overdue", paid_amount=0)
        # High discount anomaly (> 20%) for BluePeak (triggers AI discount anomaly!)
        inv6 = make_invoice(c_bluepeak, 30, 30, [("API Integration & Automation Pack", "998314", 1, 200000, 18)], discount=55000, paid_amount=100000)
        # High-value GST invoice with missing GSTIN for NovaCloud (triggers AI missing GSTIN!)
        inv7 = make_invoice(c_nova, 22, 15, [("Retail CRM Implementation", "998314", 1, 160000, 18)], status="overdue", paid_amount=0)
        # Intentional duplicate billing within 4 days for Apex Logistics (triggers CRITICAL AI finding!)
        inv8 = make_invoice(c_apex, 8, 30, [("Warehouse Hub License Expansion", "998314", 1, 125000, 18)], status="sent", paid_amount=0)
        inv9 = make_invoice(c_apex, 5, 30, [("Warehouse Hub License Expansion", "998314", 1, 125000, 18)], status="sent", paid_amount=0)
        inv10 = make_invoice(c_coastal, 14, 30, [("SMB CRM Annual Subscription", "998314", 1, 95000, 18)], paid_amount=112100, pay_method="upi")

        # Sample Quotations
        for cust, desc, price, st in [
            (c_vanguard, "Edutech CRM + AI Insights Starter Bundle", 185000, "sent"),
            (c_meridian, "Phase 2 Multi-Hospital Analytics Expansion", 520000, "approved"),
        ]:
            q = BillingDocument.objects.create(
                doc_type="quotation", customer=cust, status=st,
                issue_date=today - timedelta(days=6), due_date=today + timedelta(days=24),
                place_of_supply=cust.state, place_of_supply_code=cust.state_code,
                is_gst_applicable=True, created_by=sales1, updated_by=sales1,
            )
            BillingLineItem.objects.create(
                document=q, description=desc, hsn_sac="998314",
                quantity=Decimal("1.00"), unit_price=Decimal(str(price)), tax_rate=Decimal("18.00"),
            )
            q.recalculate_totals(save=True)

        # Expenses (across last 5 months)
        for title, vendor, cat, amt, days_ago in [
            ("Cloud Infrastructure (AWS/RDS/S3)", "Amazon Web Services", "software", 84500, 125),
            ("Engineering & Support Payroll", "Internal Payroll", "payroll", 420000, 95),
            ("Q3 Digital Demand Generation", "LinkedIn Ads India", "marketing", 68000, 72),
            ("Office Lease — MG Road Tech Park", "Prestige Estates", "office", 135000, 40),
            ("Enterprise Client Roadshow Travel", "MakeMyTrip Corp", "travel", 42500, 20),
            ("Cloud & OpenAI API Compute", "OpenAI / Cloud Ops", "software", 51200, 10),
            ("Monthly Operations Payroll", "Internal Payroll", "payroll", 445000, 5),
        ]:
            Expense.objects.create(
                title=title, vendor=vendor, category=cat,
                amount=Decimal(str(amt)), tax_amount=Decimal(str(round(amt * 0.18, 2))) if cat != "payroll" else Decimal("0"),
                expense_date=today - timedelta(days=days_ago),
                payment_method="bank_transfer", created_by=finance,
            )

        # 7. Tasks & Reminders (include overdue cluster on sales2 for AI bottleneck rule!)
        tasks_data = [
            ("Quarterly Renewal Check-in — Apex Logistics", "renewal", "high", "pending", c_apex, sales1, 4),
            ("Verify GSTIN Certificate — NovaCloud", "deadline", "high", "pending", c_nova, sales2, -5),
            ("Payment Escalation Call — Sahyadri Agro", "follow_up", "urgent", "in_progress", c_sahyadri, sales2, -8),
            ("Send Revised Contract — Kaveri Textiles", "follow_up", "medium", "pending", c_kaveri, sales2, -3),
            ("Executive Demo — Vanguard Edutech", "appointment", "high", "pending", c_vanguard, sales1, 2),
            ("Annual Audit Sign-off Review", "review", "medium", "in_progress", c_meridian, auditor, 6),
            ("Security Backup Restore Drill", "deadline", "high", "completed", None, admin, -12),
            ("Onboarding Workshop — BluePeak", "appointment", "medium", "completed", c_bluepeak, support, -7),
            ("SLA Health Check — Coastal Marine", "renewal", "medium", "pending", c_coastal, support, 14),
        ]
        for title, ttype, prio, st, cust, emp, offset_days in tasks_data:
            Task.objects.create(
                title=title, description=f"Scheduled {ttype.replace('_', ' ')} for account tracking.",
                task_type=ttype, priority=prio, status=st, customer=cust, assigned_to=emp,
                due_at=now + timedelta(days=offset_days),
                reminder_at=now + timedelta(days=offset_days - 1),
                completed_at=now + timedelta(days=offset_days) if st == "completed" else None,
                created_by=manager, updated_by=manager,
            )

        # 8. Security Events, Backup History & Initial Audit Logs
        SecurityEvent.objects.create(user=admin, email_attempted=admin.email, event_type="login_success", ip_address="192.168.1.10", details="Initial admin console sign-in.")
        SecurityEvent.objects.create(user=None, email_attempted="unknown@attacker.test", event_type="login_failed", ip_address="185.220.101.5", details="Blocked invalid login attempt.")

        for btype, size, days_ago in [("full", 48.6, 1), ("database", 19.2, 2), ("documents", 29.4, 3)]:
            BackupRecord.objects.create(
                backup_type=btype, status="completed", size_mb=Decimal(str(size)),
                location=f"s3://rayyan-backups/auto/{(today - timedelta(days=days_ago)).isoformat()}_{btype}.tar.gz",
                checksum=hashlib.sha256(f"backup-{btype}-{days_ago}".encode()).hexdigest(),
                triggered_by=admin, notes="Automated encrypted backup verified.",
            )

        log_audit(actor=admin, action="system.initialized", entity_type="System", entity_id="rayyan-inforserve", summary="Initialized Rayyan Inforserve CRM & AI BI environment")
        log_audit(actor=finance, action="billing.approved", entity_type="BillingDocument", entity_id=inv1.document_number, summary=f"Approved GST invoice {inv1.document_number}")
        log_audit(actor=manager, action="employee.assigned", entity_type="Customer", entity_id=c_meridian.customer_code, summary="Assigned Meridian Healthcare to Kavya Reddy")

        # 9. Run AI Business Intelligence Audit & Generate Initial Executive Brief
        audit_summary = run_ai_audit()
        report = generate_ai_business_report(report_type="weekly", created_by=admin)
        log_audit(
            actor=admin, action="ai.audit_executed", entity_type="AIEngine",
            entity_id="seed", summary=f"Initial AI audit flagged {audit_summary['total_open_findings']} findings",
            changes=audit_summary,
        )

        self.stdout.write(self.style.SUCCESS(
            f"Seed complete! Users: {User.objects.count()}, Customers: {Customer.objects.count()}, "
            f"Invoices: {BillingDocument.objects.filter(doc_type='invoice').count()}, "
            f"AI Findings: {audit_summary['total_open_findings']}, AI Report: '{report.period_label}'."
        ))
