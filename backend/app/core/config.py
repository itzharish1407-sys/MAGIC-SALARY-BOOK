import os
from datetime import timezone, timedelta

APP_NAME = os.getenv("APP_NAME", "Magic Salary Book")
APP_VERSION = "1.0.0"

# Database URL: SQLite for local dev, PostgreSQL for production
# Example Postgres: postgresql://user:password@localhost:5432/magic_salary_book
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_SQLITE = f"sqlite:///{os.path.join(BASE_DIR, '..', 'database', 'magic_salary_book.db')}"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_SQLITE)

# Security
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-change-this-secret-key-in-production-magic-salary-book-2026")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))  # 12 hours

# Business timezone (default Asia/Kolkata = UTC+05:30)
BUSINESS_TIMEZONE = os.getenv("BUSINESS_TIMEZONE", "Asia/Kolkata")
IST_OFFSET = timedelta(hours=5, minutes=30)
IST_TZ = timezone(IST_OFFSET, name="IST")

# WebAuthn configuration
WEBAUTHN_RP_ID = os.getenv("WEBAUTHN_RP_ID", "localhost")
WEBAUTHN_RP_NAME = os.getenv("WEBAUTHN_RP_NAME", "Magic Salary Book Attendance")
WEBAUTHN_ORIGIN = os.getenv("WEBAUTHN_ORIGIN", "http://localhost:5173")

# Uploads directory
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
