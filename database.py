from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, ForeignKey, Time, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import config

engine = create_engine(config.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True)
    full_name = Column(String(100))
    phone = Column(String(20))
    email = Column(String(100))
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)
    
    appointments = relationship('Appointment', back_populates='user')

class Barber(Base):
    __tablename__ = 'barbers'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100))
    photo_url = Column(String(500), nullable=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)
    
    appointments = relationship('Appointment', back_populates='barber')
    schedule = relationship('Schedule', back_populates='barber')

class Service(Base):
    __tablename__ = 'services'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100))
    price = Column(Integer)
    duration = Column(Integer)  # в минутах
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)
    
    appointments = relationship('Appointment', back_populates='service')

class Schedule(Base):
    __tablename__ = 'schedules'
    
    id = Column(Integer, primary_key=True)
    barber_id = Column(Integer, ForeignKey('barbers.id'))
    day_of_week = Column(Integer)  # 0-6 (пн-вс)
    start_time = Column(Time)
    end_time = Column(Time)
    is_working = Column(Boolean, default=True)
    
    barber = relationship('Barber', back_populates='schedule')

class Appointment(Base):
    __tablename__ = 'appointments'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'))
    barber_id = Column(Integer, ForeignKey('barbers.id'))
    service_id = Column(Integer, ForeignKey('services.id'))
    date = Column(DateTime)
    status = Column(String(20), default='pending')  # pending, confirmed, cancelled, completed
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.now)
    
    user = relationship('User', back_populates='appointments')
    barber = relationship('Barber', back_populates='appointments')
    service = relationship('Service', back_populates='appointments')

# Создание таблиц
def init_db():
    Base.metadata.create_all(engine)