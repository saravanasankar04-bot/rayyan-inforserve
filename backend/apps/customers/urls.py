from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    CustomerComplaintViewSet,
    CustomerContactViewSet,
    CustomerInteractionViewSet,
    CustomerViewSet,
)

router = DefaultRouter()
router.register("contacts", CustomerContactViewSet, basename="customer-contacts")
router.register("interactions", CustomerInteractionViewSet, basename="customer-interactions")
router.register("complaints", CustomerComplaintViewSet, basename="customer-complaints")
router.register("", CustomerViewSet, basename="customers")

urlpatterns = [path("", include(router.urls))]
