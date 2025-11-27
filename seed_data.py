"""Скрипт для заполнения базы данных тестовыми данными."""
import asyncio
from sqlalchemy import select
from app.database import async_session_maker, init_db
from app.models import Operator, Source, SourceOperatorWeight, Lead, Contact, ContactStatus


async def seed_data():
    """Заполнить базу данных тестовыми данными."""
    print("🌱 Начинаем заполнение базы данных тестовыми данными...")

    # Инициализация БД
    await init_db()

    async with async_session_maker() as session:
        # Проверяем, есть ли уже данные
        result = await session.execute(select(Operator))
        if result.scalars().first():
            print("⚠️  База данных уже содержит данные. Пропускаем заполнение.")
            return

        # 1. Создание операторов
        print("👥 Создаем операторов...")
        operators = [
            Operator(name="Иван Петров", is_active=True, max_load=10),
            Operator(name="Мария Иванова", is_active=True, max_load=15),
            Operator(name="Алексей Смирнов", is_active=True, max_load=12),
            Operator(name="Елена Кузнецова", is_active=False, max_load=10),  # Неактивный
            Operator(name="Дмитрий Попов", is_active=True, max_load=8),
        ]
        session.add_all(operators)
        await session.commit()
        print(f"   ✓ Создано {len(operators)} операторов")

        # 2. Создание источников
        print("📱 Создаем источники...")
        sources = [
            Source(name="Telegram Bot #1", description="Основной телеграм-бот для приема заявок"),
            Source(name="WhatsApp Bot", description="Бот в WhatsApp для консультаций"),
            Source(name="Viber Bot", description="Viber канал для клиентов"),
            Source(name="Telegram Bot #2", description="Дополнительный телеграм-бот"),
        ]
        session.add_all(sources)
        await session.commit()
        print(f"   ✓ Создано {len(sources)} источников")

        # 3. Настройка весов для источников
        print("⚖️  Настраиваем веса операторов...")
        weights = [
            # Telegram Bot #1: Иван (20%), Мария (50%), Алексей (30%)
            SourceOperatorWeight(source_id=sources[0].id, operator_id=operators[0].id, weight=20),
            SourceOperatorWeight(source_id=sources[0].id, operator_id=operators[1].id, weight=50),
            SourceOperatorWeight(source_id=sources[0].id, operator_id=operators[2].id, weight=30),

            # WhatsApp Bot: Мария (60%), Дмитрий (40%)
            SourceOperatorWeight(source_id=sources[1].id, operator_id=operators[1].id, weight=60),
            SourceOperatorWeight(source_id=sources[1].id, operator_id=operators[4].id, weight=40),

            # Viber Bot: Алексей (70%), Дмитрий (30%)
            SourceOperatorWeight(source_id=sources[2].id, operator_id=operators[2].id, weight=70),
            SourceOperatorWeight(source_id=sources[2].id, operator_id=operators[4].id, weight=30),

            # Telegram Bot #2: только Иван (100%)
            SourceOperatorWeight(source_id=sources[3].id, operator_id=operators[0].id, weight=100),
        ]
        session.add_all(weights)
        await session.commit()
        print(f"   ✓ Настроено {len(weights)} весов")

        # 4. Создание лидов
        print("👤 Создаем лидов...")
        leads = [
            Lead(external_id="tg_001", phone="+79991234567", email="ivan.client@example.com"),
            Lead(external_id="tg_002", phone="+79991234568", email="maria.client@example.com"),
            Lead(external_id="wa_001", phone="+79991234569", email="alex.client@example.com"),
            Lead(external_id="vb_001", phone="+79991234570", email="elena.client@example.com"),
            Lead(external_id="tg_003", phone="+79991234571", email="dmitry.client@example.com"),
            Lead(phone="+79991234572"),  # Лид только с телефоном
            Lead(email="test@example.com"),  # Лид только с email
        ]
        session.add_all(leads)
        await session.commit()
        print(f"   ✓ Создано {len(leads)} лидов")

        # 5. Создание обращений
        print("📞 Создаем обращения...")
        contacts = [
            # Обращения из Telegram Bot #1
            Contact(lead_id=leads[0].id, source_id=sources[0].id, operator_id=operators[1].id, status=ContactStatus.ACTIVE),
            Contact(lead_id=leads[1].id, source_id=sources[0].id, operator_id=operators[2].id, status=ContactStatus.ACTIVE),
            Contact(lead_id=leads[4].id, source_id=sources[0].id, operator_id=operators[0].id, status=ContactStatus.ACTIVE),

            # Обращения из WhatsApp Bot
            Contact(lead_id=leads[2].id, source_id=sources[1].id, operator_id=operators[1].id, status=ContactStatus.ACTIVE),
            Contact(lead_id=leads[5].id, source_id=sources[1].id, operator_id=operators[4].id, status=ContactStatus.ACTIVE),

            # Обращения из Viber Bot
            Contact(lead_id=leads[3].id, source_id=sources[2].id, operator_id=operators[2].id, status=ContactStatus.ACTIVE),
            Contact(lead_id=leads[6].id, source_id=sources[2].id, operator_id=operators[4].id, status=ContactStatus.ACTIVE),

            # Обращение из Telegram Bot #2
            Contact(lead_id=leads[0].id, source_id=sources[3].id, operator_id=operators[0].id, status=ContactStatus.ACTIVE),

            # Закрытые обращения (для демонстрации)
            Contact(lead_id=leads[0].id, source_id=sources[0].id, operator_id=operators[1].id, status=ContactStatus.CLOSED),
            Contact(lead_id=leads[1].id, source_id=sources[1].id, operator_id=operators[1].id, status=ContactStatus.CLOSED),
        ]
        session.add_all(contacts)
        await session.commit()
        print(f"   ✓ Создано {len(contacts)} обращений")

    print("\n✅ Заполнение базы данных завершено!")
    print("\n📊 Статистика:")
    print(f"   • Операторов: {len(operators)} (4 активных, 1 неактивный)")
    print(f"   • Источников: {len(sources)}")
    print(f"   • Лидов: {len(leads)}")
    print(f"   • Обращений: {len(contacts)} (8 активных, 2 закрытых)")
    print("\n🚀 Теперь можно запускать приложение: uvicorn app.main:app --reload")
    print("📖 Документация API: http://127.0.0.1:8000/docs")


if __name__ == "__main__":
    asyncio.run(seed_data())
