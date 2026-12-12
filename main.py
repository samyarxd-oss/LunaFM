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
    except:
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
        [InlineKeyboardButton(text="📊 پنل من", callback_data="show_panel")],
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
@dp.message(RegisterState.waiting_for_name)
async def process_name(message: types.Message, state: FSMContext):
    if not message.text:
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
        "last_pet_time": 0,
        "last_mouse_time": 0,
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
منو صدا بزن تا بهت لونا پوینت بدم! (ولی حواست باشه هر چند دقیقه یک بار، وگرنه ازت سوال ریاضی می‌پرسم 😼)

**2️⃣ مراقب من باش (Hunger)**
من هم گشنه می‌شم! 🥺 از **سوپرمارکت** برام غذا بخر. (توت‌فرنگی و کیک بیشتر از شیر بهم انرژی می‌دن!)

**3️⃣ نوازش من (Pet)**
دکمه‌ی **«نازم کن»** رو بزن تا بهت جایزه بدم! (هر ۳ دقیقه یک بار)

**4️⃣ شکار موش (Catch the Mouse)**
یه موش بین ۳ سوراخ قایم شده. اگه درست حدس بزنی، جایزه می‌گیری! 🐭

**5️⃣ ماینر (Miner)**
یه ماینر بخر و بذار برات لونا پوینت دربیاره! ⛏️ می‌تونی ارتقاش بدی که بیشتر پوینت بده.

**6️⃣ مزرعه گربه‌ها (Cat Farm)**
گربه بخر، بهشون شیر بده تا بزرگ بشن و تولیدمثل کنن! 🐱 هر بچه گربه‌ی جدید برات لونا پوینت میاره.

**7️⃣ بازار مالی لونا (Luna Exchange)**
اگه می‌خوای حرفه‌ای بشی، توی بازار مالی من، **لونا ارز** بخر و بفروش! 📈 قیمت‌ها لحظه‌ای تغییر می‌کنن.

**8️⃣ سطح و سن من (Level & Age)**
با گرفتن XP، لول و سن من بالا می‌ره. اگه منو به سن ۹۰ برسونی، تگ **MAX (ریش سفید)** می‌گیری! 👑

**9️⃣ لیدربرد (Leaderboard)**
با بقیه کاربرا رقابت کن و ببین کی بالاتر از همه‌ست! 🏆

✨ **حالا برو صدام کن، منتظرتم!** 🌙🐱
    """
    await message.answer(help_text, parse_mode="Markdown", reply_markup=get_help_keyboard())

# --- دکمه پنل و اینفو ---
@dp.callback_query(F.data == "show_panel")
async def show_panel_callback(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    
    if not user:
        return await callback.answer("لطفاً اول /start رو بزن.", show_alert=True)
        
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
    
    await callback.message.edit_text(panel_text, parse_mode="Markdown", reply_markup=get_main_keyboard())

# --- دستور پنل (متنی) ---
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

# --- صدا زدن لونا (کامل با XP و سیستم ضد اسپم) ---
@dp.message(F.text.lower().in_(["لونا", "luna"]))
async def on_luna_called(message: types.Message):
    user_id = message.from_user.id
    
    # 1. چک کردن بلاک بودن
    user = await users_collection.find_one({"user_id": user_id})
    if user and user.get("is_blocked"):
        return await message.answer("⛔ دسترسی شما توسط ادمین بسته شده.")
    
    # 2. چک جویین اجباری
    if not await is_member(user_id):
        return await message.answer("لطفاً اول در کانال @Magic_playlist عضو شوید.")
    
    # 3. اگه کاربر ثبت‌نام نکرده باشه
    if not user:
        await message.answer("لطفاً اول /start رو بزن.")
        return
    
    # 4. ادمین‌ها
    if user_id in ADMINS:
        return await message.answer_photo(photo="https://i.postimg.cc/jd6CJ7XP/In-Shot-20261212-034926121.jpg", caption="👑 ادمین عزیز! لول و موجودی شما همیشه MAX است.")

    # 5. سیستم کول‌داون و ضد اسپم
    current_time = time.time()
    last_call = user.get("last_luna_call", 0)
    
    if current_time - last_call < 120:
        spam_count = user.get("spam_count", 0) + 1
        await users_collection.update_one({"user_id": user_id}, {"$set": {"spam_count": spam_count}})
        
        if spam_count > 3:
            math_questions = [
                ("و-وایسا ! 2+2 چند میشه:)؟", "4"),
                ("صبر کن 👈👉 2×2 تا چندتا میشه^^", "4"),
                ("3+5 چندتا میشه ؟🥺", "8"),
                ("5+5 میشه چند بابا/مامان؟", "10")
            ]
            q, a = random.choice(math_questions)
            await users_collection.update_one({"user_id": user_id}, {"$set": {"current_question": a}})
            return await message.answer(f"{q}\n\n(جواب رو توی جمله‌ت بگو!)")
        else:
            return await message.answer("هنوز خسته‌ام، یه کم دیگه صبر کن! 😴")
    
    # 6. اگر تایمر تموم شده، جایزه بده
    earned_points = random.randint(1, 5)
    
    await users_collection.update_one(
        {"user_id": user_id},
        {"$set": {
            "last_luna_call": current_time,
            "spam_count": 0
        },
        "$inc": {"luna_points": earned_points}}
    )
    
    await add_xp_and_check_level(user_id, 2)
    
    luna_gallery = [
        {"photo": "https://i.postimg.cc/jd6CJ7XP/In-Shot-20261212-034926121.jpg", "caption": f"H-Hey Hi ! چطوری🥺\nلونا پوینت میخوای ؟ بفرما **{earned_points} لونا پوینت** :)"},
        {"photo": "https://i.postimg.cc/sXwR55X7/In-Shot-20261212-042157285.jpg", "caption": f"𝖣𝗈ᑲɑ𝗋౿ 𝖫υ𐓣ɑρ𝗈ꪱᜒ𐓣𝗍 ოꪱᜒƙ𝗁ɑɣ:)?? **{earned_points} لونا پوینت** ִ ࣪𖤐.ᐟ"},
        {"photo": "https://i.postimg.cc/7L14YFyf/In-Shot-20261212-042237185.jpg", "caption": f"Hꪱׁׅ  ꩇׁׅ݊ᨮ꫶ׁׅ֮ ɑׁׅ֮ꪀׁׅᧁׁꫀׁׅܻᥣׁׅ֪  𝜗𝜚⋆₊˚ \n**{earned_points} لونا پوینت** ⋆˚꩜｡"},
        {"photo": "https://i.postimg.cc/QMZsDXwW/In-Shot-20261212-042301689.jpg", "caption": f"انقدر صدام نکن بیترادب😿 ولی میبخشمت👈👉 **{earned_points} لونا پوینت**"}
    ]
    
    chosen = random.choice(luna_gallery)
    await message.answer_photo(photo=chosen["photo"], caption=chosen["caption"], parse_mode="Markdown")

# --- هندل کردن جواب سوال ریاضی ---
@dp.message(F.text)
async def handle_math_answer(message: types.Message):
    user_id = message.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    
    if user and "current_question" in user:
        correct_answer = user["current_question"]
        if correct_answer in message.text:
            await users_collection.update_one({"user_id": user_id}, {"$unset": {"current_question": ""}})
            earned = random.randint(1, 5)
            await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": earned}})
            await add_xp_and_check_level(user_id, 2)
            return await message.answer(f"آفرین! درست جواب دادی. بفرما **{earned} لونا پوینت** 🎀")
        else:
            await users_collection.update_one({"user_id": user_id}, {"$unset": {"current_question": ""}})
            return await message.answer("ببخشید ولی زدم گوگل جوابت اشتباه بود لونا نمیدم قهرم:(")

# --- اجرای همزمان وب‌سرور و ربات ---
async def main():
    logging.basicConfig(level=logging.INFO)
    await start_web_server()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
