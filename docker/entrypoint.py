"""Resolve file-injected secrets, reject placeholder production config, then exec."""
import os
import sys
from pathlib import Path

for name in ("DJANGO_SECRET_KEY", "MYSQL_PASSWORD", "EMAIL_HOST_PASSWORD"):
    if os.environ.get(f"{name}_FILE"):
        os.environ[name] = Path(os.environ[f"{name}_FILE"]).read_text().strip()

# Keep the interpretation identical to Django settings; "1" is not a debug bypass.
if os.environ.get("DJANGO_DEBUG", "False").lower() != "true":
    for name in ("DJANGO_SECRET_KEY", "MYSQL_PASSWORD", "DJANGO_ALLOWED_HOSTS"):
        value = os.environ.get(name, "")
        if not value or "replace" in value.lower() or "development" in value.lower():
            raise SystemExit(f"Refusing production startup: configure {name}")
    if len(os.environ["DJANGO_SECRET_KEY"]) < 50:
        raise SystemExit("Refusing production startup: DJANGO_SECRET_KEY must have at least 50 characters")

os.execvp(sys.argv[1], sys.argv[1:])
