
from fastapi import FastAPI

app = FastAPI(
    title="CampusCare API",
    description="Campus Complaint Follow-up Agent",
    version="1.0.0"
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
