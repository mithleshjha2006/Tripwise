from pydantic import BaseModel
from datetime import date
class TripCreate(BaseModel):
    destination:str
    start_date:date
    end_date:date
    budget:int