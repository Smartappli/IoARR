from .dev import *

# Keep tests self-contained and independent from external Redis/Valkey.
SESSION_ENGINE = "django.contrib.sessions.backends.db"
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "ioarrhost-tests",
    },
}
IOARRHOST_API_TOKENS = ("test-token",)  # nosec B105 - test fixture token only.
IOARRHOST_ADMIN_API_TOKENS = (
    "test-admin-token",  # nosec B105 - test fixture token only.
)
