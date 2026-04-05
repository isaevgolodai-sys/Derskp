#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import asyncio
import sqlite3
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage

BOT_TOKEN = "8501847912:AAHK8EvMYWs6O4NQGncsrQXISVyXtP9TKLk"
ADMIN_ID = 5981327989
ADMIN_PASSWORD = "42304230"
REQUIRED_CHANNEL = "solomka_market_channel"
SUPPORT_USERNAME = "solomka_legends"

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# ============== БАЗА ДАННЫХ ==============
def init_db():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        diamonds INTEGER DEFAULT 0,
        vip_until TIMESTAMP,
        last_bonus TIMESTAMP,
        last_vip_bonus TIMESTAMP,
        vip_watch_count INTEGER DEFAULT 0,
        vip_watch_date TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS content (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT,
        file_id TEXT,
        is_vip INTEGER DEFAULT 0
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS purchases (
        user_id INTEGER,
        content_id INTEGER,
        content_type TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS pending_payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        diamonds INTEGER,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS support_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        message TEXT,
        is_read INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS checks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        url TEXT,
        diamonds INTEGER,
        is_used INTEGER DEFAULT 0
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )''')
    
    # Цены
    c.execute("INSERT OR IGNORE INTO settings VALUES ('price_10', '50')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('price_20', '90')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('price_50', '200')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('price_100', '350')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('vip_price', '500')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('vip_daily_bonus', '5')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('private_channel_price', '0')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('private_channel_link', '')")
    
    # Реквизиты
    c.execute("INSERT OR IGNORE INTO settings VALUES ('card_number', '1234 5678 9012 3456')")
    c.execute("INSERT OR IGNORE INTO settings VALUES ('card_holder', 'John Doe')")
    
    # Фото для разделов
    for section in ['welcome', 'buy', 'vip', 'channel', 'support', 'profile']:
        c.execute(f"INSERT OR IGNORE INTO settings VALUES ('photo_{section}', '')")
    
    conn.commit()
    conn.close()
    print("✅ База данных готова")

init_db()

def get_setting(key):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key=?", (key,))
    r = c.fetchone()
    conn.close()
    return int(r[0]) if r and r[0].isdigit() else r[0] if r else None

def set_setting(key, val):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, str(val)))
    conn.commit()
    conn.close()

def get_diamonds(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT diamonds FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    return r[0] if r else 0

def update_diamonds(uid, amt):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (uid,))
    c.execute("UPDATE users SET diamonds = diamonds + ? WHERE user_id=?", (amt, uid))
    conn.commit()
    conn.close()

def is_vip(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT vip_until FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if r and r[0]:
        return datetime.fromisoformat(r[0]) > datetime.now()
    return False

def set_vip(uid, days):
    until = (datetime.now() + timedelta(days=days)).isoformat()
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE users SET vip_until = ? WHERE user_id=?", (until, uid))
    conn.commit()
    conn.close()

def can_get_daily_bonus(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT last_bonus FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if not r or not r[0]:
        return True
    last = datetime.fromisoformat(r[0])
    return datetime.now() - last > timedelta(days=2)

def set_daily_bonus_date(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE users SET last_bonus = ? WHERE user_id=?", (datetime.now().isoformat(), uid))
    conn.commit()
    conn.close()

def can_get_vip_bonus(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT last_vip_bonus FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if not r or not r[0]:
        return True
    last = datetime.fromisoformat(r[0])
    return datetime.now() - last > timedelta(days=1)

def set_vip_bonus_date(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE users SET last_vip_bonus = ? WHERE user_id=?", (datetime.now().isoformat(), uid))
    conn.commit()
    conn.close()

def can_watch_vip(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT vip_watch_date FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if not r or not r[0]:
        return 5
    last = datetime.fromisoformat(r[0])
    if datetime.now() - last > timedelta(days=1):
        return 5
    c.execute("SELECT vip_watch_count FROM users WHERE user_id=?", (uid,))
    count = c.fetchone()[0]
    return 5 - (count or 0)

def increment_vip_watch(uid):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT vip_watch_date FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    if not r or not r[0] or datetime.now() - datetime.fromisoformat(r[0]) > timedelta(days=1):
        c.execute("UPDATE users SET vip_watch_count = 1, vip_watch_date = ? WHERE user_id=?", (datetime.now().isoformat(), uid))
    else:
        c.execute("UPDATE users SET vip_watch_count = vip_watch_count + 1 WHERE user_id=?", (uid,))
    conn.commit()
    conn.close()

def get_unwatched_content(uid, content_type, vip_only=False):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    if vip_only:
        c.execute("""
            SELECT id, file_id FROM content 
            WHERE type = ? AND is_vip = 1 AND id NOT IN (
                SELECT content_id FROM purchases WHERE user_id = ? AND content_type = ?
            )
        """, (content_type, uid, content_type))
    else:
        c.execute("""
            SELECT id, file_id FROM content 
            WHERE type = ? AND is_vip = 0 AND id NOT IN (
                SELECT content_id FROM purchases WHERE user_id = ? AND content_type = ?
            )
        """, (content_type, uid, content_type))
    rows = c.fetchall()
    conn.close()
    return rows

def mark_purchased(uid, content_id, content_type):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO purchases (user_id, content_id, content_type) VALUES (?, ?, ?)", (uid, content_id, content_type))
    conn.commit()
    conn.close()

def get_all_users():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT user_id, username, diamonds FROM users").fetchall()
    conn.close()
    return rows

def add_pending_payment(user_id, diamonds):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO pending_payments (user_id, diamonds) VALUES (?, ?)", (user_id, diamonds))
    conn.commit()
    conn.close()

def get_pending_payments():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, diamonds, created_at FROM pending_payments WHERE status = 'pending'").fetchall()
    conn.close()
    return rows

def add_check(url, diamonds):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO checks (url, diamonds) VALUES (?, ?)", (url, diamonds))
    conn.commit()
    conn.close()

def get_available_checks():
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT id, url, diamonds FROM checks WHERE is_used = 0").fetchall()
    conn.close()
    return rows

def use_check(check_id):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("UPDATE checks SET is_used = 1 WHERE id = ?", (check_id,))
    conn.commit()
    conn.close()

# ============== ПРОВЕРКА ПОДПИСКИ ==============
async def is_subscribed(uid):
    try:
        member = await bot.get_chat_member(f"@{REQUIRED_CHANNEL}", uid)
        return member.status in ["member", "administrator", "creator"]
    except:
        return False

async def check_subscription(message):
    uid = message.from_user.id
    if not await is_subscribed(uid):
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Подписаться", url=f"https://t.me/{REQUIRED_CHANNEL}")],
            [InlineKeyboardButton(text="✅ Я подписался", callback_data="check_sub")]
        ])
        await message.answer(
            f"🔒 Для доступа к боту подпишись на канал!\n\n👉 https://t.me/{REQUIRED_CHANNEL}\n\n📢 Там будет актуальная ссылка на бота и новости.\n\nПосле подписки нажми «✅ Я подписался»",
            reply_markup=kb
        )
        return False
    return True

@dp.callback_query(lambda c: c.data == "check_sub")
async def check_sub_callback(callback: types.CallbackQuery):
    if await is_subscribed(callback.from_user.id):
        await callback.message.delete()
        await callback.message.answer("✅ Спасибо за подписку!", reply_markup=main_kb)
        await start(callback.message)
    else:
        await callback.answer("❌ Вы не подписаны на канал!", show_alert=True)

# ============== КЛАВИАТУРЫ ==============
main_kb = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="🎥 Смотреть видео"), KeyboardButton(text="📸 Смотреть фото")],
    [KeyboardButton(text="👑 VIP контент"), KeyboardButton(text="⭐ Купить VIP")],
    [KeyboardButton(text="💎 Купить алмазы"), KeyboardButton(text="🎁 Бонус")],
    [KeyboardButton(text="🔒 Приватный канал"), KeyboardButton(text="❓ Поддержка")],
    [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="👑 Админ панель")]
], resize_keyboard=True)

admin_kb = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton(text="➕ Добавить видео"), KeyboardButton(text="➕ Добавить VIP видео")],
    [KeyboardButton(text="➕ Добавить фото"), KeyboardButton(text="➕ Добавить VIP фото")],
    [KeyboardButton(text="➕ Добавить чек"), KeyboardButton(text="💰 Изменить цены")],
    [KeyboardButton(text="💳 Реквизиты"), KeyboardButton(text="💰 Запросы на оплату")],
    [KeyboardButton(text="💎 Выдать алмазы"), KeyboardButton(text="⭐ Выдать VIP")],
    [KeyboardButton(text="🔒 Приватный канал"), KeyboardButton(text="🖼️ Сменить фото")],
    [KeyboardButton(text="📨 Рассылка"), KeyboardButton(text="👥 Все пользователи")],
    [KeyboardButton(text="📊 Статистика"), KeyboardButton(text="📩 Сообщения")],
    [KeyboardButton(text="🏠 Главное меню")]
], resize_keyboard=True)

# ============== СОСТОЯНИЯ ==============
class AddContentState(StatesGroup):
    waiting_file = State()

class AddCheckState(StatesGroup):
    waiting_url = State()
    waiting_diamonds = State()

class ChangePriceState(StatesGroup):
    waiting_type = State()
    waiting_value = State()

class ChangeCardState(StatesGroup):
    waiting_number = State()
    waiting_holder = State()

class ChangePhotoState(StatesGroup):
    waiting_section = State()
    waiting_photo = State()

class AdminAuth(StatesGroup):
    waiting_password = State()

class AdminGiveDiamondsState(StatesGroup):
    waiting_input = State()

class AdminGiveVipState(StatesGroup):
    waiting_input = State()

class AdminBroadcastState(StatesGroup):
    waiting_message = State()

class AdminPrivateChannelState(StatesGroup):
    waiting_price = State()
    waiting_link = State()

class SupportState(StatesGroup):
    waiting_message = State()

# ============== ПОЛЬЗОВАТЕЛЬСКИЕ КОМАНДЫ ==============
@dp.message(Command("start"))
async def start(message: types.Message):
    if not await check_subscription(message):
        return
    
    uid = message.from_user.id
    update_diamonds(uid, 0)
    
    photo = get_setting('photo_welcome')
    text = f"🏠 Главное меню\n\n💎 Алмазов: {get_diamonds(uid)}\n⭐ VIP: {'✅ Активна' if is_vip(uid) else '❌ Не активна'}"
    
    if photo:
        await message.answer_photo(photo=photo, caption=text, reply_markup=main_kb)
    else:
        await message.answer(text, reply_markup=main_kb)

@dp.message(lambda m: m.text == "🎁 Бонус")
async def daily_bonus(message: types.Message):
    uid = message.from_user.id
    if can_get_daily_bonus(uid):
        update_diamonds(uid, 5)
        set_daily_bonus_date(uid)
        await message.answer(f"🎁 Вы получили 5 алмазов!\n💎 Всего: {get_diamonds(uid)}")
    else:
        await message.answer("⏰ Бонус можно получить раз в 2 дня")

@dp.message(lambda m: m.text == "👤 Профиль")
async def profile(message: types.Message):
    uid = message.from_user.id
    vip_status = "✅ Активна" if is_vip(uid) else "❌ Не активна"
    photo = get_setting('photo_profile')
    text = f"👤 Профиль\n\n🆔 ID: {uid}\n💎 Алмазов: {get_diamonds(uid)}\n⭐ VIP: {vip_status}"
    
    if photo:
        await message.answer_photo(photo=photo, caption=text)
    else:
        await message.answer(text)

# ============== ПОДДЕРЖКА ==============
@dp.message(lambda m: m.text == "❓ Поддержка")
async def support(message: types.Message, state: FSMContext):
    photo = get_setting('photo_support')
    text = "📨 Напишите ваше сообщение. Администратор ответит сюда.\n\nТакже можете обратиться к @" + SUPPORT_USERNAME
    
    if photo:
        await message.answer_photo(photo=photo, caption=text)
    else:
        await message.answer(text)
    await state.set_state(SupportState.waiting_message)

@dp.message(SupportState.waiting_message)
async def handle_support(message: types.Message, state: FSMContext):
    uid = message.from_user.id
    msg = message.text
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO support_messages (user_id, message) VALUES (?, ?)", (uid, msg))
    conn.commit()
    conn.close()
    await message.answer("✅ Сообщение отправлено! Администратор ответит в ближайшее время.")
    await bot.send_message(ADMIN_ID, f"📨 Сообщение от {uid}:\n{msg}")
    await state.clear()

# ============== VIP ==============
@dp.message(lambda m: m.text == "⭐ Купить VIP")
async def buy_vip(message: types.Message):
    price = get_setting('vip_price')
    photo = get_setting('photo_vip')
    text = (
        f"🔥 VIP ПОДПИСКА — ЭТО БОМБА! 🔥\n\n"
        f"🎁 Что ты получишь:\n"
        f"• 5 VIP видео каждый день БЕСПЛАТНО!\n"
        f"• Ежедневный бонус {get_setting('vip_daily_bonus')} алмазов\n"
        f"• Доступ к эксклюзивному контенту\n"
        f"• Приоритетная поддержка\n\n"
        f"💰 Цена: {price} ₽ (30 дней)\n\n"
        f"💳 Реквизиты для оплаты:\n"
        f"Карта: {get_setting('card_number')}\n"
        f"Владелец: {get_setting('card_holder')}\n\n"
        f"После оплаты нажми «✅ Я оплатил VIP»\n"
        f"⏱️ Проверка обычно занимает до 10 минут"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил VIP", callback_data="buy_vip")]
    ])
    
    if photo:
        await message.answer_photo(photo=photo, caption=text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)

@dp.callback_query(lambda c: c.data == "buy_vip")
async def confirm_vip_payment(callback: types.CallbackQuery):
    uid = callback.from_user.id
    username = callback.from_user.username or "нет"
    price = get_setting('vip_price')
    
    add_pending_payment(uid, 0)
    await bot.send_message(
        ADMIN_ID,
        f"📨 НОВЫЙ ЗАПРОС НА VIP\n\n👤 ID: {uid}\n👤 Username: @{username}\n💰 Сумма: {price} ₽\n\nПроверьте оплату и выдайте VIP через админ-панель."
    )
    await callback.message.answer(
        f"✅ Запрос на VIP отправлен админу!\n⏱️ Проверка обычно занимает до 10 минут."
    )
    await callback.answer()

# ============== VIP КОНТЕНТ ==============
@dp.message(lambda m: m.text == "👑 VIP контент")
async def vip_content(message: types.Message):
    uid = message.from_user.id
    if not is_vip(uid):
        await message.answer("❌ VIP не активна. Купите VIP через кнопку «⭐ Купить VIP»")
        return
    
    if can_get_vip_bonus(uid):
        bonus = get_setting('vip_daily_bonus')
        update_diamonds(uid, bonus)
        set_vip_bonus_date(uid)
        await message.answer(f"🎁 VIP бонус: +{bonus} алмазов!\n💎 Всего: {get_diamonds(uid)}")
    
    remaining = can_watch_vip(uid)
    if remaining <= 0:
        await message.answer("⏰ Вы исчерпали лимит VIP просмотров на сегодня (5/5). Возвращайтесь завтра!")
        return
    
    videos = get_unwatched_content(uid, 'video', vip_only=True)
    if not videos:
        await message.answer("❌ Нет нового VIP контента. Ожидайте обновлений.")
        return
    
    vid, file_id = videos[0]
    await message.answer_video(video=file_id, caption=f"🎬 VIP ВИДЕО\nОсталось просмотров сегодня: {remaining-1}/5")
    increment_vip_watch(uid)
    mark_purchased(uid, vid, 'video')

# ============== ПОКУПКА АЛМАЗОВ ==============
@dp.message(lambda m: m.text == "💎 Купить алмазы")
async def buy_diamonds(message: types.Message):
    price_10 = get_setting('price_10')
    price_20 = get_setting('price_20')
    price_50 = get_setting('price_50')
    price_100 = get_setting('price_100')
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"10 💎 - {price_10} ₽", callback_data="select_10")],
        [InlineKeyboardButton(text=f"20 💎 - {price_20} ₽", callback_data="select_20")],
        [InlineKeyboardButton(text=f"50 💎 - {price_50} ₽", callback_data="select_50")],
        [InlineKeyboardButton(text=f"100 💎 - {price_100} ₽", callback_data="select_100")]
    ])
    await message.answer("💰 Выберите количество алмазов:", reply_markup=kb)

@dp.callback_query(lambda c: c.data.startswith("select_"))
async def select_diamonds(callback: types.CallbackQuery):
    diamonds = int(callback.data.split("_")[1])
    await callback.message.delete()
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 Оплатить картой", callback_data=f"card_{diamonds}")],
        [InlineKeyboardButton(text="🤖 Оплатить через Crypto Bot", callback_data=f"crypto_{diamonds}")]
    ])
    await callback.message.answer(f"💎 {diamonds} алмазов\n\nВыберите способ оплаты:", reply_markup=kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("card_"))
async def pay_by_card(callback: types.CallbackQuery):
    diamonds = int(callback.data.split("_")[1])
    price_key = f"price_{diamonds}"
    price = get_setting(price_key)
    
    photo = get_setting('photo_buy')
    text = (
        f"💎 {diamonds} алмазов\n\n"
        f"💰 Сумма: {price} ₽\n\n"
        f"💳 Реквизиты для оплаты:\n"
        f"Карта: {get_setting('card_number')}\n"
        f"Владелец: {get_setting('card_holder')}\n\n"
        f"После оплаты нажмите «✅ Я оплатил»\n"
        f"⏱️ Проверка обычно занимает до 10 минут"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил", callback_data=f"paid_{diamonds}")]
    ])
    
    if photo:
        await callback.message.answer_photo(photo=photo, caption=text, reply_markup=kb)
    else:
        await callback.message.answer(text, reply_markup=kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("crypto_"))
async def pay_by_crypto(callback: types.CallbackQuery):
    diamonds = int(callback.data.split("_")[1])
    
    checks = get_available_checks()
    crypto_checks = [c for c in checks if c[2] == diamonds]
    
    if not crypto_checks:
        await callback.message.answer("❌ Нет доступных чеков для этого количества алмазов. Админ добавит позже.")
        await callback.answer()
        return
    
    kb = InlineKeyboardMarkup(inline_keyboard=[])
    for check_id, url, d in crypto_checks:
        kb.inline_keyboard.append([InlineKeyboardButton(text=f"Оплатить {d} 💎", url=url)])
    await callback.message.answer(
        f"💎 {diamonds} алмазов\n\nНажмите на ссылку, оплатите в Crypto Bot, затем вернитесь и нажмите «✅ Я оплатил»",
        reply_markup=kb
    )
    
    confirm_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил", callback_data=f"paid_{diamonds}")]
    ])
    await callback.message.answer("После оплаты нажмите кнопку:", reply_markup=confirm_kb)
    await callback.answer()

@dp.callback_query(lambda c: c.data.startswith("paid_"))
async def confirm_payment(callback: types.CallbackQuery):
    diamonds = int(callback.data.split("_")[1])
    uid = callback.from_user.id
    username = callback.from_user.username or "нет"
    
    add_pending_payment(uid, diamonds)
    await bot.send_message(
        ADMIN_ID,
        f"📨 НОВЫЙ ЗАПРОС НА ОПЛАТУ\n\n👤 ID: {uid}\n👤 Username: @{username}\n💎 Алмазов: {diamonds}\n\nПроверьте оплату и зачислите алмазы через админ-панель."
    )
    await callback.message.answer(
        f"✅ Запрос на {diamonds} алмазов отправлен админу!\n⏱️ Проверка обычно занимает до 10 минут."
    )
    await callback.answer()

# ============== ПРОСМОТР КОНТЕНТА ==============
@dp.message(lambda m: m.text == "🎥 Смотреть видео")
async def watch_video(message: types.Message):
    uid = message.from_user.id
    diamonds = get_diamonds(uid)
    if diamonds < 2:
        await message.answer("❌ Не хватает алмазов! Нужно 2 алмаза за видео.\n💎 Купите алмазы через кнопку «💎 Купить алмазы»")
        return
    
    videos = get_unwatched_content(uid, 'video', vip_only=False)
    if not videos:
        await message.answer("❌ Нет новых видео. Купите алмазы или подождите обновлений.")
        return
    
    vid, file_id = videos[0]
    update_diamonds(uid, -2)
    mark_purchased(uid, vid, 'video')
    await message.answer_video(video=file_id, caption=f"🎬 ВИДЕО\nСписано 2💎\nОстаток: {get_diamonds(uid)}💎")

@dp.message(lambda m: m.text == "📸 Смотреть фото")
async def watch_photo(message: types.Message):
    uid = message.from_user.id
    diamonds = get_diamonds(uid)
    if diamonds < 1:
        await message.answer("❌ Не хватает алмазов! Нужен 1 алмаз за фото.\n💎 Купите алмазы через кнопку «💎 Купить алмазы»")
        return
    
    photos = get_unwatched_content(uid, 'photo', vip_only=False)
    if not photos:
        await message.answer("❌ Нет новых фото. Купите алмазы или подождите обновлений.")
        return
    
    pid, file_id = photos[0]
    update_diamonds(uid, -1)
    mark_purchased(uid, pid, 'photo')
    await message.answer_photo(photo=file_id, caption=f"🖼️ ФОТО\nСписано 1💎\nОстаток: {get_diamonds(uid)}💎")

# ============== ПРИВАТНЫЙ КАНАЛ (ПОЛЬЗОВАТЕЛЬ) ==============
@dp.message(lambda m: m.text == "🔒 Приватный канал")
async def private_channel_user(message: types.Message):
    price = get_setting('private_channel_price')
    link = get_setting('private_channel_link')
    photo = get_setting('photo_channel')
    
    if not link or price == 0:
        await message.answer("❌ Приватный канал временно недоступен. Настройте его через админ-панель.")
        return
    
    text = (
        f"🔒 ДОСТУП В ПРИВАТНЫЙ КАНАЛ\n\n"
        f"💰 Цена: {price} ₽\n\n"
        f"💳 Реквизиты для оплаты:\n"
        f"Карта: {get_setting('card_number')}\n"
        f"Владелец: {get_setting('card_holder')}\n\n"
        f"После оплаты нажмите «✅ Я оплатил канал»\n"
        f"⏱️ Проверка обычно занимает до 10 минут"
    )
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил канал", callback_data="buy_channel")]
    ])
    
    if photo:
        await message.answer_photo(photo=photo, caption=text, reply_markup=kb)
    else:
        await message.answer(text, reply_markup=kb)

@dp.callback_query(lambda c: c.data == "buy_channel")
async def confirm_channel_payment(callback: types.CallbackQuery):
    uid = callback.from_user.id
    username = callback.from_user.username or "нет"
    price = get_setting('private_channel_price')
    
    add_pending_payment(uid, 0)
    await bot.send_message(
        ADMIN_ID,
        f"📨 НОВЫЙ ЗАПРОС НА ПРИВАТНЫЙ КАНАЛ\n\n👤 ID: {uid}\n👤 Username: @{username}\n💰 Сумма: {price} ₽\n\nПроверьте оплату и выдайте ссылку пользователю вручную."
    )
    await callback.message.answer(
        f"✅ Запрос на доступ в приватный канал отправлен админу!\n⏱️ Проверка обычно занимает до 10 минут."
    )
    await callback.answer()

# ============== АДМИН ПАНЕЛЬ ==============
@dp.message(lambda m: m.text == "👑 Админ панель")
async def admin_panel(message: types.Message, state: FSMContext):
    if message.from_user.id == ADMIN_ID:
        await message.answer("👑 Админ панель", reply_markup=admin_kb)
    else:
        await message.answer("🔐 Введите пароль:")
        await state.set_state(AdminAuth.waiting_password)

@dp.message(AdminAuth.waiting_password)
async def admin_auth(message: types.Message, state: FSMContext):
    if message.text == ADMIN_PASSWORD:
        await message.answer("✅ Доступ разрешён!", reply_markup=admin_kb)
    else:
        await message.answer("❌ Неверный пароль!")
    await state.clear()

# ============== ДОБАВЛЕНИЕ КОНТЕНТА ==============
@dp.message(lambda m: m.text == "➕ Добавить видео")
async def add_video_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("📹 Отправьте видео:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='video', is_vip=0)

@dp.message(lambda m: m.text == "➕ Добавить VIP видео")
async def add_vip_video_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("📹 Отправьте VIP видео:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='video', is_vip=1)

@dp.message(lambda m: m.text == "➕ Добавить фото")
async def add_photo_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("🖼️ Отправьте фото:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='photo', is_vip=0)

@dp.message(lambda m: m.text == "➕ Добавить VIP фото")
async def add_vip_photo_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("🖼️ Отправьте VIP фото:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='photo', is_vip=1)

@dp.message(AddContentState.waiting_file, F.video | F.photo)
async def add_content_file(message: types.Message, state: FSMContext):
    if message.video:
        file_id = message.video.file_id
    else:
        file_id = message.photo[-1].file_id
    data = await state.get_data()
    ctype = data.get('type')
    is_vip = data.get('is_vip')
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("INSERT INTO content (type, file_id, is_vip) VALUES (?, ?, ?)", (ctype, file_id, is_vip))
    conn.commit()
    conn.close()
    vip_text = " VIP" if is_vip else ""
    await message.answer(f"✅ {ctype}{vip_text} добавлено!", reply_markup=admin_kb)
    await state.clear()

# ============== ДОБАВЛЕНИЕ ЧЕКА ==============
@dp.message(lambda m: m.text == "➕ Добавить чек")
async def add_check_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("🔗 Введите ссылку на чек (из Crypto Bot):")
    await state.set_state(AddCheckState.waiting_url)

@dp.message(AddCheckState.waiting_url)
async def add_check_url(message: types.Message, state: FSMContext):
    url = message.text.strip()
    await state.update_data(url=url)
    await message.answer("💎 Введите количество алмазов за этот чек:")
    await state.set_state(AddCheckState.waiting_diamonds)

@dp.message(AddCheckState.waiting_diamonds)
async def add_check_diamonds(message: types.Message, state: FSMContext):
    try:
        diamonds = int(message.text.strip())
    except:
        await message.answer("❌ Введите число!")
        return
    data = await state.get_data()
    url = data.get('url')
    add_check(url, diamonds)
    await message.answer(f"✅ Чек на {diamonds} 💎 добавлен!", reply_markup=admin_kb)
    await state.clear()

# ============== ИЗМЕНЕНИЕ ЦЕН ==============
@dp.message(lambda m: m.text == "💰 Изменить цены")
async def change_prices_menu(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    price_10 = get_setting('price_10')
    price_20 = get_setting('price_20')
    price_50 = get_setting('price_50')
    price_100 = get_setting('price_100')
    vip_price = get_setting('vip_price')
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"10 💎 - {price_10} ₽", callback_data="price_10")],
        [InlineKeyboardButton(text=f"20 💎 - {price_20} ₽", callback_data="price_20")],
        [InlineKeyboardButton(text=f"50 💎 - {price_50} ₽", callback_data="price_50")],
        [InlineKeyboardButton(text=f"100 💎 - {price_100} ₽", callback_data="price_100")],
        [InlineKeyboardButton(text=f"VIP - {vip_price} ₽", callback_data="price_vip")]
    ])
    await message.answer("💰 Выберите позицию для изменения цены:", reply_markup=kb)
    await state.set_state(ChangePriceState.waiting_type)

@dp.callback_query(lambda c: c.data.startswith("price_"))
async def change_price_type(callback: types.CallbackQuery, state: FSMContext):
    price_type = callback.data
    await state.update_data(price_type=price_type)
    await callback.message.answer(f"📝 Введите новую цену для {price_type.replace('price_', '')}:")
    await state.set_state(ChangePriceState.waiting_value)
    await callback.answer()

@dp.message(ChangePriceState.waiting_value)
async def change_price_value(message: types.Message, state: FSMContext):
    try:
        new_price = int(message.text.strip())
    except:
        await message.answer("❌ Введите число!")
        return
    data = await state.get_data()
    price_type = data.get('price_type')
    set_setting(price_type, new_price)
    await message.answer(f"✅ Цена для {price_type.replace('price_', '')} обновлена до {new_price} ₽", reply_markup=admin_kb)
    await state.clear()

# ============== РЕКВИЗИТЫ ==============
@dp.message(lambda m: m.text == "💳 Реквизиты")
async def card_menu(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer(
        f"💳 Текущие реквизиты:\n"
        f"Номер карты: {get_setting('card_number')}\n"
        f"Владелец: {get_setting('card_holder')}\n\n"
        f"Отправьте новый номер карты:"
    )
    await state.set_state(ChangeCardState.waiting_number)

@dp.message(ChangeCardState.waiting_number)
async def change_card_number(message: types.Message, state: FSMContext):
    card_number = message.text.strip()
    await state.update_data(card_number=card_number)
    await message.answer("📝 Введите нового владельца карты:")
    await state.set_state(ChangeCardState.waiting_holder)

@dp.message(ChangeCardState.waiting_holder)
async def change_card_holder(message: types.Message, state: FSMContext):
    card_holder = message.text.strip()
    data = await state.get_data()
    card_number = data.get('card_number')
    set_setting('card_number', card_number)
    set_setting('card_holder', card_holder)
    await message.answer(f"✅ Реквизиты обновлены!\n💳 {card_number}\n👤 {card_holder}", reply_markup=admin_kb)
    await state.clear()

# ============== СМЕНА ФОТО ==============
@dp.message(lambda m: m.text == "🖼️ Сменить фото")
async def change_photo_menu(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏠 Приветствие", callback_data="photo_welcome")],
        [InlineKeyboardButton(text="💎 Покупка алмазов", callback_data="photo_buy")],
        [InlineKeyboardButton(text="⭐ VIP", callback_data="photo_vip")],
        [InlineKeyboardButton(text="🔒 Приватный канал", callback_data="photo_channel")],
        [InlineKeyboardButton(text="❓ Поддержка", callback_data="photo_support")],
        [InlineKeyboardButton(text="👤 Профиль", callback_data="photo_profile")]
    ])
    await message.answer("🖼️ Выберите раздел для смены фото:", reply_markup=kb)
    await state.set_state(ChangePhotoState.waiting_section)

@dp.callback_query(lambda c: c.data.startswith("photo_"))
async def change_photo_section(callback: types.CallbackQuery, state: FSMContext):
    section = callback.data.replace("photo_", "")
    await state.update_data(photo_section=section)
    await callback.message.edit_text(f"🖼️ Отправьте новое фото для раздела '{section}':")
    await state.set_state(ChangePhotoState.waiting_photo)
    await callback.answer()

@dp.message(ChangePhotoState.waiting_photo, F.photo)
async def save_photo(message: types.Message, state: FSMContext):
    data = await state.get_data()
    section = data.get('photo_section')
    photo_id = message.photo[-1].file_id
    set_setting(f'photo_{section}', photo_id)
    await message.answer(f"✅ Фото для раздела '{section}' сохранено!", reply_markup=admin_kb)
    await state.clear()

# ============== ПРИВАТНЫЙ КАНАЛ (АДМИН) ==============
@dp.message(lambda m: m.text == "🔒 Приватный канал" and m.from_user.id == ADMIN_ID)
async def private_channel_admin(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    
    current_price = get_setting('private_channel_price')
    current_link = get_setting('private_channel_link') or "не установлена"
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Изменить цену", callback_data="set_channel_price")],
        [InlineKeyboardButton(text="🔗 Изменить ссылку", callback_data="set_channel_link")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_admin")]
    ])
    
    await message.answer(
        f"🔒 НАСТРОЙКА ПРИВАТНОГО КАНАЛА\n\n"
        f"💰 Текущая цена: {current_price} ₽\n"
        f"🔗 Ссылка: {current_link}\n\n"
        f"Выберите действие:",
        reply_markup=kb
    )

@dp.callback_query(lambda c: c.data == "set_channel_price")
async def set_channel_price(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("💰 Введите новую цену (только число):")
    await state.set_state(AdminPrivateChannelState.waiting_price)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "set_channel_link")
async def set_channel_link(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("🔗 Введите ссылку на приватный канал:")
    await state.set_state(AdminPrivateChannelState.waiting_link)
    await callback.answer()

@dp.callback_query(lambda c: c.data == "back_to_admin")
async def back_to_admin(callback: types.CallbackQuery):
    await callback.message.edit_text("👑 Админ панель", reply_markup=admin_kb)
    await callback.answer()

@dp.message(AdminPrivateChannelState.waiting_price)
async def set_channel_price_value(message: types.Message, state: FSMContext):
    try:
        price = int(message.text.strip())
    except:
        await message.answer("❌ Введите число!")
        return
    set_setting('private_channel_price', price)
    await message.answer(f"✅ Цена установлена: {price} ₽\nТеперь настройте ссылку.", reply_markup=admin_kb)
    await state.clear()

@dp.message(AdminPrivateChannelState.waiting_link)
async def set_channel_link_value(message: types.Message, state: FSMContext):
    link = message.text.strip()
    set_setting('private_channel_link', link)
    await message.answer(f"✅ Ссылка сохранена!\n\n🔒 Приватный канал настроен.\n💰 Цена: {get_setting('private_channel_price')} ₽\n🔗 {link}", reply_markup=admin_kb)
    await state.clear()

# ============== ЗАПРОСЫ НА ОПЛАТУ (С КНОПКАМИ) ==============
@dp.message(lambda m: m.text == "💰 Запросы на оплату")
async def pending_payments_list(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    payments = get_pending_payments()
    if not payments:
        await message.answer("💰 Нет новых запросов на оплату")
        return
    
    for pid, uid, diamonds, created_at in payments:
        if diamonds == 0:
            text = f"🆔 #{pid} | 👤 {uid} | ⭐ VIP/Канал | 📅 {created_at[:16]}"
        else:
            text = f"🆔 #{pid} | 👤 {uid} | 💎 {diamonds} | 📅 {created_at[:16]}"
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"approve_{pid}")],
            [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"reject_{pid}")]
        ])
        await message.answer(text, reply_markup=kb)

# ============== ОБРАБОТЧИКИ КНОПОК ПОДТВЕРЖДЕНИЯ ==============
@dp.callback_query(lambda c: c.data.startswith("approve_"))
async def approve_callback(callback: types.CallbackQuery):
    payment_id = int(callback.data.split("_")[1])
    await callback.answer("✅ Подтверждено")
    
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id, diamonds FROM pending_payments WHERE id = ? AND status = 'pending'", (payment_id,))
    row = c.fetchone()
    if not row:
        await callback.message.answer("❌ Запрос не найден")
        conn.close()
        return
    uid, diamonds = row
    
    if diamonds == 0:
        await callback.message.answer(f"❓ Это запрос на VIP или приватный канал. Используйте /approve_vip {payment_id} или /approve_channel {payment_id}")
        conn.close()
        return
    
    update_diamonds(uid, diamonds)
    c.execute("UPDATE pending_payments SET status = 'approved' WHERE id = ?", (payment_id,))
    conn.commit()
    conn.close()
    
    await callback.message.edit_text(f"✅ Запрос #{payment_id} подтверждён! +{diamonds}💎")
    await bot.send_message(uid, f"✅ Ваш запрос на {diamonds} алмазов одобрен! Алмазы зачислены.")

@dp.callback_query(lambda c: c.data.startswith("reject_"))
async def reject_callback(callback: types.CallbackQuery):
    payment_id = int(callback.data.split("_")[1])
    await callback.answer("❌ Отклонено")
    
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM pending_payments WHERE id = ? AND status = 'pending'", (payment_id,))
    row = c.fetchone()
    if not row:
        await callback.message.answer("❌ Запрос не найден")
        conn.close()
        return
    uid = row[0]
    
    c.execute("UPDATE pending_payments SET status = 'rejected' WHERE id = ?", (payment_id,))
    conn.commit()
    conn.close()
    
    await callback.message.edit_text(f"❌ Запрос #{payment_id} отклонён")
    await bot.send_message(uid, f"❌ Ваш запрос отклонён. Проверьте правильность оплаты и попробуйте снова.")

# ============== ВЫДАТЬ АЛМАЗЫ ==============
@dp.message(lambda m: m.text == "💎 Выдать алмазы")
async def give_diamonds_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("📝 Формат: `id количество`\nПример: `5981327989 100`")
    await state.set_state(AdminGiveDiamondsState.waiting_input)

@dp.message(AdminGiveDiamondsState.waiting_input)
async def give_diamonds(message: types.Message, state: FSMContext):
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("❌ Формат: id количество")
        return
    try:
        uid = int(parts[0])
        amt = int(parts[1])
    except:
        await message.answer("❌ Числа!")
        return
    update_diamonds(uid, amt)
    await message.answer(f"✅ {uid} +{amt} 💎", reply_markup=admin_kb)
    await bot.send_message(uid, f"💰 Вам начислено {amt} алмазов!")
    await state.clear()

# ============== ВЫДАТЬ VIP ==============
@dp.message(lambda m: m.text == "⭐ Выдать VIP")
async def give_vip_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("📝 Формат: `id дни`\nПример: `5981327989 30`")
    await state.set_state(AdminGiveVipState.waiting_input)

@dp.message(AdminGiveVipState.waiting_input)
async def give_vip(message: types.Message, state: FSMContext):
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("❌ Формат: id дни")
        return
    try:
        uid = int(parts[0])
        days = int(parts[1])
    except:
        await message.answer("❌ Числа!")
        return
    set_vip(uid, days)
    await message.answer(f"✅ {uid} получил VIP на {days} дней", reply_markup=admin_kb)
    await bot.send_message(uid, f"⭐ Вам выдана VIP подписка на {days} дней!")
    await state.clear()

# ============== РАССЫЛКА ==============
@dp.message(lambda m: m.text == "📨 Рассылка")
async def broadcast_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("📨 Введите текст для рассылки (можно с фото):")
    await state.set_state(AdminBroadcastState.waiting_message)

@dp.message(AdminBroadcastState.waiting_message)
async def broadcast_send(message: types.Message, state: FSMContext):
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    users = c.fetchall()
    conn.close()
    ok = 0
    if message.photo:
        photo = message.photo[-1].file_id
        cap = message.caption or ""
        for u in users:
            try:
                await bot.send_photo(u[0], photo=photo, caption=f"📢 {cap}")
                ok += 1
                await asyncio.sleep(0.05)
            except:
                pass
    else:
        txt = message.text
        for u in users:
            try:
                await bot.send_message(u[0], f"📢 {txt}")
                ok += 1
                await asyncio.sleep(0.05)
            except:
                pass
    await message.answer(f"✅ Доставлено: {ok}", reply_markup=admin_kb)
    await state.clear()

# ============== ОСТАЛЬНЫЕ АДМИН ФУНКЦИИ ==============
@dp.message(lambda m: m.text == "📊 Статистика")
async def stats(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    users = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    videos = c.execute("SELECT COUNT(*) FROM content WHERE type='video'").fetchone()[0]
    photos = c.execute("SELECT COUNT(*) FROM content WHERE type='photo'").fetchone()[0]
    pending = c.execute("SELECT COUNT(*) FROM pending_payments WHERE status='pending'").fetchone()[0]
    vip_users = c.execute("SELECT COUNT(*) FROM users WHERE vip_until > datetime('now')").fetchone()[0]
    conn.close()
    await message.answer(
        f"📊 Статистика\n\n👥 Пользователей: {users}\n🎥 Видео: {videos}\n🖼️ Фото: {photos}\n⭐ VIP пользователей: {vip_users}\n💰 Запросов на оплату: {pending}"
    )

@dp.message(lambda m: m.text == "👥 Все пользователи")
async def all_users(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    users = get_all_users()
    if not users:
        await message.answer("👥 Нет пользователей")
        return
    text = "👥 Список пользователей:\n"
    for uid, username, diamonds in users:
        vip = "⭐" if is_vip(uid) else ""
        text += f"🆔 {uid} | @{username or 'нет'} | 💎 {diamonds} {vip}\n"
    await message.answer(text, reply_markup=admin_kb)

@dp.message(lambda m: m.text == "📩 Сообщения")
async def support_messages(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, message, created_at FROM support_messages WHERE is_read=0").fetchall()
    if not rows:
        await message.answer("📩 Нет новых сообщений")
        conn.close()
        return
    for msg_id, uid, msg, date in rows:
        await message.answer(f"📨 Сообщение от {uid}\n📅 {date}\n\n{msg}")
        c.execute("UPDATE support_messages SET is_read=1 WHERE id=?", (msg_id,))
    conn.commit()
    conn.close()
    await message.answer("✅ Все сообщения отмечены прочитанными", reply_markup=admin_kb)

@dp.message(lambda m: m.text == "🏠 Главное меню")
async def back_to_main(message: types.Message):
    await message.answer("🏠 Главное меню", reply_markup=main_kb)

# ============== КОМАНДЫ ДЛЯ АДМИНА ==============
@dp.message(Command("approve_vip"))
async def approve_vip_cmd(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("❌ Формат: /approve_vip id_запроса")
        return
    try:
        payment_id = int(parts[1])
    except:
        await message.answer("❌ Введите число!")
        return
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM pending_payments WHERE id = ? AND status = 'pending'", (payment_id,))
    row = c.fetchone()
    if not row:
        await message.answer("❌ Запрос не найден или уже обработан")
        conn.close()
        return
    uid = row[0]
    set_vip(uid, 30)
    c.execute("UPDATE pending_payments SET status = 'approved' WHERE id = ?", (payment_id,))
    conn.commit()
    conn.close()
    await message.answer(f"✅ VIP выдан! {uid} получил VIP на 30 дней")
    await bot.send_message(uid, f"✅ Ваш запрос на VIP одобрен! VIP активна 30 дней.")

@dp.message(Command("approve_channel"))
async def approve_channel_cmd(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("❌ Формат: /approve_channel id_запроса")
        return
    try:
        payment_id = int(parts[1])
    except:
        await message.answer("❌ Введите число!")
        return
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM pending_payments WHERE id = ? AND status = 'pending'", (payment_id,))
    row = c.fetchone()
    if not row:
        await message.answer("❌ Запрос не найден или уже обработан")
        conn.close()
        return
    uid = row[0]
    link = get_setting('private_channel_link')
    c.execute("UPDATE pending_payments SET status = 'approved' WHERE id = ?", (payment_id,))
    conn.commit()
    conn.close()
    await message.answer(f"✅ Запрос одобрен! Пользователю отправлена ссылка.")
    await bot.send_message(uid, f"✅ Ваш запрос на приватный канал одобрен!\n🔗 Ссылка: {link}")

@dp.message(Command("reject"))
async def reject_payment_cmd(message: types.Message):
    if message.from_user.id != ADMIN_ID:
        return
    parts = message.text.split()
    if len(parts) != 2:
        await message.answer("❌ Формат: /reject id_запроса")
        return
    try:
        payment_id = int(parts[1])
    except:
        await message.answer("❌ Введите число!")
        return
    conn = sqlite3.connect('diamond_bot.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM pending_payments WHERE id = ? AND status = 'pending'", (payment_id,))
    row = c.fetchone()
    if not row:
        await message.answer("❌ Запрос не найден или уже обработан")
        conn.close()
        return
    uid = row[0]
    c.execute("UPDATE pending_payments SET status = 'rejected' WHERE id = ?", (payment_id,))
    conn.commit()
    conn.close()
    await message.answer(f"❌ Запрос отклонён")
    await bot.send_message(uid, f"❌ Ваш запрос отклонён. Проверьте правильность оплаты и попробуйте снова.")

# ============== ЗАПУСК ==============
async def main():
    print("🚀 Бот запущен!")
    print(f"👑 Админ: {ADMIN_ID}")
    print(f"🔐 Пароль: {ADMIN_PASSWORD}")
    print(f"📢 Канал: @{REQUIRED_CHANNEL}")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())