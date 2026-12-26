from django.conf import settings
from django.db import connection
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        db_ok = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except Exception:
            db_ok = False

        return Response(
            {
                "status": "healthy" if db_ok else "degraded",
                "database": "connected" if db_ok else "error",
                "storage_backend": "s3" if settings.USE_S3_STORAGE else "local_protected",
                "ai_mode": "openai" if bool(settings.OPENAI_API_KEY) else "deterministic_engine",
                "async_mode": "celery_eager" if settings.CELERY_TASK_ALWAYS_EAGER else "celery_redis",
                "brand_name": settings.BRAND_NAME,
                "brand_tagline": settings.BRAND_TAGLINE,
                "timestamp": timezone.now().isoformat(),
            }
        )


class SystemConfigView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(
            {
                "brand_name": settings.BRAND_NAME,
                "brand_tagline": settings.BRAND_TAGLINE,
                "company_gstin": settings.COMPANY_GSTIN,
                "company_state": settings.COMPANY_STATE,
                "company_state_code": settings.COMPANY_STATE_CODE,
                "company_address": settings.COMPANY_ADDRESS,
                "company_email": settings.COMPANY_EMAIL,
                "company_phone": settings.COMPANY_PHONE,
                "currency": "INR",
                "currency_symbol": "₹",
                "ai_openai_enabled": bool(settings.OPENAI_API_KEY),
                "storage_backend": "s3" if settings.USE_S3_STORAGE else "local_protected",
            }
        )
