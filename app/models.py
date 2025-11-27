"""SQLAlchemy модели для CRM."""
from datetime import datetime
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    Float,
    DateTime,
    ForeignKey,
    Enum as SQLEnum,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
import enum

from app.database import Base


class ContactStatus(str, enum.Enum):
    """Статус обращения."""
    ACTIVE = "active"  # Активное обращение - учитывается в нагрузке
    CLOSED = "closed"  # Закрытое обращение - не учитывается в нагрузке


class Operator(Base):
    """Оператор, обрабатывающий обращения лидов."""
    __tablename__ = "operators"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True)
    is_active = Column(Boolean, default=True, nullable=False)
    max_load = Column(Integer, nullable=False, default=10)  # Максимум активных обращений

    # Связи
    source_weights = relationship("SourceOperatorWeight", back_populates="operator", cascade="all, delete-orphan")
    contacts = relationship("Contact", back_populates="operator")

    def __repr__(self):
        return f"<Operator(id={self.id}, name='{self.name}', active={self.is_active}, max_load={self.max_load})>"


class Source(Base):
    """Источник обращений (бот, канал)."""
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True)
    description = Column(String, nullable=True)

    # Связи
    operator_weights = relationship("SourceOperatorWeight", back_populates="source", cascade="all, delete-orphan")
    contacts = relationship("Contact", back_populates="source")

    def __repr__(self):
        return f"<Source(id={self.id}, name='{self.name}')>"


class SourceOperatorWeight(Base):
    """Настройка весов операторов для каждого источника."""
    __tablename__ = "source_operator_weights"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=False)
    weight = Column(Integer, nullable=False, default=1)  # Вес/компетенция по этому источнику

    # Связи
    source = relationship("Source", back_populates="operator_weights")
    operator = relationship("Operator", back_populates="source_weights")

    # Уникальное ограничение: один оператор может быть назначен на источник только один раз
    __table_args__ = (
        UniqueConstraint("source_id", "operator_id", name="uq_source_operator"),
    )

    def __repr__(self):
        return f"<SourceOperatorWeight(source_id={self.source_id}, operator_id={self.operator_id}, weight={self.weight})>"


class Lead(Base):
    """Лид (клиент) - может обращаться через разные источники."""
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String, unique=True, nullable=True, index=True)  # Внешний ID
    phone = Column(String, unique=True, nullable=True, index=True)  # Телефон
    email = Column(String, unique=True, nullable=True, index=True)  # Email
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Связи
    contacts = relationship("Contact", back_populates="lead")

    def __repr__(self):
        return f"<Lead(id={self.id}, external_id='{self.external_id}', phone='{self.phone}')>"


class Contact(Base):
    """Обращение лида через определенный источник."""
    __tablename__ = "contacts"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True)  # Может быть null
    status = Column(SQLEnum(ContactStatus), default=ContactStatus.ACTIVE, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    closed_at = Column(DateTime, nullable=True)

    # Связи
    lead = relationship("Lead", back_populates="contacts")
    source = relationship("Source", back_populates="contacts")
    operator = relationship("Operator", back_populates="contacts")

    def __repr__(self):
        return f"<Contact(id={self.id}, lead_id={self.lead_id}, source_id={self.source_id}, operator_id={self.operator_id}, status={self.status})>"
