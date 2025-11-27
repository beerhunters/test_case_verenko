"""Сервис распределения обращений между операторами."""
from typing import Optional, List, Tuple
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Operator, SourceOperatorWeight, Contact, ContactStatus


class DistributionService:
    """Сервис для распределения обращений по операторам."""

    @staticmethod
    async def select_operator(
        db: AsyncSession,
        source_id: int,
    ) -> Optional[int]:
        """
        Выбирает оператора для нового обращения по детерминированному алгоритму.

        Алгоритм:
        1. Получить всех операторов, назначенных на источник
        2. Отфильтровать активных операторов с доступной нагрузкой
        3. Для каждого оператора вычислить "дефицит" - насколько он отстает от идеальной доли
        4. Выбрать оператора с максимальным дефицитом (кто больше всего "заслуживает" следующее обращение)

        Args:
            db: Сессия базы данных
            source_id: ID источника обращения

        Returns:
            ID выбранного оператора или None, если нет доступных операторов
        """
        # 1. Получаем операторов с весами для данного источника
        query = (
            select(SourceOperatorWeight)
            .where(SourceOperatorWeight.source_id == source_id)
            .options(selectinload(SourceOperatorWeight.operator))
        )
        result = await db.execute(query)
        weights = result.scalars().all()

        if not weights:
            return None

        # 2. Фильтруем активных операторов
        active_weights = [
            w for w in weights
            if w.operator and w.operator.is_active
        ]

        if not active_weights:
            return None

        # 3. Получаем текущую нагрузку каждого оператора
        operator_loads = await DistributionService._get_operator_loads(
            db,
            [w.operator_id for w in active_weights]
        )

        # 4. Фильтруем операторов, у которых не превышен лимит
        available_weights = [
            w for w in active_weights
            if operator_loads.get(w.operator_id, 0) < w.operator.max_load
        ]

        if not available_weights:
            return None

        # 5. Выбираем оператора по детерминированному алгоритму
        selected_operator_id = DistributionService._select_by_weighted_deficit(
            available_weights,
            operator_loads,
        )

        return selected_operator_id

    @staticmethod
    async def _get_operator_loads(
        db: AsyncSession,
        operator_ids: List[int],
    ) -> dict[int, int]:
        """
        Получает текущую нагрузку операторов (количество активных обращений).

        Args:
            db: Сессия базы данных
            operator_ids: Список ID операторов

        Returns:
            Словарь {operator_id: количество_активных_обращений}
        """
        query = (
            select(
                Contact.operator_id,
                func.count(Contact.id).label("count")
            )
            .where(
                Contact.operator_id.in_(operator_ids),
                Contact.status == ContactStatus.ACTIVE,
            )
            .group_by(Contact.operator_id)
        )
        result = await db.execute(query)
        rows = result.all()

        return {operator_id: count for operator_id, count in rows}

    @staticmethod
    def _select_by_weighted_deficit(
        weights: List[SourceOperatorWeight],
        operator_loads: dict[int, int],
    ) -> int:
        """
        Выбирает оператора по алгоритму weighted deficit (взвешенный дефицит).

        Идея: выбираем оператора, который больше всего "отстает" от своей идеальной доли.

        Формула:
        - Вычисляем общее количество обращений: total = sum(loads)
        - Вычисляем сумму весов: sum_weights = sum(weights)
        - Для каждого оператора:
            - Идеальная доля: ideal = (total + 1) * (weight / sum_weights)
            - Дефицит: deficit = ideal - current_load
        - Выбираем оператора с максимальным дефицитом

        Args:
            weights: Список весов операторов
            operator_loads: Текущая нагрузка операторов

        Returns:
            ID выбранного оператора
        """
        # Общее количество уже распределенных обращений среди этих операторов
        total_contacts = sum(operator_loads.get(w.operator_id, 0) for w in weights)

        # Сумма весов
        sum_weights = sum(w.weight for w in weights)

        # Вычисляем дефицит для каждого оператора
        deficits: List[Tuple[int, float]] = []

        for w in weights:
            current_load = operator_loads.get(w.operator_id, 0)

            # Идеальная доля после добавления нового обращения
            ideal_share = (total_contacts + 1) * (w.weight / sum_weights)

            # Дефицит = насколько оператор отстает от идеала
            deficit = ideal_share - current_load

            deficits.append((w.operator_id, deficit))

        # Сортируем по дефициту (по убыванию) и выбираем первого
        deficits.sort(key=lambda x: x[1], reverse=True)

        return deficits[0][0]
