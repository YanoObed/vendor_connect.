from django.utils.deprecation import MiddlewareMixin
import logging

logger = logging.getLogger(__name__)


class LogHostHeaderMiddleware(MiddlewareMixin):
    def process_request(self, request):
        raw_host = request.META.get("HTTP_HOST", "<no host>")
        logger.info("🔍 Incoming Raw Host Header: %s", raw_host)
