from contextlib import asynccontextmanager
from fastapi import FastAPI
from backend.database import initialize_database
from fastapi import HTTPException
from backend.schemas import ComplaintCreate
from backend.database import get_connection

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="CampusCare API",
    description="Campus Complaint Follow-up Agent",
    version="1.0.0",
    lifespan=lifespan
)


@app.get("/")
def home():
    return {
        "message": "Welcome to CampusCare!",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/database-check")
def database_check():
    return {"message": "Complaint database initialized successfully"}
@app.post("/complaints")
def create_complaint(complaint: ComplaintCreate):

    connection = get_connection()

    cursor = connection.execute(
        """
        INSERT INTO complaints (student_name, department, description)
        VALUES (?, ?, ?)
        """,
        (
            complaint.student_name,
            complaint.department,
            complaint.description
        )
    )

    connection.commit()

    complaint_id = cursor.lastrowid

    connection.close()

    return {
        "message": "Complaint submitted successfully",
        "ticket_id": complaint_id,
        "status": "Pending"
    }