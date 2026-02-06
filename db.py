import os
import random
from dotenv import load_dotenv

load_dotenv()

from sqlalchemy import String, select, delete
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.ext.asyncio import AsyncAttrs, async_sessionmaker, create_async_engine

raw_url = os.getenv("DATABASE_URL")
if not raw_url:
    raise ValueError("❌ ОШИБКА: Не найдена DATABASE_URL в файле .env")

if raw_url.startswith("postgresql://"):
    DB_URL = raw_url.replace("postgresql://", "postgresql+asyncpg://", 1)
else:
    DB_URL = raw_url

engine = create_async_engine(DB_URL, echo=False)
async_session = async_sessionmaker(engine, expire_on_commit=False)

class Base(AsyncAttrs, DeclarativeBase):
    pass

# --- Таблица Реквизиты ---
class Requisite(Base):
    __tablename__ = 'requisites'

    id: Mapped[int] = mapped_column(primary_key=True)
    card_number: Mapped[str] = mapped_column(String)  # Номер карты
    card_holder: Mapped[str] = mapped_column(String)  # Инициалы / Банк

# --- Функции ---

async def init_db():
    async with engine.begin() as conn:
        # 👇👇👇 ЭТА СТРОКА СБРОСИТ БАЗУ ПРИ ЗАПУСКЕ 👇👇👇
        # ПОСЛЕ ПЕРВОГО ЗАПУСКА ПОСТАВЬ ПЕРЕД НЕЙ ЗНАК #
        #await conn.run_sync(Base.metadata.drop_all)
        
        await conn.run_sync(Base.metadata.create_all)

# Добавить карту с инициалами
async def add_card(number, holder):
    async with async_session() as session:
        session.add(Requisite(card_number=number, card_holder=holder))
        await session.commit()

# Получить все карты
async def get_all_cards():
    async with async_session() as session:
        result = await session.execute(select(Requisite))
        return result.scalars().all()

# Удалить карту
async def delete_card(card_id):
    async with async_session() as session:
        await session.execute(delete(Requisite).where(Requisite.id == card_id))
        await session.commit()