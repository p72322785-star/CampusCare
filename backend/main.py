
import os
import sqlite3
import jwt

from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.database import initialize_database, get_connection

from backend.schemas import (
    StudentRegister,
    UserLogin,
    TokenResponse,
    ComplaintCreate,
    ComplaintStatusUpdate,
)

from backend.auth import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
)

from backend.classifier import classify_complaint


security = HTTPBearer(auto_error=False)

ALLOWED_STATUSES = {
    "Pending",
    "In Progress",
    "Resolved",
    "Rejected"
}


# ==========================================
# PREDEFINED TEACHER ACCOUNT
# ==========================================

def create_default_teacher():

    email = os.getenv(
        "CAMPUSCARE_TEACHER_EMAIL", ""
    ).strip().lower()

    password = os.getenv(
        "CAMPUSCARE_TEACHER_PASSWORD", ""
    )

    full_name = os.getenv(
        "CAMPUSCARE_TEACHER_NAME",
        "CampusCare Teacher"
    ).strip()

    if not email or not password:
        print("Default teacher credentials not configured.")
        return

    connection = get_connection()

    try:

        existing = connection.execute("""
            SELECT id, role
            FROM users
            WHERE lower(email) = ?
        """, (email,)).fetchone()

        if existing:

            if existing["role"] in ["teacher", "admin"]:
                print("Default teacher account already exists.")
            else:
                print(
                    "Teacher email is already registered "
                    "as a student. Choose another email."
                )

            return

        connection.execute("""
            INSERT INTO users (
                full_name,
                roll_number,
                email,
                department,
                year,
                hashed_password,
                role
            )
            VALUES (?, NULL, ?, 'Administration', NULL, ?, 'teacher')
        """, (
            full_name,
            email,
            hash_password(password)
        ))

        connection.commit()

        print("Default teacher account created successfully!")

    finally:
        connection.close()


# ==========================================
# AUTOMATIC COMPLAINT ESCALATION
# ==========================================

def automatic_escalation():

    connection = get_connection()

    try:

        connection.execute("""
            UPDATE complaints
            SET escalated = 1,
                escalated_at = CURRENT_TIMESTAMP
            WHERE status = 'Pending'
            AND escalated = 0
            AND created_at <= datetime('now', '-24 hours')
        """)

        connection.commit()

    finally:
        connection.close()


# ==========================================
# APPLICATION STARTUP
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    initialize_database()

    # Create predefined teacher if configured
    create_default_teacher()

    scheduler = BackgroundScheduler()

    scheduler.add_job(
        automatic_escalation,
        "interval",
        minutes=1,
        id="complaint_escalation",
        replace_existing=True
    )

    scheduler.start()

    print("CampusCare automatic escalation scheduler started!")

    yield

    scheduler.shutdown()

    print("CampusCare scheduler stopped!")


app = FastAPI(
    title="CampusCare API",
    description="College Complaint Management System",
    version="1.0.0",
    lifespan=lifespan
)


# ==========================================
# FRONTEND CONNECTION
# ==========================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ==========================================
# AUTHENTICATION
# ==========================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required"
        )

    try:

        payload = decode_access_token(
            credentials.credentials
        )

        user_id = int(payload["sub"])

    except (
        jwt.InvalidTokenError,
        KeyError,
        TypeError,
        ValueError
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    connection = get_connection()

    try:

        user = connection.execute("""
            SELECT
                id,
                full_name,
                roll_number,
                email,
                department,
                year,
                role
            FROM users
            WHERE id = ?
        """, (user_id,)).fetchone()

    finally:
        connection.close()

    if user is None:

        raise HTTPException(
            status_code=401,
            detail="User account not found"
        )

    return dict(user)


# ==========================================
# TEACHER / ADMIN ACCESS
# ==========================================

def require_staff(current_user=Depends(get_current_user)):

    if current_user["role"] not in ["teacher", "admin"]:

        raise HTTPException(
            status_code=403,
            detail="Teacher or admin access required"
        )

    return current_user


# ==========================================
# STUDENT ACCESS
# ==========================================

def require_student(current_user=Depends(get_current_user)):

    if current_user["role"] != "student":

        raise HTTPException(
            status_code=403,
            detail="Student access required"
        )

    return current_user


# ==========================================
# HOME AND HEALTH
# ==========================================

@app.get("/")
def home():

    return {
        "message": "Welcome to CampusCare API"
    }


@app.get("/health")
def health():

    return {
        "status": "healthy"
    }


# ==========================================
# STUDENT REGISTRATION
# ==========================================

@app.post("/auth/register")
def register_student(student: StudentRegister):

    connection = get_connection()

    try:

        cursor = connection.execute("""
            INSERT INTO users (
                full_name,
                roll_number,
                email,
                department,
                year,
                hashed_password,
                role
            )
            VALUES (?, ?, ?, ?, ?, ?, 'student')
        """, (
            student.full_name.strip(),
            student.roll_number.strip(),
            str(student.email).lower(),
            student.department.strip(),
            student.year,
            hash_password(student.password)
        ))

        connection.commit()

        return {
            "message": "Student registered successfully",
            "user_id": cursor.lastrowid
        }

    except sqlite3.IntegrityError:

        raise HTTPException(
            status_code=400,
            detail="Roll number or email already registered"
        )

    finally:
        connection.close()


# ==========================================
# LOGIN
# ==========================================

@app.post("/auth/login", response_model=TokenResponse)
def login_user(user: UserLogin):

    identifier = user.identifier.strip()

    connection = get_connection()

    try:

        account = connection.execute("""
            SELECT *
            FROM users
            WHERE lower(email) = lower(?)
            OR lower(roll_number) = lower(?)
        """, (
            identifier,
            identifier
        )).fetchone()

    finally:
        connection.close()

    if account is None or not verify_password(
        user.password,
        account["hashed_password"]
    ):

        raise HTTPException(
            status_code=401,
            detail="Invalid login credentials"
        )

    token = create_access_token(
        account["id"],
        account["role"]
    )

    return {
        "access_token": token,
        "token_type": "bearer"
    }


# ==========================================
# CURRENT USER PROFILE
# ==========================================

@app.get("/auth/me")
def my_profile(current_user=Depends(get_current_user)):

    return current_user


# ==========================================
# SUBMIT COMPLAINT
# ==========================================

@app.post("/complaints")
def create_complaint(
    complaint: ComplaintCreate,
    current_user=Depends(require_student)
):

    category, priority = classify_complaint(
        complaint.description
    )

    connection = get_connection()

    try:

        cursor = connection.execute("""
            INSERT INTO complaints (
                student_name,
                department,
                description,
                category,
                priority,
                status,
                student_id
            )
            VALUES (?, ?, ?, ?, ?, 'Pending', ?)
        """, (
            current_user["full_name"],
            current_user["department"] or "Not specified",
            complaint.description.strip(),
            category,
            priority,
            current_user["id"]
        ))

        connection.commit()

        return {
            "message": "Complaint submitted successfully",
            "complaint_id": cursor.lastrowid,
            "category": category,
            "priority": priority
        }

    finally:
        connection.close()


# ==========================================
# VIEW COMPLAINTS
# ==========================================

@app.get("/complaints")
def get_complaints(current_user=Depends(get_current_user)):

    connection = get_connection()

    try:

        if current_user["role"] == "student":

            rows = connection.execute("""
                SELECT *
                FROM complaints
                WHERE student_id = ?
                ORDER BY created_at DESC
            """, (
                current_user["id"],
            )).fetchall()

        else:

            rows = connection.execute("""
                SELECT *
                FROM complaints
                ORDER BY created_at DESC
            """).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


# ==========================================
# VIEW SINGLE COMPLAINT
# ==========================================

@app.get("/complaints/{complaint_id}")
def get_single_complaint(
    complaint_id: int,
    current_user=Depends(get_current_user)
):

    connection = get_connection()

    try:

        complaint = connection.execute("""
            SELECT *
            FROM complaints
            WHERE id = ?
        """, (
            complaint_id,
        )).fetchone()

        if complaint is None:

            raise HTTPException(
                status_code=404,
                detail="Complaint not found"
            )

        if (
            current_user["role"] == "student"
            and complaint["student_id"] != current_user["id"]
        ):

            raise HTTPException(
                status_code=403,
                detail="Access denied"
            )

        return dict(complaint)

    finally:
        connection.close()


# ==========================================
# UPDATE COMPLAINT STATUS
# TEACHER / ADMIN ONLY
# ==========================================

@app.put("/complaints/{complaint_id}/status")
def update_status(
    complaint_id: int,
    update: ComplaintStatusUpdate,
    current_user=Depends(require_staff)
):

    new_status = update.status.strip()

    if new_status not in ALLOWED_STATUSES:

        raise HTTPException(
            status_code=400,
            detail="Invalid complaint status"
        )

    connection = get_connection()

    try:

        complaint = connection.execute("""
            SELECT status
            FROM complaints
            WHERE id = ?
        """, (
            complaint_id,
        )).fetchone()

        if complaint is None:

            raise HTTPException(
                status_code=404,
                detail="Complaint not found"
            )

        old_status = complaint["status"]

        connection.execute("""
            UPDATE complaints
            SET status = ?
            WHERE id = ?
        """, (
            new_status,
            complaint_id
        ))

        connection.execute("""
            INSERT INTO audit_logs (
                complaint_id,
                old_status,
                new_status,
                changed_by
            )
            VALUES (?, ?, ?, ?)
        """, (
            complaint_id,
            old_status,
            new_status,
            current_user["id"]
        ))

        connection.commit()

        return {
            "message": "Complaint status updated successfully",
            "complaint_id": complaint_id,
            "old_status": old_status,
            "new_status": new_status
        }

    finally:
        connection.close()


# ==========================================
# AUDIT LOGS
# TEACHER / ADMIN ONLY
# ==========================================

@app.get("/audit-logs")
def get_audit_logs(current_user=Depends(require_staff)):

    connection = get_connection()

    try:

        rows = connection.execute("""
            SELECT
                audit_logs.*,
                complaints.student_name,
                complaints.department
            FROM audit_logs
            LEFT JOIN complaints
                ON complaints.id = audit_logs.complaint_id
            ORDER BY audit_logs.changed_at DESC
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


# ==========================================
# STUDENT NOTIFICATIONS
# ==========================================

@app.get("/notifications/me")
def get_my_notifications(current_user=Depends(require_student)):

    connection = get_connection()

    try:

        rows = connection.execute("""
            SELECT
                audit_logs.id,
                audit_logs.complaint_id,
                audit_logs.old_status,
                audit_logs.new_status,
                audit_logs.changed_at,
                complaints.description,
                complaints.category
            FROM audit_logs
            JOIN complaints
                ON complaints.id = audit_logs.complaint_id
            WHERE complaints.student_id = ?
            ORDER BY audit_logs.changed_at DESC
        """, (
            current_user["id"],
        )).fetchall()

        notifications = []

        for row in rows:

            item = dict(row)

            item["message"] = (
                f"Your complaint #{item['complaint_id']} "
                f"status changed from {item['old_status']} "
                f"to {item['new_status']}."
            )

            notifications.append(item)

        return notifications

    finally:
        connection.close()


# ==========================================
# COMPLAINT STATUS TIMELINE
# ==========================================

@app.get("/complaints/{complaint_id}/timeline")
def get_complaint_timeline(
    complaint_id: int,
    current_user=Depends(get_current_user)
):

    connection = get_connection()

    try:

        complaint = connection.execute("""
            SELECT id, student_id
            FROM complaints
            WHERE id = ?
        """, (
            complaint_id,
        )).fetchone()

        if complaint is None:

            raise HTTPException(
                status_code=404,
                detail="Complaint not found"
            )

        if (
            current_user["role"] == "student"
            and complaint["student_id"] != current_user["id"]
        ):

            raise HTTPException(
                status_code=403,
                detail="Access denied"
            )

        rows = connection.execute("""
            SELECT
                id,
                complaint_id,
                old_status,
                new_status,
                changed_by,
                changed_at
            FROM audit_logs
            WHERE complaint_id = ?
            ORDER BY changed_at ASC, id ASC
        """, (
            complaint_id,
        )).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


# ==========================================
# COMPLAINT ANALYTICS
# TEACHER / ADMIN ONLY
# ==========================================

@app.get("/analytics")
def get_analytics(current_user=Depends(require_staff)):

    connection = get_connection()

    try:

        status_rows = connection.execute("""
            SELECT status, COUNT(*) AS count
            FROM complaints
            GROUP BY status
            ORDER BY status
        """).fetchall()

        category_rows = connection.execute("""
            SELECT
                COALESCE(category, 'Uncategorized') AS category,
                COUNT(*) AS count
            FROM complaints
            GROUP BY category
            ORDER BY count DESC
        """).fetchall()

        return {
            "status_breakdown": [
                dict(row) for row in status_rows
            ],
            "category_breakdown": [
                dict(row) for row in category_rows
            ]
        }

    finally:
        connection.close()


# ==========================================
# MANUAL ESCALATION CHECK
# TEACHER / ADMIN ONLY
# ==========================================

@app.post("/escalate-complaints")
def escalate_complaints(current_user=Depends(require_staff)):

    automatic_escalation()

    connection = get_connection()

    try:

        rows = connection.execute("""
            SELECT *
            FROM complaints
            WHERE escalated = 1
            ORDER BY escalated_at DESC
        """).fetchall()

        return {
            "message": "Complaint escalation check completed",
            "escalated_complaints": [
                dict(row) for row in rows
            ]
        }

    finally:
        connection.close()


# ==========================================
# STUDENT STATISTICS
# ==========================================

@app.get("/stats/me")
def student_stats(current_user=Depends(require_student)):

    connection = get_connection()

    try:

        result = connection.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(
                    CASE WHEN status = 'Pending'
                    THEN 1 ELSE 0 END
                ) AS pending,
                SUM(
                    CASE WHEN status = 'In Progress'
                    THEN 1 ELSE 0 END
                ) AS in_progress,
                SUM(
                    CASE WHEN status = 'Resolved'
                    THEN 1 ELSE 0 END
                ) AS resolved,
                SUM(
                    CASE WHEN escalated = 1
                    THEN 1 ELSE 0 END
                ) AS escalated
            FROM complaints
            WHERE student_id = ?
        """, (
            current_user["id"],
        )).fetchone()

        return {
            key: value or 0
            for key, value in dict(result).items()
        }

    finally:
        connection.close()


# ==========================================
# OVERALL STATISTICS
# TEACHER / ADMIN ONLY
# ==========================================

@app.get("/stats")
def overall_stats(current_user=Depends(require_staff)):

    connection = get_connection()

    try:

        result = connection.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(
                    CASE WHEN status = 'Pending'
                    THEN 1 ELSE 0 END
                ) AS pending,
                SUM(
                    CASE WHEN status = 'In Progress'
                    THEN 1 ELSE 0 END
                ) AS in_progress,
                SUM(
                    CASE WHEN status = 'Resolved'
                    THEN 1 ELSE 0 END
                ) AS resolved,
                SUM(
                    CASE WHEN escalated = 1
                    THEN 1 ELSE 0 END
                ) AS escalated
            FROM complaints
        """).fetchone()

        return {
            key: value or 0
            for key, value in dict(result).items()
        }

    finally:
        connection.close()
