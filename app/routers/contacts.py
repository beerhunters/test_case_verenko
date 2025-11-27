"""API эндпоинты для регистрации и управления обращениями."""
from typing import List
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import Contact, Lead, Source, ContactStatus
from app.schemas import ContactCreate, ContactResponse, ContactDetailResponse
from app.services.distribution import DistributionService

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.post("/", response_model=ContactDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_contact(
    contact_data: ContactCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Зарегистрировать новое обращение лида.

    Алгоритм:
    1. Найти или создать лида по идентификатору
    2. Проверить существование источника
    3. Выбрать оператора с помощью алгоритма распределения
    4. Если нет доступных операторов - вернуть 409 ошибку
    5. Создать обращение

    Args:
        contact_data: Данные обращения (лид + источник)
        db: Сессия базы данных

    Returns:
        Созданное обращение с детальной информацией

    Raises:
        HTTPException 404: Если источник не найден
        HTTPException 409: Если нет доступных операторов
    """
    # 1. Найти или создать лида
    lead = await _find_or_create_lead(db, contact_data.lead_data)

    # 2. Проверить существование источника
    source_query = select(Source).where(Source.id == contact_data.source_id)
    source_result = await db.execute(source_query)
    source = source_result.scalar_one_or_none()

    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Источник с ID {contact_data.source_id} не найден",
        )

    # 3. Выбрать оператора
    operator_id = await DistributionService.select_operator(db, contact_data.source_id)

    if operator_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Нет доступных операторов для обработки обращения. "
                   "Все операторы неактивны или перегружены.",
        )

    # 4. Создать обращение
    contact = Contact(
        lead_id=lead.id,
        source_id=contact_data.source_id,
        operator_id=operator_id,
        status=ContactStatus.ACTIVE,
    )
    db.add(contact)
    await db.commit()

    # 5. Загрузить связанные данные для ответа
    await db.refresh(contact)
    query = (
        select(Contact)
        .where(Contact.id == contact.id)
        .options(
            selectinload(Contact.lead),
            selectinload(Contact.source),
            selectinload(Contact.operator),
        )
    )
    result = await db.execute(query)
    contact_with_relations = result.scalar_one()

    return contact_with_relations


@router.get("/", response_model=List[ContactDetailResponse])
async def list_contacts(
    db: AsyncSession = Depends(get_db),
):
    """
    Получить список всех обращений.

    Args:
        db: Сессия базы данных

    Returns:
        Список обращений с детальной информацией
    """
    query = (
        select(Contact)
        .options(
            selectinload(Contact.lead),
            selectinload(Contact.source),
            selectinload(Contact.operator),
        )
        .order_by(Contact.created_at.desc())
    )
    result = await db.execute(query)
    contacts = result.scalars().all()

    return contacts


@router.get("/{contact_id}", response_model=ContactDetailResponse)
async def get_contact(
    contact_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Получить обращение по ID.

    Args:
        contact_id: ID обращения
        db: Сессия базы данных

    Returns:
        Детальная информация об обращении

    Raises:
        HTTPException 404: Если обращение не найдено
    """
    query = (
        select(Contact)
        .where(Contact.id == contact_id)
        .options(
            selectinload(Contact.lead),
            selectinload(Contact.source),
            selectinload(Contact.operator),
        )
    )
    result = await db.execute(query)
    contact = result.scalar_one_or_none()

    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Обращение с ID {contact_id} не найдено",
        )

    return contact


@router.patch("/{contact_id}/close", response_model=ContactResponse)
async def close_contact(
    contact_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Закрыть обращение (освобождает слот в нагрузке оператора).

    Args:
        contact_id: ID обращения
        db: Сессия базы данных

    Returns:
        Обновленное обращение

    Raises:
        HTTPException 404: Если обращение не найдено
        HTTPException 400: Если обращение уже закрыто
    """
    query = select(Contact).where(Contact.id == contact_id)
    result = await db.execute(query)
    contact = result.scalar_one_or_none()

    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Обращение с ID {contact_id} не найдено",
        )

    if contact.status == ContactStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Обращение уже закрыто",
        )

    contact.status = ContactStatus.CLOSED
    contact.closed_at = datetime.utcnow()

    await db.commit()
    await db.refresh(contact)

    return contact


async def _find_or_create_lead(db: AsyncSession, lead_data) -> Lead:
    """
    Найти существующего лида или создать нового.

    Поиск происходит по external_id, phone или email (в порядке приоритета).

    Args:
        db: Сессия базы данных
        lead_data: Данные для идентификации лида

    Returns:
        Найденный или созданный лид
    """
    # Строим условия поиска
    conditions = []
    if lead_data.external_id:
        conditions.append(Lead.external_id == lead_data.external_id)
    if lead_data.phone:
        conditions.append(Lead.phone == lead_data.phone)
    if lead_data.email:
        conditions.append(Lead.email == lead_data.email)

    # Ищем лида по любому из идентификаторов
    if conditions:
        query = select(Lead).where(or_(*conditions))
        result = await db.execute(query)
        existing_lead = result.scalar_one_or_none()

        if existing_lead:
            # Обновляем данные лида, если они изменились
            if lead_data.external_id and not existing_lead.external_id:
                existing_lead.external_id = lead_data.external_id
            if lead_data.phone and not existing_lead.phone:
                existing_lead.phone = lead_data.phone
            if lead_data.email and not existing_lead.email:
                existing_lead.email = lead_data.email

            await db.commit()
            await db.refresh(existing_lead)
            return existing_lead

    # Создаем нового лида
    new_lead = Lead(
        external_id=lead_data.external_id,
        phone=lead_data.phone,
        email=lead_data.email,
    )
    db.add(new_lead)
    await db.commit()
    await db.refresh(new_lead)

    return new_lead
