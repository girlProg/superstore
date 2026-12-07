from .base import *

SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 60
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# The hosting platform's edge ends TLS and is the only route in, so its header is trusted.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# The container health check calls the app over plain HTTP from inside the container.
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]

SESSION_COOKIE_SECURE = True
SESSION_COOKIE_NAME = "__Secure-sessionid"
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_NAME = "__Secure-csrftoken"

# Product photos go to Oracle Object Storage through its S3-compatible endpoint (ADR 0003).
# The bucket is publicly readable, so photo addresses are plain and never expire.
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env.str("OBJECT_STORAGE_BUCKET"),
            "endpoint_url": env.str("OBJECT_STORAGE_ENDPOINT"),
            "region_name": env.str("OBJECT_STORAGE_REGION"),
            "access_key": env.str("OBJECT_STORAGE_ACCESS_KEY"),
            "secret_key": env.str("OBJECT_STORAGE_SECRET_KEY"),
            # Host and path that photos are read from, without the scheme. Oracle serves a
            # public bucket's objects from its native address, not the S3-compatible one.
            "custom_domain": env.str("OBJECT_STORAGE_PUBLIC_DOMAIN"),
            # Oracle's S3-compatible endpoint takes the bucket in the path, not the host name.
            "addressing_style": "path",
            "signature_version": "s3v4",
            "querystring_auth": False,
            "file_overwrite": False,
            "default_acl": None,
        },
    },
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Mail goes out through Oracle Email Delivery over SMTP, with Django's own sender. The From
# address must be an approved sender on a verified email domain.
EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = env.str("EMAIL_HOST")
EMAIL_PORT = env.int("EMAIL_PORT")
EMAIL_HOST_USER = env.str("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env.str("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 20
DEFAULT_FROM_EMAIL = env.str("EMAIL_FROM")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
# Who is emailed when the server hits an error.
ADMINS = env.list("DJANGO_ADMINS")
