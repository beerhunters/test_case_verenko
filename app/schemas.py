"""Pydantic схемы для валидации данных."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict

from app.models import ContactStatus


# ==================== Operator Schemas ====================

class OperatorCreate(BaseModel):
    """Схема для создания оператора."""
    name: str = Field(..., min_length=1, max_length=100, description="Имя оператора")
    is_active: bool = Field(default=True, description="Активен ли оператор")
    max_load: int = Field(default=10, ge=1, description="Максимум активных обращений")


class OperatorUpdate(BaseModel):
    """Схема для обновления оператора."""
    is_active: Optional[bool] = Field(None, description="Активен ли оператор")
    max_load: Optional[int] = Field(None, ge=1, description="Максимум активных обращений")


class OperatorResponse(BaseModel):
    """Схема ответа с данными оператора."""
    id: int
    name: str
    is_active: bool
    max_load: int

    model_config = ConfigDict(from_attributes=True)


# ==================== Source Schemas ====================

class SourceCreate(BaseModel):
    """Схема для создания источника."""
    name: str = Field(..., min_length=1, max_length=100, description="Название источника")
    description: Optional[str] = Field(None, max_length=500, description="Описание источника")


class SourceUpdate(BaseModel):
    """Схема для обновления источника."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)


class SourceResponse(BaseModel):
    """Схема ответа с данными источника."""
    id: int
    name: str
    description: Optional[str]

    model_config = ConfigDict(from_attributes=True)


# ==================== Weight Schemas ====================

class WeightCreate(BaseModel):
    """Схема для назначения оператора на источник."""
    operator_id: int = Field(..., gt=0, description="ID оператора")
    weight: int = Field(default=1, ge=1, description="Вес/компетенция")


class WeightUpdate(BaseModel):
    """Схема для обновления веса оператора."""
    weight: int = Field(..., ge=1, description="Новый вес")


class WeightResponse(BaseModel):
    """Схема ответа с данными веса."""
    id: int
    source_id: int
    operator_id: int
    weight: int

    model_config = ConfigDict(from_attributes=True)


class WeightWithOperator(WeightResponse):
    """Вес вместе с данными оператора."""
    operator: OperatorResponse

    model_config = ConfigDict(from_attributes=True)


# ==================== Lead Schemas ====================

class LeadIdentifier(BaseModel):
    """Данные для идентификации лида."""
    external_id: Optional[str] = Field(None, max_length=100, description="Внешний ID")
    phone: Optional[str] = Field(None, max_length=20, description="Телефон")
    email: Optional[str] = Field(None, max_length=100, description="Email")

    def model_post_init(self, __context):
        """Валидация: хотя бы одно поле должно быть заполнено."""
        if not any([self.external_id, self.phone, self.email]):
            raise ValueError("Необходимо указать хотя бы один идентификатор: external_id, phone или email")


class LeadResponse(BaseModel):
    """Схема ответа с данными лида."""
    id: int
    external_id: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==================== Contact Schemas ====================

class ContactCreate(BaseModel):
    """Схема для создания обращения."""
    lead_data: LeadIdentifier = Field(..., description="Данные для идентификации лида")
    source_id: int = Field(..., gt=0, description="ID источника обращения")


class ContactResponse(BaseModel):
    """Схема ответа с данными обращения."""
    id: int
    lead_id: int
    source_id: int
    operator_id: Optional[int]
    status: ContactStatus
    created_at: datetime
    closed_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)


class ContactDetailResponse(ContactResponse):
    """Детальная информация об обращении с связанными объектами."""
    lead: LeadResponse
    source: SourceResponse
    operator: Optional[OperatorResponse]

    model_config = ConfigDict(from_attributes=True)


# ==================== Stats Schemas ====================

class OperatorStats(BaseModel):
    """Статистика по оператору."""
    operator: OperatorResponse
    active_contacts: int = Field(..., description="Количество активных обращений")
    total_contacts: int = Field(..., description="Всего обращений")


class SourceStats(BaseModel):
    """Статистика по источнику."""
    source: SourceResponse
    total_contacts: int = Field(..., description="Всего обращений")
    operators: List[WeightWithOperator] = Field(default_factory=list, description="Операторы с весами")


class LeadWithContacts(LeadResponse):
    """Лид со всеми его обращениями."""
    contacts: List[ContactResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
