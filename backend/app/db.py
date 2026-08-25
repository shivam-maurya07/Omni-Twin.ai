from __future__ import annotations

import datetime as dt

from sqlalchemy import Column, DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DB_PATH

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class StationConfig(Base):
    __tablename__ = "stations"
    id = Column(Integer, primary_key=True)
    sid = Column(String, unique=True)
    name = Column(String)
    type = Column(String)
    has_physical_sensor = Column(Integer)  # deprecated, kept for backward compat; see sensor_tier
    sensor_tier = Column(String, default="full")


class AlertRecord(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True, autoincrement=True)
    severity = Column(String)
    title = Column(String)
    station = Column(String, nullable=True)
    tick = Column(Integer)
    message = Column(String)
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class InterventionRecordDB(Base):
    __tablename__ = "interventions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    action = Column(String)
    target = Column(String)
    tick = Column(Integer)
    description = Column(String)
    bottleneck_before = Column(Float, nullable=True)
    bottleneck_after = Column(Float, nullable=True)
    defect_before = Column(Float, nullable=True)
    defect_after = Column(Float, nullable=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class ScenarioEvent(Base):
    __tablename__ = "scenario_events"
    id = Column(Integer, primary_key=True, autoincrement=True)
    scenario = Column(String)
    target = Column(String, nullable=True)
    tick = Column(Integer)
    created_at = Column(DateTime, default=dt.datetime.utcnow)


class TelemetrySnapshot(Base):
    __tablename__ = "telemetry_snapshots"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tick = Column(Integer)
    station = Column(String)
    temperature = Column(Float, nullable=True)
    torque = Column(Float, nullable=True)
    vibration = Column(Float, nullable=True)
    cycle_time = Column(Float)
    queue_length = Column(Integer)
    health = Column(Float)
    defect_probability = Column(Float)
    bottleneck_probability = Column(Float)
    created_at = Column(DateTime, default=dt.datetime.utcnow)


def init_db() -> None:
    Base.metadata.create_all(engine)


def get_session() -> Session:
    return SessionLocal()
