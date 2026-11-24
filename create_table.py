from backend.database.connection import Base, engine

from backend.models.users import User
from backend.models.trip import Trip
from backend.models.itinerary import Itinerary


Base.metadata.create_all(bind=engine)

print("Database tables created successfully")