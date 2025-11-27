"""API эндпоинты для управления операторами."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Operator
from app.schemas import OperatorCreate, OperatorUpdate, OperatorResponse

router = APIRouter(prefix="/operators", tags=["operators"])


@router.post("/", response_model=OperatorResponse, status_code=status.HTTP_201_CREATED)
async def create_operator(
    operator_data: OperatorCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Создать нового оператора.

    Args:
        operator_data: Данные для создания оператора
        db: Сессия базы данных

    Returns:
        Созданный оператор

    Raises:
        HTTPException 400: Если оператор с таким именем уже существует
    """
    # Проверяем уникальность имени
    query = select(Operator).where(Operator.name == operator_data.name)
    result = await db.execute(query)
    existing = result.scalar_one_or_none()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Оператор с именем '{operator_data.name}' уже существует",
        )

    # Создаем оператора
    operator = Operator(**operator_data.model_dump())
    db.add(operator)
    await db.commit()
    await db.refresh(operator)

    return operator


@router.get("/", response_model=List[OperatorResponse])
async def list_operators(
    db: AsyncSession = Depends(get_db),
):
    """
    Получить список всех операторов.

    Args:
        db: Сессия базы данных

    Returns:
        Список операторов
    """
    query = select(Operator).order_by(Operator.id)
    result = await db.execute(query)
    operators = result.scalars().all()

    return operators


@router.get("/{operator_id}", response_model=OperatorResponse)
async def get_operator(
    operator_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Получить оператора по ID.

    Args:
        operator_id: ID оператора
        db: Сессия базы данных

    Returns:
        Данные оператора

    Raises:
        HTTPException 404: Если оператор не найден
    """
    query = select(Operator).where(Operator.id == operator_id)
    result = await db.execute(query)
    operator = result.scalar_one_or_none()

    if not operator:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Оператор с ID {operator_id} не найден",
        )

    return operator


@router.patch("/{operator_id}", response_model=OperatorResponse)
async def update_operator(
    operator_id: int,
    operator_data: OperatorUpdate,
    db: AsyncSession = Depends(get_db),
):
    """
    Обновить данные оператора (активность, лимит нагрузки).

    Args:
        operator_id: ID оператора
        operator_data: Данные для обновления
        db: Сессия базы данных

    Returns:
        Обновленный оператор

    Raises:
        HTTPException 404: Если оператор не найден
    """
    query = select(Operator).where(Operator.id == operator_id)
    result = await db.execute(query)
    operator = result.scalar_one_or_none()

    if not operator:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Оператор с ID {operator_id} не найден",
        )

    # Обновляем только переданные поля
    update_data = operator_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(operator, field, value)

    await db.commit()
    await db.refresh(operator)

    return operator


@router.delete("/{operator_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_operator(
    operator_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Удалить оператора.

    Args:
        operator_id: ID оператора
        db: Сессия базы данных

    Raises:
        HTTPException 404: Если оператор не найден
    """
    query = select(Operator).where(Operator.id == operator_id)
    result = await db.execute(query)
    operator = result.scalar_one_or_none()

    if not operator:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Оператор с ID {operator_id} не найден",
        )

    await db.delete(operator)
    await db.commit()
