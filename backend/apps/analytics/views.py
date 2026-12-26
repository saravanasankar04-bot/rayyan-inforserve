import io
from datetime import timedelta
from decimal import Decimal

import openpyxl
from django.conf import settings
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils import timezone
from openpyxl.styles import Alignment, Font, PatternFill
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.accounts.models import User
from apps.accounts.permissions import HasRole, can_view_all_customers
from apps.ai_intel.models import AIFinding
from apps.customers.models import Customer, CustomerComplaint, CustomerInteraction
from apps.documents.models import Document
from apps.billing.models import BillingDocument, Expense, Payment
from apps.tasks.models import Task


PERIOD_DAYS = {
    "daily": 1,
    "weekly": 7,
    "monthly": 30,
    "quarterly": 90,
    "yearly": 365,
}


def _pct_delta(curr: float, prev: float) -> float:
    if prev == 0:
        return 100.0 if curr > 0 else 0.0
    return round(((curr - prev) / prev) * 100, 1)


def compute_dashboard_payload(period: str = "monthly", user=None) -> dict:
    from collections import defaultdict

    days = PERIOD_DAYS.get(period, 30)
    today = timezone.localdate()
    start_date = today - timedelta(days=days - 1)
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=days - 1)
    now = timezone.now()

    full_access = (user is None) or can_view_all_customers(user)
    can_see_ai = (user is None) or (user.role in ("admin", "manager", "finance", "auditor"))

    customers_qs = Customer.objects.all() if full_access else Customer.objects.filter(Q(assigned_to=user) | Q(created_by=user))
    invoices_qs = (
        BillingDocument.objects.filter(doc_type="invoice").exclude(status="cancelled")
        if full_access
        else BillingDocument.objects.filter(doc_type="invoice").exclude(status="cancelled").filter(Q(customer__assigned_to=user) | Q(created_by=user))
    )
    payments_qs = (
        Payment.objects.all()
        if full_access
        else Payment.objects.filter(Q(customer__assigned_to=user) | Q(customer__created_by=user) | Q(created_by=user))
    )
    expenses_qs = Expense.objects.all() if full_access else Expense.objects.none()
    docs_qs = Document.objects.all() if full_access else Document.objects.filter(Q(customer__assigned_to=user) | Q(created_by=user))
    complaints_qs = (
        CustomerComplaint.objects.all()
        if full_access
        else CustomerComplaint.objects.filter(Q(customer__assigned_to=user) | Q(assigned_to=user))
    )
    tasks_qs = Task.objects.all() if full_access else Task.objects.filter(Q(assigned_to=user) | Q(created_by=user))

    # Fetch compact row tuples in minimal queries (fast even on 0.1 vCPU)
    cust_rows = list(customers_qs.values("id", "customer_code", "display_name", "category", "status", "assigned_to_id", "created_at"))
    inv_rows = list(invoices_qs.values("customer_id", "issue_date", "due_date", "status", "total_amount", "amount_paid", "balance_due"))
    pay_rows = list(payments_qs.values("payment_date", "amount"))
    exp_rows = list(expenses_qs.values("expense_date", "category", "amount"))
    task_rows = list(tasks_qs.values("status", "due_at", "assigned_to_id"))

    # Period KPIs & Monthly Trend in one pass
    curr_billed = prev_billed = all_time_billed = all_time_collected = total_outstanding = total_overdue = 0.0
    aging = {"current": 0.0, "1_30": 0.0, "31_60": 0.0, "61_plus": 0.0}
    status_map = defaultdict(lambda: {"count": 0, "amount": 0.0})
    cust_billed = defaultdict(float)
    cust_outstanding = defaultdict(float)
    month_billed = defaultdict(float)
    month_collected = defaultdict(float)
    month_expenses = defaultdict(float)

    for inv in inv_rows:
        tot = float(inv["total_amount"] or 0)
        paid = float(inv["amount_paid"] or 0)
        bal = float(inv["balance_due"] or 0)
        idate = inv["issue_date"]
        ddate = inv["due_date"]

        all_time_billed += tot
        all_time_collected += paid
        if bal > 0:
            total_outstanding += bal
            if ddate and ddate < today:
                total_overdue += bal
            if not ddate or ddate >= today:
                aging["current"] += bal
            else:
                diff = (today - ddate).days
                if diff <= 30:
                    aging["1_30"] += bal
                elif diff <= 60:
                    aging["31_60"] += bal
                else:
                    aging["61_plus"] += bal

        if idate:
            if start_date <= idate <= today:
                curr_billed += tot
            elif prev_start <= idate <= prev_end:
                prev_billed += tot
            month_billed[(idate.year, idate.month)] += tot

        status_map[inv["status"]]["count"] += 1
        status_map[inv["status"]]["amount"] += tot
        cust_billed[inv["customer_id"]] += tot
        cust_outstanding[inv["customer_id"]] += bal

    curr_collected = prev_collected = 0.0
    for p in pay_rows:
        amt = float(p["amount"] or 0)
        pdate = p["payment_date"]
        if pdate:
            if start_date <= pdate <= today:
                curr_collected += amt
            elif prev_start <= pdate <= prev_end:
                prev_collected += amt
            month_collected[(pdate.year, pdate.month)] += amt

    curr_expenses = prev_expenses = 0.0
    exp_cat_map = defaultdict(float)
    for ex in exp_rows:
        amt = float(ex["amount"] or 0)
        edate = ex["expense_date"]
        exp_cat_map[ex["category"]] += amt
        if edate:
            if start_date <= edate <= today:
                curr_expenses += amt
            elif prev_start <= edate <= prev_end:
                prev_expenses += amt
            month_expenses[(edate.year, edate.month)] += amt

    curr_new_customers = prev_new_customers = active_customers = 0
    cust_cat_map = defaultdict(int)
    emp_cust_counts = defaultdict(int)
    for c in cust_rows:
        if c["status"] == "active":
            active_customers += 1
        cust_cat_map[c["category"]] += 1
        if c["assigned_to_id"]:
            emp_cust_counts[c["assigned_to_id"]] += 1
        cdate = c["created_at"].date() if c["created_at"] else None
        if cdate:
            if start_date <= cdate <= today:
                curr_new_customers += 1
            elif prev_start <= cdate <= prev_end:
                prev_new_customers += 1

    pending_tasks = overdue_tasks = 0
    emp_completed = defaultdict(int)
    emp_overdue = defaultdict(int)
    for t in task_rows:
        st = t["status"]
        uid = t["assigned_to_id"]
        if st in ("pending", "in_progress"):
            pending_tasks += 1
            if t["due_at"] and t["due_at"] < now:
                overdue_tasks += 1
                if uid:
                    emp_overdue[uid] += 1
        elif st == "completed" and uid:
            emp_completed[uid] += 1

    # Monthly trend (last 6 months)
    monthly_series = []
    for i in range(5, -1, -1):
        y = today.year
        m = today.month - i
        while m <= 0:
            m += 12
            y -= 1
        m_start = today.replace(year=y, month=m, day=1)
        if i > 0:
            next_m = m + 1
            next_y = y
            if next_m > 12:
                next_m = 1
                next_y += 1
            m_end = today.replace(year=next_y, month=next_m, day=1) - timedelta(days=1)
        else:
            m_end = today

        m_billed = month_billed[(y, m)]
        m_collected = month_collected[(y, m)]
        m_expenses = month_expenses[(y, m)]
        m_customers = sum(1 for c in cust_rows if c["created_at"] and c["created_at"].date() <= m_end)
        monthly_series.append({
            "label": m_start.strftime("%b %Y"),
            "billed": round(m_billed, 2),
            "collected": round(m_collected, 2),
            "expenses": round(m_expenses, 2),
            "profit": round(m_collected - m_expenses, 2) if full_access else round(m_collected, 2),
            "customers": m_customers,
        })

    status_breakdown = [
        {"status": st, "count": v["count"], "amount": round(v["amount"], 2)}
        for st, v in sorted(status_map.items())
    ]
    expense_by_cat = [
        {"category": cat, "amount": round(amt, 2)}
        for cat, amt in sorted(exp_cat_map.items(), key=lambda kv: kv[1], reverse=True)
    ]
    customer_by_cat = [
        {"category": cat, "count": cnt}
        for cat, cnt in sorted(cust_cat_map.items(), key=lambda kv: kv[1], reverse=True)
    ]

    emp_qs = User.objects.filter(is_active=True) if full_access else User.objects.filter(pk=user.pk)
    int_counts = dict(
        CustomerInteraction.objects.values("employee_id").annotate(n=Count("id")).values_list("employee_id", "n")
    )
    employee_perf = [
        {
            "id": str(u.id),
            "name": u.get_full_name(),
            "role": u.role,
            "customers": emp_cust_counts[u.id],
            "completed_tasks": emp_completed[u.id],
            "overdue_tasks": emp_overdue[u.id],
            "interactions": int_counts.get(u.id, 0),
        }
        for u in emp_qs[:10]
    ]

    cust_rows_sorted = sorted(cust_rows, key=lambda c: cust_billed[c["id"]], reverse=True)[:6]
    top_customers = [
        {
            "id": str(c["id"]),
            "customer_code": c["customer_code"],
            "display_name": c["display_name"],
            "category": c["category"],
            "status": c["status"],
            "billed": round(cust_billed[c["id"]], 2),
            "outstanding": round(cust_outstanding[c["id"]], 2),
        }
        for c in cust_rows_sorted
    ]

    return {
        "period": period,
        "scope": "organization" if full_access else "assigned_only",
        "date_range": {"start": start_date.isoformat(), "end": today.isoformat()},
        "kpis": {
            "total_customers": len(cust_rows),
            "active_customers": active_customers,
            "new_customers": {"value": curr_new_customers, "delta_pct": _pct_delta(curr_new_customers, prev_new_customers)},
            "billed_revenue": {"value": round(curr_billed, 2), "delta_pct": _pct_delta(curr_billed, prev_billed)},
            "collected_revenue": {"value": round(curr_collected, 2), "delta_pct": _pct_delta(curr_collected, prev_collected)},
            "expenses": {"value": round(curr_expenses, 2), "delta_pct": _pct_delta(curr_expenses, prev_expenses)},
            "net_profit": round(curr_collected - curr_expenses, 2) if full_access else round(curr_collected, 2),
            "total_outstanding": round(total_outstanding, 2),
            "total_overdue": round(total_overdue, 2),
            "all_time_billed": round(all_time_billed, 2),
            "all_time_collected": round(all_time_collected, 2),
            "total_documents": docs_qs.count(),
            "open_complaints": complaints_qs.filter(status__in=["open", "investigating"]).count(),
            "overdue_tasks": overdue_tasks,
            "pending_tasks": pending_tasks,
            "open_ai_findings": AIFinding.objects.filter(status="open").count() if can_see_ai else 0,
            "critical_ai_findings": AIFinding.objects.filter(status="open", severity__in=["high", "critical"]).count() if can_see_ai else 0,
        },
        "monthly_trend": monthly_series,
        "aging_buckets": [
            {"bucket": "Current", "amount": round(aging["current"], 2)},
            {"bucket": "1-30 Days", "amount": round(aging["1_30"], 2)},
            {"bucket": "31-60 Days", "amount": round(aging["31_60"], 2)},
            {"bucket": "61+ Days", "amount": round(aging["61_plus"], 2)},
        ],
        "invoice_status_breakdown": status_breakdown,
        "expense_by_category": expense_by_cat,
        "customer_by_category": customer_by_cat,
        "employee_performance": employee_perf,
        "top_customers": top_customers,
    }


class DashboardView(APIView):
    def get(self, request):
        period = request.query_params.get("period", "monthly")
        if period not in PERIOD_DAYS:
            period = "monthly"
        return Response(compute_dashboard_payload(period, user=request.user))


class ExportReportExcelView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasRole.of("admin", "manager", "finance", "auditor")]

    def get(self, request):
        period = request.query_params.get("period", "monthly")
        data = compute_dashboard_payload(period)
        wb = openpyxl.Workbook()

        header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=11)

        # Summary sheet
        ws = wb.active
        ws.title = "Executive Summary"
        ws.append([f"{settings.BRAND_NAME} — Business Intelligence Report ({period.title()})"])
        ws["A1"].font = Font(bold=True, size=14)
        ws.append([f"Period: {data['date_range']['start']} to {data['date_range']['end']}"])
        ws.append([])
        ws.append(["Metric", "Value", "Change vs Prior Period (%)"])
        for cell in ws[4]:
            cell.fill = header_fill
            cell.font = header_font

        k = data["kpis"]
        rows = [
            ("Total Customers", k["total_customers"], ""),
            ("New Customers (Period)", k["new_customers"]["value"], k["new_customers"]["delta_pct"]),
            ("Billed Revenue (INR)", k["billed_revenue"]["value"], k["billed_revenue"]["delta_pct"]),
            ("Collected Revenue (INR)", k["collected_revenue"]["value"], k["collected_revenue"]["delta_pct"]),
            ("Expenses (INR)", k["expenses"]["value"], k["expenses"]["delta_pct"]),
            ("Net Cashflow (INR)", k["net_profit"], ""),
            ("Total Outstanding (INR)", k["total_outstanding"], ""),
            ("Total Overdue (INR)", k["total_overdue"], ""),
            ("Open AI Risk Findings", k["open_ai_findings"], ""),
            ("Overdue Tasks", k["overdue_tasks"], ""),
        ]
        for r in rows:
            ws.append(list(r))
        ws.column_dimensions["A"].width = 34
        ws.column_dimensions["B"].width = 20
        ws.column_dimensions["C"].width = 24

        # Monthly trend sheet
        ws2 = wb.create_sheet("Monthly Trend")
        ws2.append(["Month", "Billed (INR)", "Collected (INR)", "Expenses (INR)", "Net Profit (INR)", "Customers"])
        for cell in ws2[1]:
            cell.fill = header_fill
            cell.font = header_font
        for row in data["monthly_trend"]:
            ws2.append([row["label"], row["billed"], row["collected"], row["expenses"], row["profit"], row["customers"]])

        # Top customers sheet
        ws3 = wb.create_sheet("Customer Ledger")
        ws3.append(["Customer Code", "Name", "Category", "Status", "Total Billed (INR)", "Outstanding (INR)"])
        for cell in ws3[1]:
            cell.fill = header_fill
            cell.font = header_font
        for c in Customer.objects.all().order_by("customer_code"):
            billed = float(c.billing_documents.filter(doc_type="invoice").exclude(status="cancelled").aggregate(s=Sum("total_amount"))["s"] or 0)
            out = float(c.billing_documents.filter(doc_type="invoice").exclude(status="cancelled").aggregate(s=Sum("balance_due"))["s"] or 0)
            ws3.append([c.customer_code, c.display_name, c.category, c.status, billed, out])

        # Employee sheet
        ws4 = wb.create_sheet("Employee Performance")
        ws4.append(["Employee", "Role", "Assigned Customers", "Completed Tasks", "Overdue Tasks", "Interactions Logged"])
        for cell in ws4[1]:
            cell.fill = header_fill
            cell.font = header_font
        for e in data["employee_performance"]:
            ws4.append([e["name"], e["role"], e["customers"], e["completed_tasks"], e["overdue_tasks"], e["interactions"]])

        buf = io.BytesIO()
        wb.save(buf)
        response = HttpResponse(
            buf.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="rayyan_inforserve_report_{period}.xlsx"'
        return response


class ExportReportPDFView(APIView):
    permission_classes = [permissions.IsAuthenticated, HasRole.of("admin", "manager", "finance", "auditor")]

    def get(self, request):
        period = request.query_params.get("period", "monthly")
        data = compute_dashboard_payload(period)
        buf = io.BytesIO()
        pdf = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
        styles = getSampleStyleSheet()
        elements = [
            Paragraph(f"<b>{settings.BRAND_NAME} — Executive Analytics Report ({period.title()})</b>", styles["Title"]),
            Paragraph(f"Reporting Window: {data['date_range']['start']} to {data['date_range']['end']} · Generated {timezone.now().strftime('%d %b %Y %H:%M IST')}", styles["Normal"]),
            Spacer(1, 6 * mm),
        ]

        k = data["kpis"]
        kpi_rows = [
            ["Metric", "Value", "Metric", "Value"],
            ["Total Customers", str(k["total_customers"]), "Billed Revenue (Period)", f"INR {k['billed_revenue']['value']:,.2f}"],
            ["New Customers (Period)", str(k["new_customers"]["value"]), "Collected Revenue (Period)", f"INR {k['collected_revenue']['value']:,.2f}"],
            ["Total Outstanding", f"INR {k['total_outstanding']:,.2f}", "Expenses (Period)", f"INR {k['expenses']['value']:,.2f}"],
            ["Total Overdue", f"INR {k['total_overdue']:,.2f}", "Open AI Findings", f"{k['open_ai_findings']} ({k['critical_ai_findings']} high/crit)"],
        ]
        kpi_table = Table(kpi_rows, colWidths=[60 * mm, 65 * mm, 60 * mm, 65 * mm])
        kpi_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("PADDING", (0, 0), (-1, -1), 7),
        ]))
        elements.append(kpi_table)
        elements.append(Spacer(1, 7 * mm))

        elements.append(Paragraph("<b>6-Month Financial Trend</b>", styles["Heading2"]))
        trend_rows = [["Month", "Billed (INR)", "Collected (INR)", "Expenses (INR)", "Net Profit (INR)", "Customers"]]
        for row in data["monthly_trend"]:
            trend_rows.append([
                row["label"], f"{row['billed']:,.2f}", f"{row['collected']:,.2f}",
                f"{row['expenses']:,.2f}", f"{row['profit']:,.2f}", str(row["customers"]),
            ])
        trend_table = Table(trend_rows, colWidths=[40 * mm, 42 * mm, 42 * mm, 42 * mm, 42 * mm, 32 * mm])
        trend_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(trend_table)
        elements.append(Spacer(1, 7 * mm))

        elements.append(Paragraph("<b>Top Customers by Billed Revenue</b>", styles["Heading2"]))
        cust_rows = [["Code", "Customer", "Category", "Status", "Billed (INR)", "Outstanding (INR)"]]
        for c in data["top_customers"]:
            cust_rows.append([
                c["customer_code"], c["display_name"], c["category"], c["status"],
                f"{c['billed']:,.2f}", f"{c['outstanding']:,.2f}",
            ])
        cust_table = Table(cust_rows, colWidths=[28 * mm, 76 * mm, 34 * mm, 28 * mm, 38 * mm, 38 * mm])
        cust_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        elements.append(cust_table)

        pdf.build(elements)
        response = HttpResponse(buf.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="rayyan_inforserve_report_{period}.pdf"'
        return response
