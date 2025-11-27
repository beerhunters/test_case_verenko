"""API эндпоинты для управления источниками и настройки весов операторов."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import Source, SourceOperatorWeight, Operator
from app.schemas import (
    SourceCreate,
    SourceUpdate,
    SourceResponse,
    WeightCreate,
    WeightUpdate,
    WeightResponse,
    WeightWithOperator,
)

router = APIRouter(prefix="/sources", tags=["sources"])


@router.post("/", response_model=SourceResponse, status_code=status.HTTP_201_CREATED)
async def create_source(
    source_data: SourceCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Создать новый источник (бот).

    Args:
        source_data: Данные для создания источника
        db: Сессия базы данных

    Returns:
        Созданный источник

    Raises:
        HTTPException 400: Если источник с таким именем уже существует
    """
    # Проверяем уникальность имени
    query = select(Source).where(Source.name == source_data.name)
    result = await db.execute(query)
    existing = result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Источник с именем '{source_data.name}' уже существует",
        )

    # Создаем источник
    source = Source(**source_data.model_dump())
    db.add(source)
    await db.commit()
    await db.refresh(source)

    return source


@router.get("/", response_model=List[SourceResponse])
async def list_sources(
    db: AsyncSession = Depends(get_db),
):
    """
    Получить список всех источников.

    Args:
        db: Сессия базы данных

    Returns:
        Список источников
    """
    query = select(Source).order_by(Source.id)
    result = await db.execute(query)
    sources = result.scalars().all()

    return sources


@router.get("/{source_id}", response_model=SourceResponse)
async def get_source(
    source_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Получить источник по ID.

    Args:
        source_id: ID источника
        db: Сессия базы данных

    Returns:
        Данные источника

    Raises:
        HTTPException 404: Если источник не найден
    """
    query = select(Source).where(Source.id == source_id)
    result = await db.execute(query)
    source = result.scalar_one_or_none()

    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Источник с ID {source_id} не найден",
        )

    return source


@router.patch("/{source_id}", response_model=SourceResponse)
async def update_source(
    source_id: int,
    source_data: SourceUpdate,
    db: AsyncSession = Depends(get_db),
):
    """
    Обновить данные источника.

    Args:
        source_id: ID источника
        source_data: Данные для обновления
        db: Сессия базы данных

    Returns:
        Обновленный источник

    Raises:
        HTTPException 404: Если источник не найден
        HTTPException 400: Если новое имя уже занято
    """
    query = select(Source).where(Source.id == source_id)
    result = await db.execute(query)
    source = result.scalar_one_or_none()

    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Источник с ID {source_id} не найден",
        )

    # Проверяем уникальность имени, если оно изменяется
    update_data = source_data.model_dump(exclude_unset=True)
    if "name" in update_data and update_data["name"] != source.name:
        query = select(Source).where(Source.name == update_data["name"])
        result = await db.execute(query)
        existing = result.scalar_one_or_none()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Источник с именем '{update_data['name']}' уже существует",
            )

    # Обновляем поля
    for field, value in update_data.items():
        setattr(source, field, value)

    await db.commit()
    await db.refresh(source)

    return source


@router.post("/{source_id}/weights", response_model=WeightResponse, status_code=status.HTTP_201_CREATED)
async def add_or_update_weight(
    source_id: int,
    weight_data: WeightCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Назначить оператора на источник или обновить его вес.

    Args:
        source_id: ID источника
        weight_data: Данные веса (operator_id, weight)
        db: Сессия базы данных

    Returns:
        Созданная или обновленная запись веса

    Raises:
        HTTPException 404: Если источник или оператор не найден
    """
    # Проверяем существование источника
    source_query = select(Source).where(Source.id == source_id)
    source_result = await db.execute(source_query)
    source = source_result.scalar_one_or_none()

    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Источник с ID {source_id} не найден",
        )

    # Проверяем существование оператора
    operator_query = select(Operator).where(Operator.id == weight_data.operator_id)
    operator_result = await db.execute(operator_query)
    operator = operator_result.scalar_one_or_none()

    if not operator:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Оператор с ID {weight_data.operator_id} не найден",
        )

    # Проверяем, существует ли уже такая связь
    weight_query = select(SourceOperatorWeight).where(
        SourceOperatorWeight.source_id == source_id,
        SourceOperatorWeight.operator_id == weight_data.operator_id,
    )
    weight_result = await db.execute(weight_query)
    existing_weight = weight_result.scalar_one_or_none()

    if existing_weight:
        # Обновляем существующий вес
        existing_weight.weight = weight_data.weight
        await db.commit()
        await db.refresh(existing_weight)
        return existing_weight
    else:
        # Создаем новую запись
        new_weight = SourceOperatorWeight(
            source_id=source_id,
            operator_id=weight_data.operator_id,
            weight=weight_data.weight,
        )
        db.add(new_weight)
        await db.commit()
        await db.refresh(new_weight)
        return new_weight


@router.get("/{source_id}/weights", response_model=List[WeightWithOperator])
async def get_source_weights(
    source_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Получить список операторов с весами для источника.

    Args:
        source_id: ID источника
        db: Сессия базы данных

    Returns:
        Список весов с данными операторов

    Raises:
        HTTPException 404: Если источник не найден
    """
    # Проверяем существование источника
    source_query = select(Source).where(Source.id == source_id)
    source_result = await db.execute(source_query)
    source = source_result.scalar_one_or_none()

    if not source:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Источник с ID {source_id} не найден",
        )

    # Получаем веса с операторами
    weights_query = (
        select(SourceOperatorWeight)
        .where(SourceOperatorWeight.source_id == source_id)
        .options(selectinload(SourceOperatorWeight.operator))
        .order_by(SourceOperatorWeight.weight.desc())
    )
    result = await db.execute(weights_query)
    weights = result.scalars().all()

    return weights


@router.delete("/{source_id}/weights/{operator_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_operator_from_source(
    source_id: int,
    operator_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Убрать оператора из источника.

    Args:
        source_id: ID источника
        operator_id: ID оператора
        db: Сессия базы данных

    Raises:
        HTTPException 404: Если связь не найдена
    """
    weight_query = select(SourceOperatorWeight).where(
        SourceOperatorWeight.source_id == source_id,
        SourceOperatorWeight.operator_id == operator_id,
    )
    result = await db.execute(weight_query)
    weight = result.scalar_one_or_none()

    if not weight:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Оператор {operator_id} не назначен на источник {source_id}",
        )

    await db.delete(weight)
    await db.commit()
