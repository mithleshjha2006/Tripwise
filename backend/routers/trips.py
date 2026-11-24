from fastapi import APIRouter,FastAPI,Depends,HTTPException
from sqlalchemy.orm import Session
from backend.models.trip import Trip
from backend.schemas.trips import TripCreate
from backend.core.dependencies import get_current_user
from backend.database.connection import get_db
from backend.models.users import User
router = APIRouter(prefix="/trips",tags=["Trips"])

@router.post("/")
def add_trips(trip_data:TripCreate,db:Session=Depends(get_db),current_user:User=Depends(get_current_user)):
    new_user = Trip(
        user_id = current_user.id,
        destination=trip_data.destination,
        start_date=trip_data.start_date,
        end_date=trip_data.end_date,
        budget=trip_data.budget
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@router.get("/")
def get_trips(db: Session=Depends(get_db),current_user:User=Depends(get_current_user)):
    return db.query(Trip).filter(Trip.user_id ==current_user.id).all()


@router.get("/{trip_id}")
def fetch_trip(trip_id:int,db:Session=Depends(get_db),current_user:User=Depends(get_current_user)):
    trip = db.query(Trip).filter(
    Trip.id == trip_id,
    Trip.user_id == current_user.id
).first()
    if trip is None:
        raise HTTPException(
            status_code=404,
            detail="Trip detail dosen't exist"
        )
    return trip

@router.put("/{trip_id}")
def update_trips(trip_id:int,trip_data:TripCreate,db:Session=Depends(get_db),current_user:User=Depends(get_current_user)):
    trip = db.query(Trip).filter(
    Trip.id == trip_id,
    Trip.user_id == current_user.id
).first()
    if trip is None:
        raise HTTPException(
            status_code=404,
            detail="Trip not found"
    )
    trip.destination=trip_data.destination
    trip.start_date=trip_data.start_date
    trip.end_date=trip_data.end_date
    trip.budget=trip_data.budget
    db.commit()
    db.refresh(trip)
    return trip

@router.delete("/{trip_id}")
def delete_trip(trip_id:int,db:Session=Depends(get_db),current_user:User=Depends(get_current_user)):
    trip = db.query(Trip).filter(
    Trip.id == trip_id,
    Trip.user_id == current_user.id
).first()
    if trip is None:
        raise HTTPException(
            status_code=404,
            detail="Trip detail dosen't exist"
        )
    db.delete(trip)
    db.commit()
    return{
        "message":"deleted"
    }