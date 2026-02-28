import asyncio
import logging
import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

BOT_TOKEN = "8788761896:AAHTvAgWvgS01WbrD6T12EvYtmmDvCixsEg"
ADMIN_ID = 7314641258
DB_PATH = "taomlar.db"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# ================= FSM =================
class TaomQoshish(StatesGroup):
    nomi = State()
    narxi = State()
    rasm = State()
    kategoriya = State()

# ================= KLAVIATURALAR =================
def admin_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Taom qo'shish"), KeyboardButton(text="❌ Taom o'chirish")],
            [KeyboardButton(text="📊 Statistika")],
            [KeyboardButton(text="🍽 Milliy taomlar"), KeyboardButton(text="🥙 Turk taomlar"), KeyboardButton(text="🥤 Ichimliklar")]
        ],
        resize_keyboard=True
    )

def user_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🍽 Milliy taomlar"), KeyboardButton(text="🥙 Turk taomlar"), KeyboardButton(text="🥤 Ichimliklar")]
        ],
        resize_keyboard=True
    )

def is_admin(user_id):
    return user_id == ADMIN_ID

# ================= START =================
@dp.message(Command("start"))
async def start_handler(message: Message):
    if is_admin(message.from_user.id):
        await message.answer("Admin panelga xush kelibsiz", reply_markup=admin_kb())
    else:
        await message.answer("Xush kelibsiz", reply_markup=user_kb())

# ================= STATISTIKA =================
@dp.message(F.text == "📊 Statistika")
async def stat_handler(message: Message):
    if not is_admin(message.from_user.id):
        return
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT COUNT(*) FROM taomlar WHERE kategoriya='milliy'")
        milliy_count = (await cursor.fetchone())[0]
        cursor = await db.execute("SELECT COUNT(*) FROM taomlar WHERE kategoriya='turk'")
        turk_count = (await cursor.fetchone())[0]
        cursor = await db.execute("SELECT COUNT(*) FROM taomlar WHERE kategoriya='ichimliklar'")
        ichimlik_count = (await cursor.fetchone())[0]
    await message.answer(
        f"Milliy taomlar: {milliy_count}\n"
        f"Turk taomlar: {turk_count}\n"
        f"Ichimliklar: {ichimlik_count}"
    )

# ================= TAOM QO'SHISH =================
@dp.message(F.text == "➕ Taom qo'shish")
async def taom_start(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await message.answer("Taom nomini kiriting:")
    await state.set_state(TaomQoshish.nomi)

@dp.message(TaomQoshish.nomi)
async def taom_nomi(message: Message, state: FSMContext):
    await state.update_data(nomi=message.text)
    await message.answer("Narxini kiriting:")
    await state.set_state(TaomQoshish.narxi)

@dp.message(TaomQoshish.narxi)
async def taom_narxi(message: Message, state: FSMContext):
    await state.update_data(narxi=message.text)
    await message.answer("Rasm yuboring:")
    await state.set_state(TaomQoshish.rasm)

@dp.message(TaomQoshish.rasm)
async def taom_rasm(message: Message, state: FSMContext):
    if not message.photo:
        await message.answer("Iltimos rasm yuboring.")
        return
    await state.update_data(rasm=message.photo[-1].file_id)
    await message.answer("Kategoriya tanlang: milliy, turk, ichimliklar")
    await state.set_state(TaomQoshish.kategoriya)

@dp.message(TaomQoshish.kategoriya)
async def taom_kategoriya(message: Message, state: FSMContext):
    kategoriya = message.text.lower()
    if kategoriya not in ["milliy", "turk", "ichimliklar"]:
        await message.answer("Faqat: milliy, turk yoki ichimliklar kiriting")
        return
    data = await state.get_data()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO taomlar (nomi, narxi, rasm, kategoriya) VALUES (?, ?, ?, ?)",
            (data["nomi"], data["narxi"], data["rasm"], kategoriya)
        )
        await db.commit()
    await message.answer(f"{data['nomi']} ({kategoriya}) qo'shildi ✅")
    await state.clear()

# ================= TAOM KO'RSATISH =================
async def show_category(message: Message, kategoriya: str):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT nomi, narxi, rasm FROM taomlar WHERE kategoriya=?", (kategoriya,))
        taomlar = await cursor.fetchall()
    if not taomlar:
        await message.answer("Hozircha hech narsa yo'q")
        return
    for t in taomlar:
        await message.answer_photo(photo=t[2], caption=f"{t[0]}\nNarxi: {t[1]}")

@dp.message(F.text == "🍽 Milliy taomlar")
async def show_milliy(message: Message):
    await show_category(message, "milliy")

@dp.message(F.text == "🥙 Turk taomlar")
async def show_turk(message: Message):
    await show_category(message, "turk")

@dp.message(F.text == "🥤 Ichimliklar")
async def show_ichimliklar(message: Message):
    await show_category(message, "ichimliklar")

# ================= TAOM O'CHIRISH =================
@dp.message(F.text == "❌ Taom o'chirish")
async def delete_taom_start(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer("O‘chirmoqchi bo‘lgan taom nomini kiriting:")

@dp.message()
async def delete_taom_process(message: Message):
    if not is_admin(message.from_user.id):
        return
    taom_nomi = message.text
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT * FROM taomlar WHERE nomi=?", (taom_nomi,))
        taom = await cursor.fetchone()
        if not taom:
            await message.answer("Bunday taom topilmadi ❌")
            return
        await db.execute("DELETE FROM taomlar WHERE nomi=?", (taom_nomi,))
        await db.commit()
    await message.answer(f"{taom_nomi} o‘chirildi ✅")

# ================= RUN =================
async def main():
    # DB yaratish
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS taomlar(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nomi TEXT,
            narxi TEXT,
            rasm TEXT,
            kategoriya TEXT
        )""")
        await db.commit()
    print("Bot ishladi 🚀")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())