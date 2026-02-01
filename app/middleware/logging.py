"""Request/response logging middleware for API monitoring."""
import time
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("api")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log all API requests and responses with timing information."""
    
    async def dispatch(self, request: Request, call_next):
        # Skip logging for static files and health checks
        if request.url.path.startswith(("/static/", "/favicon.ico")):
            return await call_next(request)
        
        # Start timer
        start_time = time.time()
        
        # Get client info
        client_ip = request.client.host if request.client else "unknown"
        
        # Log request
        logger.info(
            f"→ {request.method} {request.url.path} from {client_ip}"
        )
        
        # Process request
        try:
            response = await call_next(request)
            duration_ms = (time.time() - start_time) * 1000
            
            # Log response
            log_level = logging.INFO if response.status_code < 400 else logging.WARNING
            logger.log(
                log_level,
                f"← {request.method} {request.url.path} → {response.status_code} ({duration_ms:.0f}ms)"
            )
            
            return response
            
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            logger.error(
                f"✗ {request.method} {request.url.path} failed after {duration_ms:.0f}ms: {str(e)}"
            )
            raise
