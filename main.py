import asyncio
import logging
import os
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# Импортируем только нужные функции
from db import init_db, add_card, get_all_cards, delete_card

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
admin_ids_str = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = [int(x) for x in admin_ids_str.split(",") if x.strip().isdigit()]

bot = Bot(token=TOKEN)
dp = Dispatcher()
router = Router()

# --- Состояния админа ---
class AdminStates(StatesGroup):
    waiting_card_number = State()
    waiting_card_holder = State() # Ждем инициалы

# --- Клавиатуры ---
def get_main_admin_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Управление реквизитами", callback_data="adm_cards_menu")],
        [InlineKeyboardButton(text="❌ Закрыть", callback_data="close_admin")]
    ])

def get_cards_menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить карту", callback_data="adm_add_card")],
        [InlineKeyboardButton(text="📋 Список (Удалить)", callback_data="adm_list_cards")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="adm_back_main")]
    ])

def get_user_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Получить реквизиты", callback_data="get_reqs")]
    ])

# =======================
#    АДМИН ПАНЕЛЬ
# =======================

@router.message(Command("admin"), F.from_user.id.in_(ADMIN_IDS))
async def admin_panel(message: Message):
    await message.answer("⚙️ <b>Админ панель</b>", reply_markup=get_main_admin_kb(), parse_mode="HTML")

@router.callback_query(F.data == "adm_back_main", F.from_user.id.in_(ADMIN_IDS))
async def back_to_main(callback: CallbackQuery):
    await callback.message.edit_text("⚙️ <b>Админ панель</b>", reply_markup=get_main_admin_kb(), parse_mode="HTML")

# --- Меню карт ---
@router.callback_query(F.data == "adm_cards_menu", F.from_user.id.in_(ADMIN_IDS))
async def cards_menu(callback: CallbackQuery):
    await callback.message.edit_text("💳 <b>Управление реквизитами</b>", reply_markup=get_cards_menu_kb(), parse_mode="HTML")

# --- Добавление ---
@router.callback_query(F.data == "adm_add_card", F.from_user.id.in_(ADMIN_IDS))
async def start_add_card(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer("1️⃣ Введите НОМЕР КАРТЫ:")
    await state.set_state(AdminStates.waiting_card_number)
    await callback.answer()

@router.message(AdminStates.waiting_card_number, F.from_user.id.in_(ADMIN_IDS))
async def catch_card_number(message: Message, state: FSMContext):
    await state.update_data(card=message.text)
    await message.answer("2️⃣ Введите ИНИЦИАЛЫ / БАНК (например: Сбер / Иван И. И.):")
    await state.set_state(AdminStates.waiting_card_holder)

@router.message(AdminStates.waiting_card_holder, F.from_user.id.in_(ADMIN_IDS))
async def catch_card_holder(message: Message, state: FSMContext):
    data = await state.get_data()
    card_num = data['card']
    holder = message.text
    
    await add_card(card_num, holder)
    await message.answer(f"✅ <b>Добавлено!</b>\n💳 {card_num}\n👤 {holder}", parse_mode="HTML")
    await state.clear()
    await message.answer("⚙️ Админ панель", reply_markup=get_main_admin_kb())

# --- Список и удаление ---
@router.callback_query(F.data == "adm_list_cards", F.from_user.id.in_(ADMIN_IDS))
async def list_cards(callback: CallbackQuery):
    cards = await get_all_cards()
    if not cards:
        await callback.answer("Список пуст!", show_alert=True)
        return

    keyboard = []
    for card in cards:
        # В кнопке показываем: Иван И... ❌
        btn_text = f"{card.card_holder[:15]}... ❌"
        keyboard.append([InlineKeyboardButton(text=btn_text, callback_data=f"del_card_{card.id}")])
    
    keyboard.append([InlineKeyboardButton(text="🔙 Назад", callback_data="adm_cards_menu")])
    
    await callback.message.edit_text("Нажмите на карту, чтобы <b>УДАЛИТЬ</b> её:", 
                                     reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
                                     parse_mode="HTML")

@router.callback_query(F.data.startswith("del_card_"), F.from_user.id.in_(ADMIN_IDS))
async def delete_card_handler(callback: CallbackQuery):
    card_id = int(callback.data.split("_")[2])
    await delete_card(card_id)
    await callback.answer("Карта удалена!")
    await list_cards(callback)

@router.callback_query(F.data == "close_admin", F.from_user.id.in_(ADMIN_IDS))
async def close_admin(callback: CallbackQuery):
    await callback.message.delete()

# =======================
#    КЛИЕНТ
# =======================

@router.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer("👋 Нажмите кнопку, чтобы получить реквизиты:", reply_markup=get_user_kb())

@router.callback_query(F.data == "get_reqs")
async def show_requisites(callback: CallbackQuery):
    cards = await get_all_cards()
    
    if not cards:
        await callback.answer("⚠️ Реквизиты пока не добавлены.", show_alert=True)
        return

    # Собираем красивый список
    cards_text = ""
    for card in cards:
        cards_text += f"💳 <code>{card.card_number}</code>\n👤 <b>{card.card_holder}</b>\n\n"

    final_text = (
        f"👇 <b>Реквизиты для оплаты:</b>\n\n"
        f"{cards_text}"
        f"⚠️ <i>После перевода отправьте чек.</i>"
    )

    await callback.message.answer(final_text, parse_mode="HTML")
    await callback.answer()

async def main():
    await init_db()
    dp.include_router(router)
    await bot.delete_webhook(drop_pending_updates=True)
    print("Бот работает!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Стоп")