import logging
from aiogram import Bot, Dispatcher, F, types
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
    WebAppInfo, Message
)
from faceit import stats
import asyncio
from aiogram.filters import CommandStart
import sqlite3

import os
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO)

load_dotenv()
BOT_TOKEN = os.getenv('BOT_TOKEN')
CHANNEL_USERNAME = os.getenv('CHANNEL_USERNAME')
WEBAPP_URL = os.getenv('WEBAPP_URL')
SECOND_WEBAPP_URL = os.getenv('SECOND_WEBAPP_URL')


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


conn = sqlite3.connect("referrals.db")
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
user_id INTEGER PRIMARY KEY,
referrer_id INTEGER,
referrals_count INTEGER DEFAULT 0,
money INTEGER DEFAULT 0
)
""")
conn.commit()


@dp.message(F.text == "/referrals")
async def cmd_stats(message: Message):
    user_id = message.from_user.id
    cursor.execute("SELECT referrals_count FROM users WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()
    if result:
        await message.answer(f"Вы пригласили {result[0]} человек(а) 👥")
    else:
        await message.answer("Вы ещё не зарегистрированы. Напишите /start")

async def check_subscription(user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(CHANNEL_USERNAME, user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception as e:
        logging.warning(f"Ошибка при проверке подписки: {e}")
        return False

def get_subscribe_button() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text="📢 подписаться",
                url=f"https://t.me/{CHANNEL_USERNAME.strip('@')}"
            )],
            [InlineKeyboardButton(
                text="✅ я подписался",
                callback_data="check_subscription"
            )]
        ]
    )

def get_reply_webapp_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="посмотреть статистику Faceit 📊")],
            [KeyboardButton(text="раскидки 💨")],
            [KeyboardButton(text="реферальная система 👥")]
        ],
        resize_keyboard=True
    )

def get_inline_webapp_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text="🌐 открыть 🌐",
                web_app=WebAppInfo(url=WEBAPP_URL)
            )],
            [InlineKeyboardButton(
                text="🌐 открыть 🌐",
                web_app=WebAppInfo(url=SECOND_WEBAPP_URL)
            )]
        ]
    )

@dp.message(CommandStart())
async def cmd_start(message: Message):
    args = message.text.split()
    user_id = message.from_user.id

    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()

    if not user:  # новый пользователь
        referrer_id = None
        if len(args) > 1 and args[1].isdigit():
            referrer_id = int(args[1])

            # если пригласивший есть в базе → увеличиваем счётчик
            cursor.execute("SELECT * FROM users WHERE user_id = ?", (referrer_id,))
            referrer = cursor.fetchone()
            if referrer:
                cursor.execute("UPDATE users SET referrals_count = referrals_count + 1, money = money + 10 WHERE user_id = ?",
                               (referrer_id,))

        # регистрируем нового пользователя
        cursor.execute("INSERT INTO users (user_id, referrer_id) VALUES (?, ?)", (user_id, referrer_id))
        conn.commit()

    # Отправляем ссылку для приглашения
    ref_link = f"https://t.me/{(await bot.get_me()).username}?start={user_id}"
    await message.answer(f"Ваша реферальная ссылка:\n{ref_link}")


    if await check_subscription(message.from_user.id):
            await message.answer(
                text="\nдобро пожаловать в клуб 🤝 \nжми кнопку на клаве",
            )
            await message.answer(text="⌨️", reply_markup=get_reply_webapp_keyboard())
    else:
        await message.answer(
            text="🔒 сначала подписка",
            reply_markup=get_subscribe_button()
        )

@dp.callback_query(F.data == "check_subscription")
async def handle_check_subscription(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    if await check_subscription(user_id):
        await callback.message.delete()
        await callback.message.answer(
            "добро пожаловать в клуб 🤝 \nжми кнопку на клаве"
        )
        await callback.message.answer(text="⌨️", reply_markup=get_reply_webapp_keyboard())
    else:
        await callback.answer(text="❌ тебя нет в списках", show_alert=True)


@dp.message(F.text == "посмотреть статистику Faceit 📊")
async def handle_stats_button(message: Message):
    await message.answer("👀 посмотри свою стату 👀\n"
                         "👇 напиши команду по шаблону 👇\n\n"
                         "<code>/stats donk 01/01/2025 31/01/2025</code>\n\n"
                         "🗓 максимальный разброс 31 день 🗓",
                         parse_mode="HTML")
user_messages = {}

@dp.message(F.text == "раскидки 💨")
async def handle_webapp_button(message: Message):
    user_id = message.from_user.id

    if user_id in user_messages:
        for msg_id in user_messages[user_id]:
            try:
                await bot.delete_message(chat_id=message.chat.id, message_id=msg_id)
            except Exception:
                pass
        user_messages[user_id].clear()

    if await check_subscription(user_id):
        sent_message = await message.answer(
            text="🔽🔽🔽",
            reply_markup=get_inline_webapp_keyboard()
        )

        if user_id not in user_messages:
            user_messages[user_id] = []
        user_messages[user_id].append(sent_message.message_id)

        await asyncio.sleep(30)
        try:
            await bot.delete_message(chat_id=sent_message.chat.id, message_id=sent_message.message_id)
            user_messages[user_id].remove(sent_message.message_id)
        except Exception:
            pass
    else:
        await message.answer(
            text="🔒 сначала подписка",
            reply_markup=get_subscribe_button()
        )


@dp.message(F.text == "реферальная система 👥")
async def referral_system(message: types.Message):
    user_id = message.from_user.id

    cursor.execute("SELECT money, referrals_count FROM users WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()

    if result:
        money, referrals_count = result
        ref_link = f"https://t.me/{(await bot.get_me()).username}?start={user_id}"
        await message.answer(
            f"👥 Ваша реферальная система:\n"
            f"(выплата будет произведена на 250 подписчиков в тгк)\n\n"
            f"💰 баланс: {money}₽\n"
            f"📊 количество рефералов: {referrals_count}\n\n"
            f"реферальная ссылка:\n<code>{ref_link}</code>",
            parse_mode="HTML"
        )




@dp.message(F.text.startswith("/stats"))
async def stats_handler(message: Message):
    if await check_subscription(message.from_user.id):
        parts = message.text.strip().split()
        _, nickname, from_date_str, to_date_str = parts
        sent_message = await message.answer("⏳ подожди генерации ≈ полминуты")
        await sent_message.edit_text(str(await stats(nickname,  from_date_str, to_date_str)))
    else:
        await message.answer(
            text="🔒 сначала подписка",
            reply_markup=get_subscribe_button()
        )

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())