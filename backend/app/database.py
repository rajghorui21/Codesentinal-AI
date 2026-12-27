import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, Column, String, Text, Integer, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Session

load_dotenv()
url = os.getenv("DATABASE_URL") or "sqlite:///./codesentinel.db"
engine = create_engine(url, pool_pre_ping=True)


class Base(DeclarativeBase):
    pass


class Review(Base):
    __tablename__ = "reviews"
    id = Column(String(36), primary_key=True)
    payload = Column(Text, nullable=False)


class Repository(Base):
    __tablename__ = "repositories"
    name = Column(String(200), primary_key=True)
    github_id = Column(String(30), nullable=False, unique=True)
    installation = Column(String(30), nullable=False)


class Job(Base):
    __tablename__ = "jobs"
    id = Column(String(64), primary_key=True)
    repository = Column(ForeignKey("repositories.name"), nullable=False)
    number = Column(Integer, nullable=False)
    sha = Column(String(64), nullable=False)
    attempts = Column(Integer, nullable=False, server_default="1")
    updated = Column(Integer, nullable=False, server_default="0")
    status = Column(String(40), nullable=False)
    review_id = Column(ForeignKey("reviews.id"))


class Publication(Base):
    __tablename__ = "publications"
    review_id = Column(ForeignKey("reviews.id"), primary_key=True)
    status = Column(String(30), nullable=False)
    url = Column(Text)
    updated = Column(Integer, nullable=False, server_default="0")


def session():
    return Session(engine, expire_on_commit=False)
