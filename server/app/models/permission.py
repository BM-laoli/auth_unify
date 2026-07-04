from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, UniqueConstraint, func

from app.database import Base


class Permission(Base):
    __tablename__ = "permissions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    system_key = Column(String(100), nullable=False)
    access_level = Column(String(255), nullable=False, default="read")
    created_at = Column(DateTime, server_default=func.now())

    __table_args__ = (UniqueConstraint("user_id", "system_key"),)
