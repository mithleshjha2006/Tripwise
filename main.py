from fastapi import FastAPI,Depends
from fastapi.middleware.cors import CORSMiddleware
from backend.routers.trips import router
from backend.routers.users import user_router
from backend.routers.agent import agent_router
from backend.database.connection import get_db
from sqlalchemy.orm import Session

app = FastAPI(
    title="TripWise API",
    description="AI-powered travel planning backend",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(router)

app.include_router(user_router)

app.include_router(agent_router)

@app.get("/")
def home():
    return {"message": "Welcome to TripWise"}

@app.get("/health")
def health_check():
    return {"status": "healthy"}

@app.get("/check_db")

def check_db(db:Session = Depends(get_db)):
    return {
        "message":"db connected."
    }
