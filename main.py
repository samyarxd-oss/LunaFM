import logging
import random
import time
import os
import asyncio
import re
from datetime import datetime
from aiohttp import web
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F, Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.enums import ChatType
from motor.motor_asyncio import AsyncIOMotorClient

# --- تنظیمات اولیه ---
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
MONGO_URI = os.getenv("MONGO_URI")
PORT = int(os.getenv("PORT", 8080))
SPONSOR_CHANNEL = "@Magic_playlist"
ADMINS = [8222258608, 8871307379, 8819768041]
LUNA_COIN_PRICE = 5.0

bot = Bot(token=TOKEN)
dp = Dispatcher()

# --- ساخت روترها ---
user_router = Router()
admin_router = Router()

# --- اتصال به دیتابیس ---
cluster = AsyncIOMotorClient(MONGO_URI)
db = cluster["LunaGame"]
users_collection = db["users"]
fights_collection = db["fights"]

class RegisterState(StatesGroup):
    waiting_for_name = State()
    waiting_for_new_name = State()

# --- وب‌سرور ---
async def handle(request): return web.Response(text="Luna Bot is Alive!")
async def start_web_server():
    app = web.Application(); app.router.add_get("/", handle)
    runner = web.AppRunner(app); await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT); await site.start()

async def is_member(user_id):
    try:
        member = await bot.get_chat_member(chat_id=SPONSOR_CHANNEL, user_id=user_id)
        return member.status in ["member", "administrator", "creator"]
    except: return False

def get_xp_bar(xp):
    filled = min(4, (xp % 10) // 2)
    return "●" * filled + "○" * (4 - filled)

def get_mention_html(name, user_id):
    safe_name = name if name else "کاربر"
    return f'<a href="tg://user?id={user_id}">{safe_name}</a>'

BAD_WORDS = ["فحش", "مادر", "کوس", "کیر", "جنده", "خارکسه", "حرومزاده", "بی ناموس", "سگ", "حرومی", "کونی", "کس"]

# --- کیبوردها ---
def get_main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="مای لونا😖", callback_data="menu_my_luna")],
        [InlineKeyboardButton(text="🐱 مزرعه گربه‌ها", callback_data="menu_farm"), InlineKeyboardButton(text="⛏️ ماینر", callback_data="menu_miner")],
        [InlineKeyboardButton(text="لونا ارز ( بیزینس💶)", callback_data="menu_exchange"), InlineKeyboardButton(text="🛒 سوپرمارکت", callback_data="menu_shop")],
        [InlineKeyboardButton(text="کارخونه فمبویا🍪", callback_data="menu_factory"), InlineKeyboardButton(text="لونا فرند🎀", callback_data="menu_luna_friend")],
        [InlineKeyboardButton(text="🏙️ شهر فمبوی‌ها", callback_data="menu_city"), InlineKeyboardButton(text="🐭 شکار موش", callback_data="menu_mouse")],
        [InlineKeyboardButton(text="🏆 لیدربرد", callback_data="menu_leaderboard")],
        [InlineKeyboardButton(text="➕ افزودن به گروه خودت", url="https://t.me/LunaFMbot?startgroup=true")]
    ])

def get_back_keyboard(callback_data="menu_main"):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت", callback_data=callback_data)]])

def get_join_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 عضویت در کانال", url="https://t.me/Magic_playlist")],
        [InlineKeyboardButton(text="✅ عضو شدم", callback_data="check_join")]
    ])

def get_admin_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 پیام همگانی", callback_data="admin_broadcast_help")],
        [InlineKeyboardButton(text="📊 آمار ربات", callback_data="admin_stats")],
        [InlineKeyboardButton(text="💰 راهنمای شارژ", callback_data="admin_charge_help")],
    ])

# --- توابع کمکی ---
async def process_user_stats(user_id):
    user = await users_collection.find_one({"user_id": user_id})
    if not user: return
    current_time = time.time()
    minutes_passed = int((current_time - user.get("last_hunger_update", current_time)) / 60)
    if minutes_passed > 0:
        new_hunger = max(0, user.get("luna_hunger", 100) - minutes_passed)
        await users_collection.update_one({"user_id": user_id}, {"$set": {"luna_hunger": new_hunger, "last_hunger_update": current_time}})

async def add_xp_and_check_level(user_id, xp_amount):
    user = await users_collection.find_one({"user_id": user_id})
    if not user: return
    new_xp = user["luna_xp"] + xp_amount
    new_level = new_xp // 10
    new_age = 2 + (new_level // 2)
    if new_age >= 90: new_age, new_level = 90, 180
    if new_age >= 10 and not user.get("city_10_bonus"):
        await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": 1000}, "$set": {"city_10_bonus": True}})
        try: await bot.send_message(user_id, "🎉 **شهر فمبوی‌ها برات باز شد✅️**\nلونا به ۱۰ سالگی رسید و ۱۰۰۰ لونا پوینت هدیه گرفت!")
        except: pass
    await users_collection.update_one({"user_id": user_id}, {"$set": {"luna_xp": new_xp, "luna_level": new_level, "luna_age": new_age}})

# --- تسک‌های پس‌زمینه ---
async def update_market_price():
    global LUNA_COIN_PRICE
    while True:
        LUNA_COIN_PRICE = max(0.1, round(LUNA_COIN_PRICE + random.uniform(-0.01, 0.01), 2))
        await asyncio.sleep(2)

async def background_tasks():
    while True:
        current_time = time.time()
        # (بقیه تسک‌های گربه، شهر و کارخانه اینجا قرار می‌گیرن)
        await asyncio.sleep(3600)

# ==========================================
# بخش کاربر (User Router)
# ==========================================

@user_router.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if not await is_member(user_id): return await message.reply("لطفاً اول در کانال ما عضو شوید:", reply_markup=get_join_keyboard())
    if message.chat.type == ChatType.PRIVATE:
        private_welcome = ("درود ! من لونام 😶\nمن یه فمبویم 👈👉\nاگه میخوای منو بشناسی منو باید بیاری تو گروهتون !\nآیدی من یعنی @LunaFMbot رو بده بهش و بگو منو عضو کنه^^\nاگه خودت مالکی کافیه بزنی رو دکمه زیر 👇")
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ افزودن به گروه", url="https://t.me/LunaFMbot?startgroup=true")]])
        await message.reply(private_welcome, reply_markup=kb)
    else:
        await message.reply("من لونام :) یه فمبوی بازیگوش👈👉 !\nاگه میخوای باهام ارتباط بگیری باید بلد باشی چطوری باهام رفتار کنی^^ و اگر نه باهات دوست نمیشم😶\nکافیه از /help استفاده کنی !")
        user = await users_collection.find_one({"user_id": user_id})
        if not user:
            await message.reply("س-سلام :) فکر کنم تو قراره صاحاب من باشی^^ اسم منو چی میزاری؟😶")
            await state.set_state(RegisterState.waiting_for_name)
        else: await message.reply(f"خوش برگشتی {user['name']}! 🐱", reply_markup=get_main_keyboard())

@user_router.message(RegisterState.waiting_for_name, F.text)
async def process_name(message: types.Message, state: FSMContext):
    if message.chat.type == ChatType.PRIVATE or message.text.startswith('/'): return
    user_name = message.text.strip()
    if any(bad in user_name.lower() for bad in BAD_WORDS): return await message.reply("ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔")
    if await users_collection.find_one({"user_id": message.from_user.id}):
        await state.clear(); return await message.reply("ثبت‌نام کردی!")
    await users_collection.insert_one({
        "user_id": message.from_user.id, "name": user_name, "luna_points": 0, "luna_xp": 0, "luna_level": 1, 
        "luna_age": 2, "luna_hunger": 100, "last_luna_call": 0, "last_hunger_update": time.time(),
        "inventory": {"milk": 0, "strawberry": 0, "cake": 0, "patch_patch": 0}, "collection": [],
        "cats": 0, "male_cats": 0, "female_cats": 0, "last_cat_birth": 0, "kittens": 0, "sick_kitten": False, 
        "miner_level": 0, "last_miner_collect": 0, "luna_coin": 0, "is_blocked": False, "last_mouse_time": 0, "mouse_correct": [], 
        "achievements": [], "city_population": 0, "city_houses": 0, "last_city_rent": time.time(), 
        "city_10_bonus": False, "factory_level": 0, "last_factory_produce": 0
    })
    await message.reply(f"وقتی گفت بگو یعنی الان اسمم **{user_name}** شده؟؟؟ چه باحاله🤗", reply_markup=get_main_keyboard())
    await state.clear()

@user_router.callback_query(F.data == "check_join")
async def check_join(callback: types.CallbackQuery):
    if await is_member(callback.from_user.id): await callback.message.edit_text("✅ عضو شدی! حالا /start رو بزن.")
    else: await callback.answer("❌ هنوز عضو نشدی!", show_alert=True)

# --- راهنما (شامل آموزش دوست شدن) ---
HELP_TEXT = (
    "🌙 **راهنمای کامل لونا**\n\n"
    "**دستورات متنی:**\n"
    "`لونا` / `لونا پوینت`: گرفتن پوینت\n"
    "`پنل` / `مای لونا`: دیدن وضعیت\n"
    "`لونا فایت [عدد]`: شروع شرط‌بندی\n"
    "`هدیه تدی/گیفت/ستاره`: هدیه دادن (با ریپلای)\n\n"
    "**🎀 آموزش دوست شدن (لونا فرند):**\n"
    "برای دوست شدن با بقیه، کافیه روی پیامشون توی گروه ریپلای کنی و بنویسی:\n"
    "`هدیه تدی` (یا گیفت، ستاره)\n"
    "وقتی این کار رو بکنی، اون شخص توی لیست دوستات قرار می‌گیره و می‌تونی براش غذا بفرستی!\n\n"
    "**بخش‌های منو:**\n"
    "مای لونا😖\n🐱 مزرعه گربه‌ها\n⛏️ ماینر\n💎 لونا ارز\n🛒 سوپرمارکت\n🍪 کارخونه فمبویا\n🎀 لونا فرند\n🏙️ شهر فمبوی‌ها\n🐭 شکار موش\n🏆 لیدربرد"
)

@user_router.message(Command("help"))
@user_router.message(F.text.lower().in_(["راهنما", "help"]))
async def cmd_help(message: types.Message): await message.reply(HELP_TEXT, parse_mode="Markdown", reply_markup=get_main_keyboard())

@user_router.message(F.text.lower().in_(["پنل", "مای لونا", "لونا پوینت"]))
async def cmd_panel(message: types.Message):
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if not user: return await message.reply("اول /start رو بزن.")
    await process_user_stats(message.from_user.id)
    user = await users_collection.find_one({"user_id": message.from_user.id})
    xp_bar = get_xp_bar(user['luna_xp'])
    panel_text = f"👤 **پنل شما**\n📛 اسم لونا: **{user['name']}**\n📈 لول: **{user['luna_level']}** {xp_bar}\n🎂 سن لونا: {user['luna_age']} سال\n💰 پوینت: **{user['luna_points']}**\n🪙 ارز: **{user.get('luna_coin', 0)}**\n🍼 گشنگی: **{user['luna_hunger']}٪**\n🏙️ جمعیت: {user.get('city_population', 0)} | خونه: {user.get('city_houses', 0)}\n🍪 پچ‌پچ: {user.get('inventory', {}).get('patch_patch', 0)} | کارخانه: لول {user.get('factory_level', 0)}\n🐱 گربه نر: {user.get('male_cats', 0)} | ماده: {user.get('female_cats', 0)} | بچه: {user.get('kittens', 0)}"
    await message.reply(panel_text, parse_mode="Markdown", reply_markup=get_main_keyboard())

# --- منوها (دکمه‌های شیشه‌ای) ---
@user_router.callback_query(F.data == "menu_main")
async def menu_main(cb: types.CallbackQuery): await cb.message.edit_text("منوی اصلی:", reply_markup=get_main_keyboard())

# (بقیه دکمه‌های شیشه‌ای دقیقاً مثل قبل اینجا قرار می‌گیرن...)

# ==========================================
# اجرای نهایی
# ==========================================
async def main():
    logging.basicConfig(level=logging.INFO)
    # اتصال روترها به دیسپچر اصلی
    dp.include_router(user_router)
    dp.include_router(admin_router)
    
    await start_web_server()
    asyncio.create_task(update_market_price())
    asyncio.create_task(background_tasks())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
