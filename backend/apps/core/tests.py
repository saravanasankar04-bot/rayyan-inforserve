from decimal import Decimal
from datetime import timedelta

from django.core.files.base import ContentFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.ai_intel.engine import run_ai_audit
from apps.ai_intel.models import AIFinding
from apps.audit.models import AuditLog
from apps.audit.services import log_audit, verify_audit_chain
from apps.billing.models import BillingDocument, BillingLineItem
from apps.customers.models import Customer


class EnterpriseCRMTestSuite(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            email="admin@test.local", password="StrongPassword123!",
            first_name="Test", last_name="Admin",
        )
        self.sales = User.objects.create_user(
            email="sales@test.local", password="StrongPassword123!",
            first_name="Sales", last_name="Rep", role="sales",
        )
        self.client.force_authenticate(user=self.admin)

    def test_customer_unique_code_and_encrypted_pan(self):
        c = Customer(display_name="Acme Corp", email="a@acme.test", gstin="29AABCA1111A1Z1")
        c.set_pan("AABCA1111A")
        c.save()
        self.assertTrue(c.customer_code.startswith("CUS-"))
        self.assertTrue(c.pan_encrypted.startswith("enc::"))
        self.assertEqual(c.pan, "AABCA1111A")

    def test_gst_intrastate_and_interstate_calculation(self):
        intra = Customer.objects.create(display_name="TN Client", state="Tamil Nadu", state_code="33")
        inv_intra = BillingDocument.objects.create(
            doc_type="invoice", customer=intra, place_of_supply="Tamil Nadu", place_of_supply_code="33", status="sent"
        )
        BillingLineItem.objects.create(document=inv_intra, description="Service", quantity=Decimal("1"), unit_price=Decimal("1000"), tax_rate=Decimal("18"))
        inv_intra.recalculate_totals()
        self.assertFalse(inv_intra.is_interstate)
        self.assertEqual(inv_intra.cgst_amount, Decimal("90.00"))
        self.assertEqual(inv_intra.sgst_amount, Decimal("90.00"))
        self.assertEqual(inv_intra.igst_amount, Decimal("0.00"))
        self.assertEqual(inv_intra.total_amount, Decimal("1180.00"))

        inter = Customer.objects.create(display_name="MH Client", state="Maharashtra", state_code="27")
        inv_inter = BillingDocument.objects.create(
            doc_type="invoice", customer=inter, place_of_supply="Maharashtra", place_of_supply_code="27", status="sent"
        )
        BillingLineItem.objects.create(document=inv_inter, description="Service", quantity=Decimal("1"), unit_price=Decimal("1000"), tax_rate=Decimal("18"))
        inv_inter.recalculate_totals()
        self.assertTrue(inv_inter.is_interstate)
        self.assertEqual(inv_inter.igst_amount, Decimal("180.00"))
        self.assertEqual(inv_inter.cgst_amount, Decimal("0.00"))

    def test_audit_log_hash_chain_and_immutability(self):
        e1 = log_audit(actor=self.admin, action="test.one", entity_type="Customer", entity_id="CUS-1001", summary="first")
        e2 = log_audit(actor=self.admin, action="test.two", entity_type="Customer", entity_id="CUS-1001", summary="second")
        self.assertEqual(e2.prev_hash, e1.entry_hash)
        self.assertTrue(verify_audit_chain()["valid"])
        with self.assertRaises(ValueError):
            e1.summary = "tampered"
            e1.save()
        with self.assertRaises(ValueError):
            e1.delete()

    def test_ai_audit_detects_duplicate_customer_and_billing_and_enforces_rbac(self):
        c1 = Customer.objects.create(display_name="Dup One", gstin="29AABCD9999D1Z5", category="enterprise")
        Customer.objects.create(display_name="Dup Two", gstin="29AABCD9999D1Z5", category="mid_market")
        today = timezone.localdate()
        for offset in (3, 1):
            inv = BillingDocument.objects.create(doc_type="invoice", customer=c1, issue_date=today - timedelta(days=offset), status="sent")
            BillingLineItem.objects.create(document=inv, description="Retainer", quantity=Decimal("1"), unit_price=Decimal("50000"), tax_rate=Decimal("18"))
            inv.recalculate_totals()

        result = run_ai_audit()
        self.assertGreaterEqual(result["new_findings_created"], 2)
        dup_finding = AIFinding.objects.filter(category="duplicate_record").first()
        self.assertIsNotNone(dup_finding)

        # Sales role should be blocked from approving AI findings
        self.client.force_authenticate(user=self.sales)
        r_forbidden = self.client.post(f"/api/v1/ai/findings/{dup_finding.id}/review/", {"decision": "approved"})
        self.assertEqual(r_forbidden.status_code, 403)

        # Admin can approve and logs audit record
        self.client.force_authenticate(user=self.admin)
        r_ok = self.client.post(f"/api/v1/ai/findings/{dup_finding.id}/review/", {"decision": "approved", "note": "Verified branch"})
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok.data["status"], "approved")
        self.assertTrue(AuditLog.objects.filter(action="ai_finding.approved").exists())

    def test_analytics_exports_pdf_and_excel(self):
        r_dash = self.client.get("/api/v1/analytics/dashboard/?period=monthly")
        self.assertEqual(r_dash.status_code, 200)
        r_xlsx = self.client.get("/api/v1/analytics/export/excel/?period=monthly")
        self.assertEqual(r_xlsx.status_code, 200)
        self.assertIn("spreadsheetml", r_xlsx["Content-Type"])
        r_pdf = self.client.get("/api/v1/analytics/export/pdf/?period=monthly")
        self.assertEqual(r_pdf.status_code, 200)
        self.assertEqual(r_pdf["Content-Type"], "application/pdf")

    def test_document_upload_and_versioning(self):
        c = Customer.objects.create(display_name="Doc Client")
        f1 = ContentFile(b"hello v1", name="contract.txt")
        r1 = self.client.post(
            "/api/v1/documents/",
            {"customer": str(c.id), "title": "MSA", "category": "agreement", "file": f1},
            format="multipart",
        )
        self.assertEqual(r1.status_code, 201)
        doc_id = r1.data["id"]

        f2 = ContentFile(b"hello v2 updated", name="contract_v2.txt")
        r2 = self.client.post(
            f"/api/v1/documents/{doc_id}/upload-version/",
            {"file": f2, "change_note": "Signed revision"},
            format="multipart",
        )
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(r2.data["version_number"], 2)

    def test_strict_rbac_isolation_across_subrecords_and_dashboard(self):
        from apps.billing.models import Expense, Payment
        from apps.customers.models import CustomerComplaint, CustomerInteraction

        # Record owned by admin only (not assigned to sales)
        secret_cust = Customer.objects.create(
            display_name="Confidential Corp", assigned_to=self.admin, created_by=self.admin
        )
        CustomerInteraction.objects.create(
            customer=secret_cust, employee=self.admin, interaction_type="call",
            subject="Board Deal", summary="Private", occurred_at=timezone.now(),
        )
        CustomerComplaint.objects.create(
            customer=secret_cust, assigned_to=self.admin, subject="Secret issue", description="Internal"
        )
        inv = BillingDocument.objects.create(doc_type="invoice", customer=secret_cust, status="sent")
        BillingLineItem.objects.create(document=inv, description="Enterprise", quantity=Decimal("1"), unit_price=Decimal("100000"), tax_rate=Decimal("18"))
        inv.recalculate_totals()
        Payment.objects.create(invoice=inv, customer=secret_cust, amount=Decimal("50000"), created_by=self.admin)
        Expense.objects.create(title="Payroll", amount=Decimal("250000"), category="payroll", created_by=self.admin)

        # Authenticate as sales user with NO assigned customers
        self.client.force_authenticate(user=self.sales)
        self.assertEqual(self.client.get("/api/v1/customers/").data["count"], 0)
        self.assertEqual(self.client.get("/api/v1/customers/interactions/").data["count"], 0)
        self.assertEqual(self.client.get("/api/v1/customers/complaints/").data["count"], 0)
        self.assertEqual(self.client.get("/api/v1/billing/payments/").data["count"], 0)
        self.assertEqual(self.client.get("/api/v1/billing/expenses/").status_code, 403)
        self.assertEqual(self.client.get(f"/api/v1/customers/{secret_cust.id}/audit_history/").status_code, 403)

        dash = self.client.get("/api/v1/analytics/dashboard/?period=monthly").data
        self.assertEqual(dash["scope"], "assigned_only")
        self.assertEqual(dash["kpis"]["total_customers"], 0)
        self.assertEqual(dash["kpis"]["expenses"]["value"], 0)
        self.assertEqual(dash["kpis"]["open_ai_findings"], 0)

        # Finance can view AI reports but cannot generate new ones
        finance = User.objects.create_user(
            email="fin@test.local", password="StrongPassword123!",
            first_name="Fin", last_name="Officer", role="finance",
        )
        self.client.force_authenticate(user=finance)
        self.assertEqual(self.client.get("/api/v1/ai/reports/").status_code, 200)
        self.assertEqual(self.client.post("/api/v1/ai/reports/", {"report_type": "on_demand"}).status_code, 403)
        self.assertEqual(self.client.get("/api/v1/billing/expenses/").status_code, 200)
