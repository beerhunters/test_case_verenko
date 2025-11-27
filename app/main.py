"""Главный модуль FastAPI приложения."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.database import init_db
from app.routers import operators, sources, contacts, stats


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle events для FastAPI приложения."""
    # Startup: инициализация базы данных
    await init_db()
    print("✅ База данных инициализирована")
    yield
    # Shutdown: здесь можно добавить очистку ресурсов при необходимости
    print("👋 Приложение завершает работу")


# Создание FastAPI приложения
app = FastAPI(
    title="Mini-CRM для распределения лидов",
    description="Система автоматического распределения обращений лидов между операторами "
                "с учетом весов по источникам и лимитов нагрузки",
    version="1.0.0",
    lifespan=lifespan,
)


# Подключение роутеров
app.include_router(operators.router)
app.include_router(sources.router)
app.include_router(contacts.router)
app.include_router(stats.router)


@app.get("/", tags=["health"])
async def root():
    """
    Проверка работоспособности API.

    Returns:
        Приветственное сообщение
    """
    return JSONResponse(
        content={
            "message": "Mini-CRM API работает",
            "version": "1.0.0",
            "docs": "/docs",
        }
    )


@app.get("/health", tags=["health"])
async def health_check():
    """
    Health check эндпоинт.

    Returns:
        Статус работоспособности
    """
    return JSONResponse(
        content={
            "status": "healthy",
            "service": "mini-crm",
        }
    )
