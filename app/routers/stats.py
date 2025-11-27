"""API эндпоинты для просмотра лидов и статистики."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import Lead, Contact, Operator, Source, SourceOperatorWeight, ContactStatus
from app.schemas import LeadWithContacts, OperatorStats, SourceStats, OperatorResponse, SourceResponse, WeightWithOperator

router = APIRouter(tags=["stats"])


@router.get("/leads", response_model=List[LeadWithContacts])
async def list_leads(
    db: AsyncSession = Depends(get_db),
):
    """
    Получить список всех лидов с их обращениями.

    Args:
        db: Сессия базы данных

    Returns:
        Список лидов с обращениями
    """
    query = (
        select(Lead)
        .options(selectinload(Lead.contacts))
        .order_by(Lead.created_at.desc())
    )
    result = await db.execute(query)
    leads = result.scalars().all()

    return leads


@router.get("/leads/{lead_id}", response_model=LeadWithContacts)
async def get_lead(
    lead_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Получить лида по ID со всеми его обращениями.

    Args:
        lead_id: ID лида
        db: Сессия базы данных

    Returns:
        Лид с обращениями

    Raises:
        HTTPException 404: Если лид не найден
    """
    query = (
        select(Lead)
        .where(Lead.id == lead_id)
        .options(selectinload(Lead.contacts))
    )
    result = await db.execute(query)
    lead = result.scalar_one_or_none()

    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Лид с ID {lead_id} не найден",
        )

    return lead


@router.get("/stats/operators", response_model=List[OperatorStats])
async def get_operators_stats(
    db: AsyncSession = Depends(get_db),
):
    """
    Получить статистику по операторам (нагрузка и общее количество обращений).

    Args:
        db: Сессия базы данных

    Returns:
        Список операторов со статистикой
    """
    # Получаем всех операторов
    operators_query = select(Operator).order_by(Operator.id)
    operators_result = await db.execute(operators_query)
    operators = operators_result.scalars().all()

    stats = []

    for operator in operators:
        # Считаем активные обращения
        active_query = select(func.count(Contact.id)).where(
            Contact.operator_id == operator.id,
            Contact.status == ContactStatus.ACTIVE,
        )
        active_result = await db.execute(active_query)
        active_count = active_result.scalar() or 0

        # Считаем все обращения
        total_query = select(func.count(Contact.id)).where(
            Contact.operator_id == operator.id,
        )
        total_result = await db.execute(total_query)
        total_count = total_result.scalar() or 0

        stats.append(
            OperatorStats(
                operator=OperatorResponse.model_validate(operator),
                active_contacts=active_count,
                total_contacts=total_count,
            )
        )

    return stats


@router.get("/stats/sources", response_model=List[SourceStats])
async def get_sources_stats(
    db: AsyncSession = Depends(get_db),
):
    """
    Получить статистику по источникам (количество обращений и распределение операторов).

    Args:
        db: Сессия базы данных

    Returns:
        Список источников со статистикой и операторами
    """
    # Получаем все источники
    sources_query = select(Source).order_by(Source.id)
    sources_result = await db.execute(sources_query)
    sources = sources_result.scalars().all()

    stats = []

    for source in sources:
        # Считаем все обращения по источнику
        total_query = select(func.count(Contact.id)).where(
            Contact.source_id == source.id,
        )
        total_result = await db.execute(total_query)
        total_count = total_result.scalar() or 0

        # Получаем операторов с весами для этого источника
        weights_query = (
            select(SourceOperatorWeight)
            .where(SourceOperatorWeight.source_id == source.id)
            .options(selectinload(SourceOperatorWeight.operator))
            .order_by(SourceOperatorWeight.weight.desc())
        )
        weights_result = await db.execute(weights_query)
        weights = weights_result.scalars().all()

        stats.append(
            SourceStats(
                source=SourceResponse.model_validate(source),
                total_contacts=total_count,
                operators=[WeightWithOperator.model_validate(w) for w in weights],
            )
        )

    return stats
