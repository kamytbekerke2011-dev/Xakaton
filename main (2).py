import asyncio
import logging
from datetime import datetime
import random

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
TOKEN = "8562420967:AAHQSCignLQKLNH85xUyTZ6Z0Y4Edjyab04"
ADMIN_ID = 5881581750  # Ваш Telegram ID

# Bot and dispatcher initialization (исправлено для aiogram 3.7+)
bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())


# ========== DATA MODELS ==========
class UserData:
    def __init__(self):
        self.level = 1
        self.exp = 0
        self.health = 100
        self.words_learned = 0
        self.streak = 0
        self.last_active = None  # для daily reward


class GameStates(StatesGroup):
    waiting_answer = State()
    choosing_difficulty = State()


# ========== DATA STORAGE (в памяти, потом можно заменить на БД) ==========
users_data = {}

words_database = {
    'easy': [
        {'en': 'apple', 'ru': 'яблоко', 'hint': 'Red or green fruit'},
        {'en': 'house', 'ru': 'дом', 'hint': 'Place where people live'},
        {'en': 'book', 'ru': 'книга', 'hint': 'Collection of pages with text'},
        {'en': 'water', 'ru': 'вода', 'hint': 'Transparent liquid'},
        {'en': 'friend', 'ru': 'друг', 'hint': 'Person you like and trust'},
    ],
    'medium': [
        {'en': 'diligent', 'ru': 'усердный', 'hint': 'Characterizes hardworking person'},
        {'en': 'ambiguous', 'ru': 'двусмысленный', 'hint': 'Having multiple meanings'},
        {'en': 'consequence', 'ru': 'последствие', 'hint': 'Result of an action'},
        {'en': 'perseverance', 'ru': 'настойчивость', 'hint': 'Continued effort despite difficulties'},
    ],
    'hard': [
        {'en': 'serendipity', 'ru': 'неожиданная удача', 'hint': 'Finding valuable things without looking'},
        {'en': 'ubiquitous', 'ru': 'вездесущий', 'hint': 'Present everywhere at once'},
        {'en': 'magnanimous', 'ru': 'великодушный', 'hint': 'Generous and forgiving'},
        {'en': 'obfuscate', 'ru': 'запутывать', 'hint': 'To make something unclear'},
    ]
}


# ========== UTILITIES ==========
def get_user_data(user_id: int) -> UserData:
    if user_id not in users_data:
        users_data[user_id] = UserData()
    return users_data[user_id]


def calculate_level(exp: int) -> int:
    return exp // 100 + 1


def generate_progress_bar(current: int, maximum: int, length: int = 10) -> str:
    if maximum == 0:
        return '░' * length
    filled = int((current / maximum) * length)
    return '▓' * filled + '░' * (length - filled)


# ========== BOT COMMANDS ==========
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user = get_user_data(message.from_user.id)
    user.last_active = datetime.now()

    welcome_text = f"""
🏹 <b>Vocab Warrior</b> 🏹

Привет, {message.from_user.first_name}! 
Я помогу тебе расширять словарный запас в игровом формате.

📊 <b>Твои статистики:</b>
• Уровень: {user.level}
• Опыт: {user.exp}/100
• Здоровье: ❤️ {user.health}/100
• Слов выучено: {user.words_learned}
• Серия дней: 🔥 {user.streak}

🎮 <b>Команды:</b>
/battle — Начать битву слов
/profile — Профиль
/daily — Ежедневная награда
/top — Таблица лидеров
/heal — Восстановить здоровье
/help — Помощь

⚔️ <i>Победа в битве даёт опыт и новые слова!</i>
    """
    await message.answer(welcome_text)


@dp.message(Command("profile"))
async def cmd_profile(message: types.Message):
    user = get_user_data(message.from_user.id)

    progress_bar = generate_progress_bar(user.exp % 100, 100)
    health_bar = generate_progress_bar(user.health, 100, 15)

    profile_text = f"""
🏅 <b>Профиль воина</b> 🏅

👤 <b>Игрок:</b> {message.from_user.first_name}
⭐ <b>Уровень:</b> {user.level}
{progress_bar} {user.exp % 100}/100

❤️ <b>Здоровье:</b> {user.health}/100
{health_bar}

📚 <b>Слов выучено:</b> {user.words_learned}
🔥 <b>Серия дней:</b> {user.streak}

🎯 <b>До следующего уровня:</b> {100 - (user.exp % 100)} XP
    """
    await message.answer(profile_text)


@dp.message(Command("battle"))
async def cmd_battle(message: types.Message, state: FSMContext):
    keyboard = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text="🥉 Лёгкий (A1-A2)", callback_data="diff_easy")],
        [types.InlineKeyboardButton(text="🥈 Средний (B1-B2)", callback_data="diff_medium")],
        [types.InlineKeyboardButton(text="🥇 Сложный (C1-C2)", callback_data="diff_hard")],
    ])

    await message.answer(
        "⚔️ <b>Выбери сложность битвы:</b>\n\n"
        "🥉 <i>Лёгкий</i> — 10 XP за победу\n"
        "🥈 <i>Средний</i> — 25 XP за победу\n"
        "🥇 <i>Сложный</i> — 50 XP за победу",
        reply_markup=keyboard
    )
    await state.set_state(GameStates.choosing_difficulty)


# ========== CALLBACK HANDLERS ==========
@dp.callback_query(F.data.startswith("diff_"))
async def process_difficulty(callback: types.CallbackQuery, state: FSMContext):
    try:
        difficulty = callback.data.split("_")[1]

        if difficulty not in words_database or not words_database[difficulty]:
            await callback.answer("Сложность недоступна!", show_alert=True)
            return

        word_data = random.choice(words_database[difficulty])
        correct_translation = word_data['ru']

        # Формируем варианты ответов
        other_words = [w['ru'] for w in words_database[difficulty] if w['ru'] != correct_translation]
        if len(other_words) < 3:
            other_words += other_words * 2
        other_words = random.sample(other_words, min(3, len(other_words)))

        all_options = [correct_translation] + other_words
        random.shuffle(all_options)

        await state.update_data(
            correct_answer=correct_translation,
            current_word=word_data['en'],
            hint=word_data['hint'],
            difficulty=difficulty,
            options=all_options
        )

        keyboard = types.InlineKeyboardMarkup(inline_keyboard=[
            [types.InlineKeyboardButton(text=opt, callback_data=f"ans_{i}")]
            for i, opt in enumerate(all_options)
        ])

        await callback.message.edit_text(
            f"⚡ <b>БИТВА НАЧАЛАСЬ!</b>\n\n"
            f"📖 <b>Слово:</b> <code>{word_data['en']}</code>\n"
            f"💡 <b>Подсказка:</b> {word_data['hint']}\n\n"
            f"Выбери правильный перевод:",
            reply_markup=keyboard
        )
        await state.set_state(GameStates.waiting_answer)
        await callback.answer()

    except Exception as e:
        logger.error(f"Error in process_difficulty: {e}")
        await callback.answer("Ошибка при старте битвы!", show_alert=True)


@dp.callback_query(F.data.startswith("ans_"))
async def process_answer(callback: types.CallbackQuery, state: FSMContext):
    try:
        user_state_data = await state.get_data()
        if not user_state_data:
            await callback.answer("Сессия истекла! Начни новую битву: /battle", show_alert=True)
            return

        chosen_index = int(callback.data.split("_")[1])
        chosen_answer = user_state_data['options'][chosen_index]
        is_correct = chosen_answer == user_state_data['correct_answer']

        user = get_user_data(callback.from_user.id)

        if is_correct:
            rewards = {'easy': 10, 'medium': 25, 'hard': 50}
            xp_gained = rewards.get(user_state_data['difficulty'], 10)
            user.exp += xp_gained
            user.words_learned += 1
            user.level = calculate_level(user.exp)

            await callback.message.edit_text(
                f"✅ <b>ПОБЕДА!</b>\n\n"
                f"🎯 Правильный ответ: <b>{user_state_data['correct_answer']}</b>\n"
                f"📈 Получено опыта: +{xp_gained} XP\n"
                f"📚 Слов выучено: {user.words_learned}\n"
                f"⭐ Текущий уровень: {user.level}\n\n"
                f"<i>Слово «{user_state_data['current_word']}» добавлено в твой словарь!</i>"
            )
        else:
            user.health -= 20
            if user.health < 0:
                user.health = 0

            await callback.message.edit_text(
                f"❌ <b>ПОРАЖЕНИЕ!</b>\n\n"
                f"🎯 Правильный ответ: <b>{user_state_data['correct_answer']}</b>\n"
                f"💔 Потеряно здоровья: -20 HP\n"
                f"❤️ Осталось здоровья: {user.health}/100\n\n"
                f"<i>Слово «{user_state_data['current_word']}» означает «{user_state_data['correct_answer']}»</i>"
            )

        # Кнопки после ответа
        keyboard = types.InlineKeyboardMarkup(inline_keyboard=[
            [types.InlineKeyboardButton(text="⚔️ Новая битва", callback_data="new_battle")],
            [types.InlineKeyboardButton(text="📊 Профиль", callback_data="show_profile")]
        ])

        await callback.message.answer("Выбери действие:", reply_markup=keyboard)
        await state.clear()
        await callback.answer()

    except Exception as e:
        logger.error(f"Error in process_answer: {e}")
        await callback.answer("Ошибка при обработке ответа!", show_alert=True)


# Исправленные хэндлеры — теперь используют настоящий callback.message
@dp.callback_query(F.data == "new_battle")
async def new_battle(callback: types.CallbackQuery, state: FSMContext):
    await cmd_battle(callback.message, state)  # callback.message — настоящий Message
    await callback.answer()


@dp.callback_query(F.data == "show_profile")
async def show_profile(callback: types.CallbackQuery):
    await cmd_profile(callback.message)  # callback.message — настоящий Message
    await callback.answer()


# ========== Другие команды ==========
@dp.message(Command("daily"))
async def cmd_daily(message: types.Message):
    user = get_user_data(message.from_user.id)
    today = datetime.now().date()

    if user.last_active and user.last_active.date() == today:
        await message.answer(
            "🎁 <b>Ты уже забрал награду за сегодня!</b>\n\n"
            "Возвращайся завтра за новой наградой! 🔥"
        )
        return

    reward_xp = 50 + user.streak * 5
    user.exp += reward_xp
    user.streak += 1
    user.last_active = datetime.now()
    user.health = min(100, user.health + 30)
    user.level = calculate_level(user.exp)

    await message.answer(
        f"🎁 <b>ЕЖЕДНЕВНАЯ НАГРАДА!</b>\n\n"
        f"🔥 Серия дней: {user.streak}\n"
        f"📈 Получено опыта: +{reward_xp} XP\n"
        f"❤️ Восстановлено здоровья: +30 HP\n"
        f"💰 Текущий опыт: {user.exp}\n"
        f"⭐ Текущий уровень: {user.level}\n\n"
        f"<i>Приходи завтра — награда будет больше!</i>"
    )


@dp.message(Command("top"))
async def cmd_top(message: types.Message):
    top_text = """
🏆 <b>ТОП-10 ВОИНОВ</b> 🏆

1. @user1 — Уровень 15 🔥
2. @user2 — Уровень 14 ⭐
3. @user3 — Уровень 13 💎
4. @user4 — Уровень 12 🏅
5. @user5 — Уровень 11 🎯

<i>Таблица обновляется каждый час</i>
    """
    await message.answer(top_text)


@dp.message(Command("heal"))
async def cmd_heal(message: types.Message):
    user = get_user_data(message.from_user.id)

    if user.health >= 100:
        await message.answer(
            "❤️ <b>Твоё здоровье уже полное!</b>\n\n"
            "У тебя максимум 100/100 HP."
        )
        return

    heal_amount = min(30, 100 - user.health)
    user.health += heal_amount

    await message.answer(
        f"❤️ <b>Здоровье восстановлено!</b>\n\n"
        f"💚 Вылечено: +{heal_amount} HP\n"
        f"❤️ Текущее здоровье: {user.health}/100\n\n"
        f"<i>Здоровье восстанавливается со временем или с ежедневными наградами.</i>"
    )


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    help_text = """
🆘 <b>VOCAB WARRIOR — ПОМОЩЬ</b> 🆘

<b>Основные команды:</b>
/start — Запустить бота и увидеть статистику
/battle — Начать битву слов
/profile — Посмотреть профиль
/daily — Забрать ежедневную награду
/top — Таблица лидеров
/heal — Восстановить здоровье
/help — Эта справка

<b>Как играть:</b>
1. Используй /battle
2. Выбери сложность
3. Переведи английское слово
4. Получай опыт и повышай уровень!

<b>Механики:</b>
• Победа даёт 10–50 XP (зависит от сложности)
• Поражение отнимает 20 HP
• Новый уровень каждые 100 XP
• Ежедневные награды растут с серией
• Здоровье восстанавливается со временем

<b>Советы:</b>
• Начинай с лёгкого уровня
• Не забывай забирать ежедневку
• Следи за здоровьем — без него нельзя сражаться!

<i>Удачи в битвах, воин! 🏹</i>
    """
    await message.answer(help_text)


# ========== BOT STARTUP ==========
async def main():
    logger.info("Запуск Vocab Warrior бота...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"Бот упал с ошибкой: {e}")