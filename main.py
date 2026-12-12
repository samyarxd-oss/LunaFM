import logging
import random
import time
import os
import asyncio
from aiohttp import web
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.enums import ChatType
from motor.motor_asyncio import AsyncIOMotorClient

# --- بارگذاری متغیرهای محیطی ---
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
MONGO_URI = os.getenv("MONGO_URI")
PORT = int(os.environ.get("PORT", 8080))

# --- تنظیمات اولیه ---
SPONSOR_CHANNEL = "@Magic_playlist"
ADMINS = [8222258608, 8871307379, 8819768041]

bot = Bot(token=TOKEN)
dp = Dispatcher()

# --- اتصال به دیتابیس MongoDB ---
cluster = AsyncIOMotorClient(MONGO_URI)
db = cluster["LunaGame"]
users_collection = db["users"]

# --- وضعیت‌های ثبت‌نام ---
class RegisterState(StatesGroup):
    waiting_for_name = State()

# --- وب‌سرور برای Render و UptimeRobot ---
async def handle(request):
    return web.Response(text="Luna Bot is Alive!")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logging.info(f"Web server started on port {PORT}")

# --- تابع چک کردن عضویت در کانال ---
async def is_member(user_id):
    try:
        member = await bot.get_chat_member(chat_id=SPONSOR_CHANNEL, user_id=user_id)
        return member.status in ["member", "administrator", "creator"]
    except Exception as e:
        logging.error(f"Error checking membership: {e}")
        return False

# --- دکمه‌های اصلی ---
def get_main_keyboard():
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐱 مزرعه گربه‌ها", callback_data="farm")],
        [InlineKeyboardButton(text="➕ افزودن به گروه خودت", url="https://t.me/LunaFMbot?startgroup=true")]
    ])
    return kb

# --- دکمه‌های شیشه‌ای help ---
def get_help_keyboard():
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ افزودن به گروه خودت", url="https://t.me/LunaFMbot?startgroup=true")]
    ])
    return kb

# --- تابع محاسبه و ذخیره XP ---
async def add_xp_and_check_level(user_id, xp_amount):
    user = await users_collection.find_one({"user_id": user_id})
    if not user:
        return None
    
    new_xp = user["luna_xp"] + xp_amount
    new_level = new_xp // 10
    new_age = 2 + (new_level // 2)
    
    is_max = new_age >= 90
    if is_max:
        new_age = 90
        new_level = 180
    
    await users_collection.update_one(
        {"user_id": user_id},
        {"$set": {
            "luna_xp": new_xp,
            "luna_level": new_level,
            "luna_age": new_age
        }}
    )
    return {"xp": new_xp, "level": new_level, "age": new_age, "is_max": is_max}

# --- دستور تست ---
@dp.message(Command("test"))
async def cmd_test(message: types.Message):
    await message.answer("✅ ربات توی گروه زنده‌ست و داره پیام‌ها رو می‌خونه!")

# --- دستور دیباگ (خیلی مهم!) ---
@dp.message(Command("debug"))
async def cmd_debug(message: types.Message):
    user_id = message.from_user.id
    text = (
        f"🔍 **وضعیت دیباگ:**\n"
        f"آیدی شما: `{user_id}`\n"
        f"چت فعلی: `{message.chat.type}`\n\n"
    )
    
    # چک دیتابیس
    try:
        user = await users_collection.find_one({"user_id": user_id})
        if user:
            text += "✅ شما توی دیتابیس ثبت‌نام کردی.\n"
            text += f"اسم ثبت‌شده: `{user.get('name')}`\n"
            text += f"پوینت: `{user.get('luna_points')}`\n"
        else:
            text += "❌ شما توی دیتابیس **ثبت‌نام نکردی**!\n(این یعنی ربات به همین دلیل جواب نمی‌ده)\n"
    except Exception as e:
        text += f"❌ خطا در اتصال به دیتابیس: `{e}`\n"
        
    # چک عضویت
    if await is_member(user_id):
        text += "✅ شما عضو کانال اسپانسر هستید.\n"
    else:
        text += "❌ شما عضو کانال اسپانسر **نیستید**!\n"
        
    await message.answer(text, parse_mode="Markdown")

# --- دستور /start ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    
    if not await is_member(user_id):
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 عضویت در کانال", url="https://t.me/Magic_playlist")],
            [InlineKeyboardButton(text="✅ عضو شدم", callback_data="check_join")]
        ])
        await message.answer("برای استفاده از ربات لطفاً اول در کانال ما عضو شوید:", reply_markup=kb)
        return

    if message.chat.type == ChatType.PRIVATE:
        private_welcome = (
            "درود ! من لونام 😶\n"
            "من یه فمبویم 👈👉\n"
            "اگه میخوای منو بشناسی منو باید بیاری تو گروهتون !\n"
            "آیدی من یعنی @LunaFMbot رو بده بهش و بگو منو عضو کنه^^\n"
            "اگه خودت مالکی کافیه بزنی رو دکمه زیر 👇"
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ افزودن به گروه", url="https://t.me/LunaFMbot?startgroup=true")]
        ])
        await message.answer(private_welcome, reply_markup=kb)
        
        user = await users_collection.find_one({"user_id": user_id})
        if not user:
            await message.answer("راستی! اسم منو چی میزاری؟😶")
            await state.set_state(RegisterState.waiting_for_name)
            
    else:
        group_welcome = (
            "من لونام :) یه فمبوی بازیگوش👈👉 !\n"
            "اگه میخوای باهام ارتباط بگیری باید بلد باشی چطوری باهام رفتار کنی^^ "
            "و اگر نه باهات دوست نمیشم😶\n"
            "کافیه از /help استفاده کنی !"
        )
        await message.answer(group_welcome)
        
        user = await users_collection.find_one({"user_id": user_id})
        if not user:
            await message.answer("حالا بگو ببینم، اسم منو چی میزاری؟😶")
            await state.set_state(RegisterState.waiting_for_name)
        else:
            await message.answer(f"خوش برگشتی {user['name']}! 🐱", reply_markup=get_main_keyboard())

# --- دکمه بررسی عضویت ---
@dp.callback_query(F.data == "check_join")
async def check_join_callback(callback: types.CallbackQuery, state: FSMContext):
    if await is_member(callback.from_user.id):
        await callback.message.edit_text("✅ عضو شدی! حالا /start رو بزن.")
    else:
        await callback.answer("❌ هنوز عضو نشدی!", show_alert=True)

# --- دریافت اسم (ثبت‌نام) ---
@dp.message(RegisterState.waiting_for_name, F.text)
async def process_name(message: types.Message, state: FSMContext):
    if message.text.startswith('/'):
        await message.answer("لطفاً اسمت رو بدون اسلش (/) بفرست! 😅")
        return
        
    user_name = message.text.strip()
    user_id = message.from_user.id
    
    existing_user = await users_collection.find_one({"user_id": user_id})
    if existing_user:
        await state.clear()
        await message.answer("شما قبلاً ثبت‌نام کردی! 🐱")
        return

    new_user = {
        "user_id": user_id,
        "name": user_name,
        "luna_points": 0,
        "luna_xp": 0,
        "luna_level": 1,
        "luna_age": 2,
        "luna_hunger": 100,
        "inventory": {"milk": 0, "strawberry": 0, "cake": 0},
        "is_blocked": False,
        "last_hunger_update": time.time()
    }
    
    await users_collection.insert_one(new_user)
    
    await message.answer(
        f"وقتی گفت بگو یعنی الان اسمم **{user_name}** شده؟؟؟ چه باحاله🤗\n"
        "من الان ۲ سالمه D: اگه می‌خوای باهم ارتباط بگیری از /help استفاده کن",
        reply_markup=get_main_keyboard()
    )
    await state.clear()

# --- دستور /help ---
@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    if not await is_member(message.from_user.id):
        return await message.answer("لطفاً اول در کانال @Magic_playlist عضو شوید.")
    
    help_text = """
🌙 **درود! من لونام، راهنمای تو توی این بازی!** 🐱

بذار سریع بهت بگم چطور با من بازی کنی:

**1️⃣ صدا زدن من (Luna Call)**
منو صدا بزن تا بهت لونا پوینت بدم! 

**2️⃣ مراقب من باش (Hunger)**
من هم گشنه می‌شم! 🥺 از **سوپرمارکت** برام غذا بخر.

**3️⃣ نوازش من (Pet)**
دکمه‌ی **«نازم کن»** رو بزن تا بهت جایزه بدم! 

**4️⃣ شکار موش (Catch the Mouse)**
یه موش بین ۳ سوراخ قایم شده. اگه درست حدس بزنی، جایزه می‌گیری! 🐭

**5️⃣ ماینر (Miner)**
یه ماینر بخر و بذار برات لونا پوینت دربیاره! ⛏️

**6️⃣ مزرعه گربه‌ها (Cat Farm)**
گربه بخر، بهشون شیر بده تا بزرگ بشن و تولیدمثل کنن! 🐱

**7️⃣ بازار مالی لونا (Luna Exchange)**
توی بازار مالی من، **لونا ارز** بخر و بفروش! 📈 

**8️⃣ سطح و سن من (Level & Age)**
اگه منو به سن ۹۰ برسونی، تگ **MAX (ریش سفید)** می‌گیری! 👑

**9️⃣ لیدربرد (Leaderboard)**
با بقیه کاربرا رقابت کن و ببین کی بالاتر از همه‌ست! 🏆

✨ **حالا برو صدام کن، منتظرتم!** 🌙🐱
    """
    await message.answer(help_text, parse_mode="Markdown", reply_markup=get_help_keyboard())

# --- دستور پنل ---
@dp.message(F.text.lower() == "پنل")
async def cmd_panel(message: types.Message):
    user_id = message.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    
    if not user:
        return await message.answer("لطفاً اول /start رو بزن.")
        
    panel_text = (
        f"👤 **پنل کاربری شما**\n"
        f"📛 اسم لونا: **{user['name']}**\n"
        f"📈 لول: **{user['luna_level']}** (XP: {user['luna_xp']})\n"
        f"🎂 سن لونا: **{user['luna_age']} سال**\n"
        f"💰 لونا پوینت: **{user['luna_points']}**\n"
        f"🍼 گشنگی: **{user['luna_hunger']}٪**\n\n"
        f"🐱 تعداد گربه‌ها: 0 (به زودی)\n"
        f"⛏️ لول ماینر: 0 (به زودی)"
    )
    await message.answer(panel_text, parse_mode="Markdown", reply_markup=get_main_keyboard())

# --- تابع مشترک برای پاسخ دادن به لونا ---
async def luna_response(message: types.Message):
    user_id = message.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    
    if user and user.get("is_blocked"):
        return await message.answer("⛔ دسترسی شما توسط ادمین بسته شده.")
    
    if not await is_member(user_id):
        return await message.answer("لطفاً اول در کانال @Magic_playlist عضو شوید.")
    
    if not user:
        return await message.answer("هنوز اسم منو انتخاب نکردی! برو /start رو بزن تا باهام آشنا بشی 🐱")
    
    if user_id in ADMINS:
        return await message.answer("👑 ادمین عزیز! لول و موجودی شما همیشه MAX است.")

    earned_points = random.randint(1, 5)
    
    await users_collection.update_one(
        {"user_id": user_id},
        {"$inc": {"luna_points": earned_points}}
    )
    
    await add_xp_and_check_level(user_id, 2)
    
    luna_gallery = [
        {"photo": "https://i.postimg.cc/jd6CJ7XP/In-Shot-20261212-034926121.jpg", "caption": f"H-Hey Hi ! چطوری🥺\nلونا پوینت میخوای ؟ بفرما **{earned_points} لونا پوینت** :)"},
        {"photo": "https://i.postimg.cc/sXwR55X7/In-Shot-20261212-042157285.jpg", "caption": f"𝖣𝗈ᑲɑ𝗋౿ 𝖫υ𐓣ɑρ𝗈ꪱᜒ𐓣𝗍 ოꪱᜒƙ𝗁ɑɣ:)?? **{earned_points} لونا پوینت** ִ ࣪𖤐.ᐟ"},
        {"photo": "https://i.postimg.cc/7L14YFyf/In-Shot-20261212-042237185.jpg", "caption": f"Hꪱׁׅ  ꩇׁׅ݊ᨮ꫶ׁׅ֮ ɑׁׅ֮ꪀׁׅᧁׁꫀׁׅܻᥣׁׅ֪  𝜗𝜚⋆₊˚ \n**{earned_points} لونا پوینت** ⋆˚꩜｡"},
        {"photo": "https://i.postimg.cc/QMZsDXwW/In-Shot-20261212-042301689.jpg", "caption": f"انقدر صدام نکن بیترادب😿 ولی میبخشمت👈👉 **{earned_points} لونا پوینت**"}
    ]
    
    chosen = random.choice(luna_gallery)
    
    try:
        await message.answer_photo(photo=chosen["photo"], caption=chosen["caption"], parse_mode="Markdown")
    except Exception as e:
        logging.error(f"Photo send error: {e}")
        await message.answer(chosen["caption"], parse_mode="Markdown")

# --- ثبت هندلر کامند /luna ---
@dp.message(Command("luna", "لونا"))
async def on_luna_command(message: types.Message):
    await luna_response(message)

# --- ثبت هندلر متن عادی ---
@dp.message(F.text.lower().contains("لونا") | F.text.lower().contains("luna"))
async def on_luna_called(message: types.Message):
    await luna_response(message)

# --- اجرای همزمان وب‌سرور و ربات ---
async def main():
    logging.basicConfig(level=logging.INFO)
    await start_web_server()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
