from sqlalchemy import Column,Integer,String,Date,ForeignKey
from backend.database.connection import Base

class Trip(Base):
    __tablename__ = "trips"
    id = Column(Integer,primary_key=True,index=True)
    destination = Column(String,nullable=False)
    start_date=Column(Date,nullable=False)
    end_date = Column(Date,nullable=False)
    budget = Column(Integer,nullable=False)
    user_id = Column(Integer,ForeignKey("users.id"),nullable=False)
