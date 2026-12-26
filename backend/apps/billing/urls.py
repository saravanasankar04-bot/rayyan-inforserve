from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import BillingDocumentViewSet, ExpenseViewSet, PaymentViewSet

router = DefaultRouter()
router.register("documents", BillingDocumentViewSet, basename="billing-documents")
router.register("payments", PaymentViewSet, basename="payments")
router.register("expenses", ExpenseViewSet, basename="expenses")

urlpatterns = [path("", include(router.urls))]
