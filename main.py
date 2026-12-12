import logging
import random
import time
import os
import asyncio
import re
from aiohttp import web
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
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

# --- توابع پردازش آمار ---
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
        
        # گربه‌ها
        for user in await users_collection.find({"male_cats": {"$gte": 1}, "female_cats": {"$gte": 1}}).to_list(None):
            if current_time - user.get("last_cat_birth", 0) >= 86400:
                kittens = random.randint(1, 3)
                await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"last_cat_birth": current_time}, "$inc": {"kittens": kittens}})
                try: await bot.send_message(user["user_id"], f"🐱 **خبر خوش!**\nگربه‌هات {kittens} تا بچه گربه به دنیا آوردن!")
                except: pass
                
        for user in await users_collection.find({"kittens": {"$gt": 0}, "sick_kitten": False}).to_list(None):
            if random.random() < 0.05:
                await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"sick_kitten": True}})
                kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="پرداخت ۱۰ سکه D:", callback_data=f"heal_kitten_{user['user_id']}")],[InlineKeyboardButton(text="بزار بمیره:)", callback_data=f"kill_kitten_{user['user_id']}")]])
                try: await bot.send_message(user["user_id"], "🦠 **بچه گربه‌ت مریض شده!**\nهزینه دوای اون ۱۰ لونا پوینت هست. چیکار می‌کنی؟", reply_markup=kb)
                except: pass

        # شهر
        for user in await users_collection.find({"city_population": {"$gt": 0}}).to_list(None):
            if current_time - user.get("last_city_rent", 0) >= 86400:
                pop, houses = user.get("city_population", 0), user.get("city_houses", 0)
                if pop > houses:
                    deaths = pop - houses
                    await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"city_population": houses, "last_city_rent": current_time}})
                    try: await bot.send_message(user["user_id"], f"❄️🔥 **فاجعه در شهر!** \n**{deaths} عدد نفر بخاطر نداشتن خونه مردن:)**")
                    except: pass
                else:
                    rent_cost = pop * 20
                    if user.get("luna_points", 0) >= rent_cost:
                        await users_collection.update_one({"user_id": user["user_id"]}, {"$inc": {"luna_points": -rent_cost}, "$set": {"last_city_rent": current_time}})
                        try: await bot.send_message(user["user_id"], f"🏙️ **اجاره پرداخت شد!**\n{rent_cost} پوینت بابت {pop} نفر.")
                        except: pass
                    else:
                        await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"city_population": 0, "last_city_rent": current_time}})
                        try: await bot.send_message(user["user_id"], "💸 **ورشکستگی!**\nپوینت کافی نداشتی و فمبوی‌ها رفتن!")
                        except: pass

        # کارخانه
        for user in await users_collection.find({"factory_level": {"$gte": 1}}).to_list(None):
            fl = user.get("factory_level", 1)
            produce_time = (15 - (fl - 1)) * 60 # به ثانیه
            if current_time - user.get("last_factory_produce", 0) >= produce_time:
                produced = 10
                await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"last_factory_produce": current_time}, "$inc": {"inventory.patch_patch": produced}})
                try: await bot.send_message(user["user_id"], f"🍪 **کارخانه {produced} بیسکوئیت تولید کرد!**")
                except: pass
        await asyncio.sleep(3600)

# --- ادمین ---
@dp.message(Command("admin"))
async def cmd_admin(message: types.Message):
    if message.from_user.id not in ADMINS: return
    await message.reply("👑 **پنل مدیریت مخفی**\nاز دکمه‌های زیر استفاده کنید:", reply_markup=get_admin_keyboard())

@dp.callback_query(F.data == "admin_broadcast_help")
async def admin_broadcast_help(cb: types.CallbackQuery):
    if cb.from_user.id not in ADMINS: return
    await cb.message.edit_text("📢 **ارسال پیام همگانی:**\nبرای ارسال متن: `/send متن شما`\nبرای فوروارد پست: روی پست ریپلای کن و بنویس `/send`", parse_mode="Markdown")

@dp.callback_query(F.data == "admin_charge_help")
async def admin_charge_help(cb: types.CallbackQuery):
    if cb.from_user.id not in ADMINS: return
    await cb.message.edit_text("💰 **راهنمای شارژ/کسر:**\nبا آیدی: `شارژ پوینت 123456789 9999`\nبا ریپلای: `+ شارژ پوینت 9999`", parse_mode="Markdown")

@dp.callback_query(F.data == "admin_stats")
async def admin_stats(cb: types.CallbackQuery):
    if cb.from_user.id not in ADMINS: return
    total_users = await users_collection.count_documents({})
    blocked_users = await users_collection.count_documents({"is_blocked": True})
    pipeline = [{"$group": {"_id": None, "total_points": {"$sum": "$luna_points"}, "total_cats": {"$sum": "$cats"}}}]
    stats = await users_collection.aggregate(pipeline).to_list(1)
    total_points = stats[0].get("total_points", 0) if stats else 0
    total_cats = stats[0].get("total_cats", 0) if stats else 0
    text = f"📊 **آمار کلی ربات**\n\n👥 کل کاربران: **{total_users}**\n🚫 بلاک شده‌ها: **{blocked_users}**\n💰 مجموع پوینت‌ها: **{total_points:,}**\n🐱 مجموع گربه‌ها: **{total_cats:,}**\n"
    await cb.message.edit_text(text, parse_mode="Markdown", reply_markup=get_admin_keyboard())

@dp.message(Command("send"))
async def cmd_send(message: types.Message):
    if message.from_user.id not in ADMINS: return
    content = message.text.replace("/send", "").strip()
    all_users = await users_collection.find({"is_blocked": False}).to_list(None)
    success, failed = 0, 0
    msg = await message.reply(f"⏳ در حال ارسال به {len(all_users)} کاربر...")
    for u in all_users:
        try:
            if message.reply_to_message: await bot.forward_message(chat_id=u["user_id"], from_chat_id=message.chat.id, message_id=message.reply_to_message.message_id)
            elif content: await bot.send_message(chat_id=u["user_id"], text=content)
            success += 1
            await asyncio.sleep(0.05)
        except: failed += 1
    await msg.edit_text(f"✅ **ارسال تمام شد!**\nموفق: {success}\nناموفق: {failed}")

# --- شارژ/کسر امن ---
@dp.message(F.text.lower().startswith("شارژ پوینت ") | F.text.lower().startswith("+ شارژ پوینت "))
async def admin_add_points(message: types.Message):
    if message.from_user.id not in ADMINS: return
    match = re.search(r'\d+', message.text)
    if not match: return await message.reply("❌ مثال: `+ شارژ پوینت 500`")
    amount = int(match.group())
    try:
        if message.reply_to_message: target_uid = message.reply_to_message.from_user.id
        else: target_uid = int(message.text.split()[-1])
        target_user = await users_collection.find_one({"user_id": target_uid})
        if not target_user: return await message.reply("❌ کاربر پیدا نشد!")
        await users_collection.update_one({"user_id": target_uid}, {"$inc": {"luna_points": amount}})
        await message.reply(f"✅ {amount} لونا پوینت به {target_user.get('name')} اضافه شد.")
    except: await message.reply("❌ فرمت اشتباه است.")

@dp.message(F.text.lower().startswith("کسر پوینت ") | F.text.lower().startswith("- کسر پوینت "))
async def admin_remove_points(message: types.Message):
    if message.from_user.id not in ADMINS: return
    match = re.search(r'\d+', message.text)
    if not match: return await message.reply("❌ مثال: `- کسر پوینت 500`")
    amount = int(match.group())
    try:
        if message.reply_to_message: target_uid = message.reply_to_message.from_user.id
        else: target_uid = int(message.text.split()[-1])
        target_user = await users_collection.find_one({"user_id": target_uid})
        if not target_user: return await message.reply("❌ کاربر پیدا نشد!")
        if target_user.get("luna_points", 0) < amount: return await message.reply("❌ موجودی کاربر کافی نیست!")
        await users_collection.update_one({"user_id": target_uid}, {"$inc": {"luna_points": -amount}})
        await message.reply(f"✅ {amount} لونا پوینت از {target_user.get('name')} کسر شد.")
    except: await message.reply("❌ فرمت اشتباه است.")

# --- شروع و ثبت‌نام ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if not await is_member(user_id): return await message.reply("لطفاً اول در کانال ما عضو شوید:", reply_markup=get_join_keyboard())

    if message.chat.type == ChatType.PRIVATE:
        private_welcome = (
            "درود ! من لونام 😶\n"
            "من یه فمبویم 👈👉\n"
            "اگه میخوای منو بشناسی منو باید بیاری تو گروهتون !\n"
            "آیدی من یعنی @LunaFMbot رو بده بهش و بگو منو عضو کنه^^\n"
            "اگه خودت مالکی کافیه بزنی رو دکمه زیر 👇"
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ افزودن به گروه", url="https://t.me/LunaFMbot?startgroup=true")]])
        await message.reply(private_welcome, reply_markup=kb)
    else:
        await message.reply("من لونام :) یه فمبوی بازیگوش👈👉 !\nاگه میخوای باهام ارتباط بگیری باید بلد باشی چطوری باهام رفتار کنی^^ و اگر نه باهات دوست نمیشم😶\nکافیه از /help استفاده کنی !")
        user = await users_collection.find_one({"user_id": user_id})
        if not user:
            await message.reply("س-سلام :) فکر کنم تو قراره صاحاب من باشی^^ اسم منو چی میزاری؟😶")
            await state.set_state(RegisterState.waiting_for_name)
        else: await message.reply(f"خوش برگشتی {user['name']}! 🐱", reply_markup=get_main_keyboard())

@dp.callback_query(F.data == "check_join")
async def check_join(callback: types.CallbackQuery):
    if await is_member(callback.from_user.id): await callback.message.edit_text("✅ عضو شدی! حالا /start رو بزن.")
    else: await callback.answer("❌ هنوز عضو نشدی!", show_alert=True)

@dp.message(RegisterState.waiting_for_name, F.text)
async def process_name(message: types.Message, state: FSMContext):
    if message.chat.type == ChatType.PRIVATE or message.text.startswith('/'): return
    user_name = message.text.strip()
    if any(bad in user_name.lower() for bad in BAD_WORDS): 
        return await message.reply("ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔")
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

# --- تغییر اسم ---
@dp.message(RegisterState.waiting_for_new_name, F.text)
async def process_new_name(message: types.Message, state: FSMContext):
    if message.text.startswith('/'): return
    new_name = message.text.strip()
    if any(bad in new_name.lower() for bad in BAD_WORDS): 
        return await message.reply("ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔")
    
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if user.get("luna_points", 0) < 50:
        await state.clear()
        return await message.reply("❌ پوینت کافی نداری! (نیاز: ۵۰)", reply_markup=get_back_keyboard("menu_my_luna"))
        
    await users_collection.update_one(
        {"user_id": message.from_user.id}, 
        {"$set": {"name": new_name}, "$inc": {"luna_points": -50}}
    )
    await message.reply(f"✅ اسم لونا با موفقیت به **{new_name}** تغییر کرد! (۵۰ پوینت کسر شد)", reply_markup=get_main_keyboard())
    await state.clear()

# --- راهنما و پنل ---
HELP_TEXT = (
    "🌙 **راهنمای کامل لونا**\n\n"
    "**دستورات متنی:**\n"
    "`لونا` / `لونا پوینت`: گرفتن پوینت\n"
    "`پنل` / `مای لونا`: دیدن وضعیت\n"
    "`لونا فایت [عدد]`: شروع شرط‌بندی\n"
    "`خرید گربه نر/ماده`: خرید گربه\n"
    "`خرید ماینر`: ارتقا ماینر\n"
    "`خرید شیر`: خرید شیر\n"
    "`خرید ارز 10` / `فروش ارز 10`: معامله\n"
    "`ساخت خونه`: ساخت خونه در شهر\n"
    "`شهر`: وضعیت شهر\n"
    "`خرید کارخانه`: خرید کارخانه\n"
    "`فروش بیسکوئیت [تعداد]`: فروش پچ‌پچ\n"
    "`خرید پچ پچ`: خرید پچ‌پچ برای لونا\n"
    "`هدیه تدی/گیفت/ستاره`: هدیه دادن (با ریپلای)\n\n"
    "**بخش‌های منو:**\n"
    "مای لونا😖: پنل شخصی و تغییر اسم\n"
    "🐱 مزرعه گربه‌ها\n⛏️ ماینر\n💎 لونا ارز\n🛒 سوپرمارکت\n"
    "🍪 کارخونه فمبویا\n🎀 لونا فرند\n🏙️ شهر فمبوی‌ها\n"
    "🐭 شکار موش\n🏆 لیدربرد"
)

@dp.message(Command("help"))
@dp.message(F.text.lower().in_(["راهنما", "help"]))
async def cmd_help(message: types.Message): await message.reply(HELP_TEXT, parse_mode="Markdown", reply_markup=get_main_keyboard())

@dp.message(F.text.lower().in_(["پنل", "مای لونا", "لونا پوینت"]))
async def cmd_panel(message: types.Message):
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if not user: return await message.reply("اول /start رو بزن.")
    await process_user_stats(message.from_user.id)
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if user.get("luna_age", 2) >= 10 and not user.get("city_10_bonus"):
        await users_collection.update_one({"user_id": message.from_user.id}, {"$inc": {"luna_points": 1000}, "$set": {"city_10_bonus": True}})
        await message.reply("🎉 **شهر فمبوی‌ها برات باز شد✅️**\nلونا به ۱۰ سالگی رسید و ۱۰۰۰ لونا پوینت هدیه گرفت!")
    xp_bar = get_xp_bar(user['luna_xp'])
    panel_text = f"👤 **پنل شما**\n📛 اسم لونا: **{user['name']}**\n📈 لول: **{user['luna_level']}** {xp_bar}\n🎂 سن لونا: {user['luna_age']} سال\n💰 پوینت: **{user['luna_points']}**\n🪙 ارز: **{user.get('luna_coin', 0)}**\n🍼 گشنگی: **{user['luna_hunger']}٪**\n🏙️ جمعیت: {user.get('city_population', 0)} | خونه: {user.get('city_houses', 0)}\n🍪 پچ‌پچ: {user.get('inventory', {}).get('patch_patch', 0)} | کارخانه: لول {user.get('factory_level', 0)}\n🐱 گربه نر: {user.get('male_cats', 0)} | ماده: {user.get('female_cats', 0)} | بچه: {user.get('kittens', 0)}"
    await message.reply(panel_text, parse_mode="Markdown", reply_markup=get_main_keyboard())

# ==========================================
# بخش دکمه‌های شیشه‌ای
# ==========================================

@dp.callback_query(F.data == "menu_main")
async def menu_main(cb: types.CallbackQuery): await cb.message.edit_text("منوی اصلی:", reply_markup=get_main_keyboard())

# --- مای لونا ---
@dp.callback_query(F.data == "menu_my_luna")
async def menu_my_luna(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    if not user: return await cb.answer("اول /start بزن.", show_alert=True)
    await process_user_stats(cb.from_user.id)
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    xp_bar = get_xp_bar(user['luna_xp'])
    text = f"😖 **مای لونا**\n\n📛 **اسم لونا:** {user.get('name')}\n🎂 **سن:** {user.get('luna_age')} سال\n📈 **لول:** {user.get('luna_level')} {xp_bar}\n💰 **لونا پوینت:** {user.get('luna_points')}\n🍼 **گشنگی:** {user.get('luna_hunger')}٪\n"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="یخچال 🧊", callback_data="my_luna_fridge"), InlineKeyboardButton(text="غذا دادن به لونا 🍽️", callback_data="my_luna_feed")],
        [InlineKeyboardButton(text="هدیه غذا به دوستات 🎁", callback_data="my_luna_gift_food"), InlineKeyboardButton(text="تغییر اسم (۵۰ پوینت) 📝", callback_data="my_luna_change_name")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]
    ])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "my_luna_change_name")
async def my_luna_change_name(cb: types.CallbackQuery):
    await cb.message.edit_text("📝 **تغییر اسم لونا**\n\nاسم جدید لونا رو بنویس:\n(هزینه: ۵۰ لونا پوینت)", reply_markup=get_back_keyboard("menu_my_luna"))
    # اینجا State رو ست میکنیم
    # نکته: چون تابع callback هست، برای State نیاز به دسترسی به state داریم
    # در کد اصلی باید state رو پاس بدیم، ولی برای سادگی از دستور متنی هم استفاده میکنیم
    await cb.answer("لطفاً اسم جدید رو به صورت متن بفرست.")
    
    # ست کردن State از طریق هندلر نمیشه، باید یه راه دیگه پیدا کنیم
    # بهترین راه اینه که یه متغیر موقت توی دیتابیس بذاریم
    await users_collection.update_one({"user_id": cb.from_user.id}, {"$set": {"changing_name": True}})

@dp.message(F.text, F.text.len() < 30)
async def check_changing_name(message: types.Message):
    if message.text.startswith('/'): return
    user = await users_collection.find_one({"user_id": message.from_user.id, "changing_name": True})
    if user:
        new_name = message.text.strip()
        if any(bad in new_name.lower() for bad in BAD_WORDS): 
            return await message.reply("ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔")
        if user.get("luna_points", 0) < 50:
            await users_collection.update_one({"user_id": message.from_user.id}, {"$unset": {"changing_name": ""}})
            return await message.reply("❌ پوینت کافی نداری! (نیاز: ۵۰)", reply_markup=get_back_keyboard("menu_my_luna"))
            
        await users_collection.update_one(
            {"user_id": message.from_user.id}, 
            {"$set": {"name": new_name}, "$inc": {"luna_points": -50}, "$unset": {"changing_name": ""}}
        )
        await message.reply(f"✅ اسم لونا با موفقیت به **{new_name}** تغییر کرد! (۵۰ پوینت کسر شد)", reply_markup=get_main_keyboard())

@dp.callback_query(F.data == "my_luna_fridge")
async def my_luna_fridge(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id}); inv = user.get("inventory", {})
    text = f"🧊 **یخچال لونا**\n\n🥛 شیر: {inv.get('milk', 0)}\n🍓 توت‌فرنگی: {inv.get('strawberry', 0)}\n🍰 کیک: {inv.get('cake', 0)}\n🍪 پچ‌پچ: {inv.get('patch_patch', 0)}\n"
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_my_luna"), parse_mode="Markdown")

@dp.callback_query(F.data == "my_luna_feed")
async def my_luna_feed(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id}); inv = user.get("inventory", {})
    kb_buttons = []
    if inv.get("milk", 0) > 0: kb_buttons.append([InlineKeyboardButton(text="دادن شیر 🥛", callback_data="feed_milk")])
    if inv.get("strawberry", 0) > 0: kb_buttons.append([InlineKeyboardButton(text="دادن توت‌فرنگی 🍓", callback_data="feed_strawberry")])
    if inv.get("cake", 0) > 0: kb_buttons.append([InlineKeyboardButton(text="دادن کیک 🍰", callback_data="feed_cake")])
    if inv.get("patch_patch", 0) > 0: kb_buttons.append([InlineKeyboardButton(text="دادن پچ‌پچ 🍪", callback_data="feed_patch")])
    if not kb_buttons:
        text = "🍽️ **غذا دادن به لونا**\n\nشما هیچ غذایی توی یخچال ندارید!\nاز سوپرمارکت خرید کنید."
        kb_buttons.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_my_luna")])
    else:
        text = "🍽️ **غذا دادن به لونا**\n\nچه غذایی بهش میدی؟"
        kb_buttons.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_my_luna")])
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("feed_"))
async def process_feeding(cb: types.CallbackQuery):
    food_type = cb.data.split("_")[1]; user = await users_collection.find_one({"user_id": cb.from_user.id})
    food_info = {"milk": {"name": "شیر", "emoji": "🥛", "hunger": 20}, "strawberry": {"name": "توت‌فرنگی", "emoji": "🍓", "hunger": 40}, "cake": {"name": "کیک", "emoji": "🍰", "hunger": 60}, "patch": {"name": "پچ‌پچ", "emoji": "🍪", "hunger": 80}}
    if food_type not in food_info: return
    item_key = "patch_patch" if food_type == "patch" else food_type
    if user.get("inventory", {}).get(item_key, 0) > 0:
        new_hunger = min(100, user.get("luna_hunger", 0) + food_info[food_type]["hunger"])
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {f"inventory.{item_key}": -1}, "$set": {"luna_hunger": new_hunger}})
        await cb.message.edit_text(f"😋 لونا {food_info[food_type]['emoji']} {food_info[food_type]['name']} رو خورد!\n🍼 گشنگی‌اش به {new_hunger}٪ رسید.", reply_markup=get_back_keyboard("menu_my_luna"))
    else: await cb.answer("❌ این غذا رو نداری!", show_alert=True)

# --- لونا فرند ---
@dp.callback_query(F.data == "menu_luna_friend")
async def menu_luna_friend(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    friends_count = len(user.get("collection", []))
    text = f"🎀 **لونا فرند**\n\nتعداد دوستام: **{friends_count}** #\n\nبا دوستات هدیه رد و بدل کن و کلکسیونت رو کامل کن!"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="کلکسیون من✨️", callback_data="friend_collection"), InlineKeyboardButton(text="راهنمای لونا فرند🎈", callback_data="friend_help")],
        [InlineKeyboardButton(text="خرید هدیه🎀", callback_data="friend_shop")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]
    ])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "friend_help")
async def friend_help(cb: types.CallbackQuery):
    text = (
        "🎈 **راهنمای لونا فرند**\n\n"
        "اینجا می‌تونی با دوستات هدیه رد و بدل کنی و کلکسیونت رو کامل کنی! .✦ ݁˖\n\n"
        "🎁 **هدیه‌های موجود:**\n"
        "1️⃣ **پچ‌پچ 🍪** (۱۰ لونا پوینت)\n   ↳ این هدیه مستقیماً میره تو **یخچال** دوستت تا بتونه به لوناش بده!\n\n"
        "2️⃣ **تدی 🧸** (۵۰ لونا پوینت)\n   ↳ میره تو **کلکسیون** دوستت به عنوان یادگاری.\n\n"
        "3️⃣ **گیفت 🎁** (۱۰۰ لونا پوینت)\n   ↳ میره تو **کلکسیون** دوستت به عنوان یادگاری.\n\n"
        "4️⃣ **ستاره ⭐️** (۳۰۰ لونا پوینت)\n   ↳ مخصوص پولداراست! میره تو **کلکسیون** دوستت.\n\n"
        "💡 **چطور هدیه بفرستم؟**\n"
        "کافیه روی پیام دوستت توی گروه ریپلای کنی و بنویسی:\n"
        "`هدیه تدی` یا `هدیه ستاره` (به جای تدی، اسم هدیه‌ای که می‌خوای رو بنویس).\n\n"
        "✨ **کلکسیون من:** هر هدیه‌ای که از دوستات بگیری، به عنوان یادگاری تو بخش «کلکسیون من» می‌مونه."
    )
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_luna_friend"), parse_mode="Markdown")

@dp.callback_query(F.data == "friend_shop")
async def friend_shop(cb: types.CallbackQuery):
    text = "🎀 **فروشگاه هدیه**\n\nبرای خرید هدیه، روی پیام کاربری که می‌خوای بهش هدیه بدی ریپلای کن و بنویس:\n`هدیه تدی`\n`هدیه گیفت`\n`هدیه ستاره`"
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_luna_friend"), parse_mode="Markdown")

@dp.message(F.text.lower().startswith("هدیه "))
async def send_gift(message: types.Message):
    if message.chat.type == ChatType.PRIVATE: return await message.reply("❌ هدیه دادن فقط توی گروه‌ها انجام میشه!")
    try:
        parts = message.text.split(); gift_name = parts[1]
        if not message.reply_to_message: return await message.reply("❌ لطفاً روی پیام کاربر ریپلای کن.")
        target_uid = message.reply_to_message.from_user.id; sender_uid = message.from_user.id
        if target_uid == sender_uid: return await message.reply("❌ نمی‌تونی به خودت هدیه بدی!")
        gift_prices = {"پچ‌پچ": 10, "تدی": 50, "گیفت": 100, "ستاره": 300}; gift_emojis = {"پچ‌پچ": "🍪", "تدی": "🧸", "گیفت": "🎁", "ستاره": "⭐️"}
        if gift_name not in gift_prices: return await message.reply("❌ هدیه نامعتبر! هدیه‌های موجود: پچ‌پچ، تدی، گیفت، ستاره")
        price = gift_prices[gift_name]; sender = await users_collection.find_one({"user_id": sender_uid}); target = await users_collection.find_one({"user_id": target_uid})
        if not sender or not target: return await message.reply("❌ هر دو کاربر باید توی ربات ثبت‌نام کرده باشن.")
        if sender.get("luna_points", 0) < price: return await message.reply(f"❌ پوینت کافی نداری! (نیاز: {price})")
        await users_collection.update_one({"user_id": sender_uid}, {"$inc": {"luna_points": -price}})
        if gift_name == "پچ‌پچ": await users_collection.update_one({"user_id": target_uid}, {"$inc": {"inventory.patch_patch": 1}})
        else:
            gift_data = {"name": gift_emojis[gift_name], "sender_name": sender.get("name"), "sender_id": sender_uid}
            await users_collection.update_one({"user_id": target_uid}, {"$push": {"collection": gift_data}})
        target_mention = get_mention_html(target.get("name"), target_uid); sender_mention = get_mention_html(sender.get("name"), sender_uid)
        await message.reply(f"🎁 **هدیه ارسال شد!**\n{sender_mention} یک {gift_emojis[gift_name]} برای {target_mention} فرستاد! .✦ ݁˖", parse_mode="HTML")
        try: await bot.send_message(target_uid, f"🎁 **هدیه جدید!**\n{sender_mention} یک {gift_emojis[gift_name]} برات فرستاد!\nبرو توی بخش «لونا فرند» -> «کلکسیون من» ببینش.", parse_mode="HTML")
        except: pass
    except Exception as e: await message.reply("❌ فرمت اشتباه. مثال: `هدیه تدی` (به همراه ریپلای)")

@dp.callback_query(F.data == "friend_collection")
async def friend_collection(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id}); collection = user.get("collection", [])
    if not collection: text = "✨️ **کلکسیون من**\n\nهنوز هیچ هدیه‌ای نگرفتی!"
    else:
        text = "✨️ **کلکسیون من**\n\n"
        for idx, item in enumerate(collection[-3:]): text += f"{idx+1}. از {item['sender_name']} یه {item['name']} گرفتی ݁ ˖Ი𐑼ֶָ֢\n"
        if len(collection) > 3: text += f"+{len(collection) - 3} نفر دیگر (بزن روی دکمه آمار برای دیدن تعداد کل)\n"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="آمار هدایا", callback_data="friend_stats")],[InlineKeyboardButton(text="بازگشت🔚", callback_data="menu_luna_friend")]])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "friend_stats")
async def friend_stats(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id}); collection = user.get("collection", [])
    gift_counts = {"🧸": 0, "🎁": 0, "⭐️": 0}
    for item in collection:
        if item["name"] in gift_counts: gift_counts[item["name"]] += 1
    text = f"تعداد هدایای شما:\n\n🧸: {gift_counts['🧸']}\n🎁: {gift_counts['🎁']}\n⭐️: {gift_counts['⭐️']}"
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("friend_collection"), parse_mode="Markdown")

@dp.callback_query(F.data == "my_luna_gift_food")
async def my_luna_gift_food(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id}); collection = user.get("collection", [])
    if not collection: return await cb.message.edit_text("🎁 **هدیه غذا**\n\nشما هنوز هیچ دوستی توی کلکسیونت ندارید!", reply_markup=get_back_keyboard("menu_my_luna"))
    text = "🎁 **هدیه غذا به دوستات**\n\nروی اسم هرکسی که می‌خوای بهش غذا هدیه بدی بزن:"
    kb_buttons = []; unique_friends = {}
    for item in reversed(collection):
        if item.get("sender_name") not in unique_friends: unique_friends[item.get("sender_name")] = item.get("sender_id")
        if len(unique_friends) >= 10: break
    for name, uid in unique_friends.items(): kb_buttons.append([InlineKeyboardButton(text=f"👤 {name}", callback_data=f"gift_food_to_{uid}")])
    kb_buttons.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_my_luna")])
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("gift_food_to_"))
async def select_food_for_friend(cb: types.CallbackQuery):
    target_uid = int(cb.data.split("_")[3]); target_user = await users_collection.find_one({"user_id": target_uid})
    if not target_user: return await cb.answer("❌ کاربر پیدا نشد!", show_alert=True)
    text = f"🎁 **ارسال غذا به {target_user.get('name')}**\n\nکدوم غذا رو می‌خوای بفرستی؟"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🥛 شیر", callback_data=f"send_food_milk_{target_uid}"), InlineKeyboardButton(text="🍓 توت‌فرنگی", callback_data=f"send_food_strawberry_{target_uid}")],[InlineKeyboardButton(text="🍰 کیک", callback_data=f"send_food_cake_{target_uid}"), InlineKeyboardButton(text="🍪 پچ‌پچ", callback_data=f"send_food_patch_{target_uid}")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="my_luna_gift_food")]])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("send_food_"))
async def confirm_send_food(cb: types.CallbackQuery):
    parts = cb.data.split("_"); food_type = parts[2]; target_uid = int(parts[3]); sender_uid = cb.from_user.id
    sender = await users_collection.find_one({"user_id": sender_uid}); target = await users_collection.find_one({"user_id": target_uid})
    if not sender or not target: return await cb.answer("❌ کاربر پیدا نشد!", show_alert=True)
    food_map = {"milk": {"key": "milk", "name": "شیر", "emoji": "🥛"}, "strawberry": {"key": "strawberry", "name": "توت‌فرنگی", "emoji": "🍓"}, "cake": {"key": "cake", "name": "کیک", "emoji": "🍰"}, "patch": {"key": "patch_patch", "name": "پچ‌پچ", "emoji": "🍪"}}
    if food_type not in food_map: return await cb.answer("❌ غذای نامعتبر!", show_alert=True)
    item_key = food_map[food_type]["key"]
    if sender.get("inventory", {}).get(item_key, 0) <= 0: return await cb.answer(f"❌ شما {food_map[food_type]['name']} توی یخچالت ندارید!", show_alert=True)
    await users_collection.update_one({"user_id": sender_uid}, {"$inc": {f"inventory.{item_key}": -1}})
    await users_collection.update_one({"user_id": target_uid}, {"$inc": {f"inventory.{item_key}": 1}})
    target_mention = get_mention_html(target.get("name"), target_uid); sender_mention = get_mention_html(sender.get("name"), sender_uid)
    await cb.message.edit_text(f"✅ **ارسال شد!**\n\n{sender_mention} یک {food_map[food_type]['emoji']} {food_map[food_type]['name']} برای {target_mention} فرستاد! .✦ ݁˖", reply_markup=get_back_keyboard("menu_my_luna"), parse_mode="HTML")
    try: await bot.send_message(target_uid, f"🎁 **هدیه غذا!**\n{sender_mention} یک {food_map[food_type]['emoji']} {food_map[food_type]['name']} برات فرستاد!\nبرو توی بخش «مای لونا» -> «یخچال» ببینش.", parse_mode="HTML")
    except: pass

# --- مزرعه گربه‌ها ---
@dp.callback_query(F.data == "menu_farm")
async def menu_farm(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    text = f"🐱 **مزرعه**\nنر: {user.get('male_cats', 0)} | ماده: {user.get('female_cats', 0)}\nشیر: {user.get('inventory', {}).get('milk', 0)}\nبچه: {user.get('kittens', 0)}"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🐈 خرید نر (۱۵)", callback_data="farm_buy_male"), InlineKeyboardButton(text="🐈 خرید ماده (۱۵)", callback_data="farm_buy_female")],[InlineKeyboardButton(text="🥛 خرید شیر", callback_data="shop_milk")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "farm_buy_male")
async def buy_male(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    if user.get("luna_points", 0) >= 15:
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"luna_points": -15, "male_cats": 1, "cats": 1}})
        await cb.answer("✅ گربه نر خریدی!", show_alert=True); await menu_farm(cb)
    else: await cb.answer("❌ پوینت کمه!", show_alert=True)

@dp.callback_query(F.data == "farm_buy_female")
async def buy_female(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    if user.get("luna_points", 0) >= 15:
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"luna_points": -15, "female_cats": 1, "cats": 1}})
        await cb.answer("✅ گربه ماده خریدی!", show_alert=True); await menu_farm(cb)
    else: await cb.answer("❌ پوینت کمه!", show_alert=True)

# --- سوپرمارکت ---
@dp.callback_query(F.data == "menu_shop")
async def menu_shop(cb: types.CallbackQuery):
    await cb.message.edit_text("🛒 **سوپرمارکت**", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🍓 توت (۳)", callback_data="shop_strawberry"), InlineKeyboardButton(text="🍰 کیک (۵)", callback_data="shop_cake")],[InlineKeyboardButton(text="🍪 پچ‌پچ (۱۰)", callback_data="shop_patch")],[InlineKeyboardButton(text="🥛 شیر (۱)", callback_data="shop_milk")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]]))

@dp.callback_query(F.data.startswith("shop_"))
async def shop_buy(cb: types.CallbackQuery):
    item = cb.data.split("_")[1]; user = await users_collection.find_one({"user_id": cb.from_user.id})
    prices = {"strawberry": 3, "cake": 5, "milk": 1, "patch": 10}
    if item not in prices: return
    if user.get("luna_points", 0) >= prices[item]:
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"luna_points": -prices[item], f"inventory.{item if item != 'patch' else 'patch_patch'}": 1}})
        await cb.answer("✅ خریداری شد!", show_alert=True); await menu_shop(cb)
    else: await cb.answer("❌ پوینت کمه!", show_alert=True)

# --- کارخانه ---
@dp.callback_query(F.data == "menu_factory")
async def menu_factory(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id}); fl = user.get("factory_level", 0)
    if fl == 0: text, kb = "🍪 **کارخانه**\nقیمت: ۱۵۰۰ پوینت", InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="خرید", callback_data="factory_buy")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]])
    else: text, kb = f"🍪 **کارخانه**\nلول: {fl}\nپچ‌پچ: {user.get('inventory', {}).get('patch_patch', 0)}", InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💰 فروش ۱۰ تا (۵۰)", callback_data="factory_sell_10")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "factory_buy")
async def factory_buy(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    if user.get("luna_points", 0) >= 1500:
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"luna_points": -1500, "factory_level": 1}, "$set": {"last_factory_produce": time.time()}})
        await cb.answer("✅ کارخانه خریداری شد!", show_alert=True); await menu_factory(cb)
    else: await cb.answer("❌ پوینت کمه!", show_alert=True)

@dp.callback_query(F.data == "factory_sell_10")
async def factory_sell_10(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    if user.get("inventory", {}).get("patch_patch", 0) >= 10:
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"luna_points": 50, "inventory.patch_patch": -10}})
        await cb.answer("✅ فروختی!", show_alert=True); await menu_factory(cb)
    else: await cb.answer("❌ پچ‌پچ کمه!", show_alert=True)

# --- جعبه شانس حذف شد ---
@dp.callback_query(F.data == "menu_lootbox")
async def menu_lootbox(cb: types.CallbackQuery):
    await cb.answer("این بخش به لونا فرند منتقل شد!", show_alert=True)

# --- شهر ---
@dp.callback_query(F.data == "menu_city")
async def menu_city(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    if user.get("luna_age", 2) < 10: return await cb.answer("🔒 شهر فقط در ۱۰ سالگی!", show_alert=True)
    text = f"🏙️ شهر\nجمعیت: {user.get('city_population', 0)} | خونه: {user.get('city_houses', 0)}"
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🏠 ساخت خونه (۸۰۰)", callback_data="city_build_house")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]]))

@dp.callback_query(F.data == "city_build_house")
async def city_build_house(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    if user.get("luna_points", 0) >= 800:
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"luna_points": -800, "city_houses": 1}})
        await cb.answer("✅ خونه ساخته شد!", show_alert=True); await menu_city(cb)
    else: await cb.answer("❌ پوینت کمه!", show_alert=True)

# --- شکار موش ---
@dp.callback_query(F.data == "menu_mouse")
async def menu_mouse(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    if time.time() - user.get("last_mouse_time", 0) < 300: return await cb.answer("۵ دقیقه صبر کن!", show_alert=True)
    holes = random.sample([1,2,3,4,5,6], 2)
    await users_collection.update_one({"user_id": cb.from_user.id}, {"$set": {"mouse_correct": holes, "last_mouse_time": time.time()}})
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🐁", callback_data="mouse_1"), InlineKeyboardButton(text="🐁", callback_data="mouse_2"), InlineKeyboardButton(text="🐁", callback_data="mouse_3")],[InlineKeyboardButton(text="🐁", callback_data="mouse_4"), InlineKeyboardButton(text="🐁", callback_data="mouse_5"), InlineKeyboardButton(text="🐁", callback_data="mouse_6")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]])
    await cb.message.edit_text("🐭 موش کجاست؟ روی یکی از موش‌ها بزن.", reply_markup=kb)

@dp.callback_query(F.data.startswith("mouse_"))
async def mouse_click(cb: types.CallbackQuery):
    hole = int(cb.data.split("_")[1]); user = await users_collection.find_one({"user_id": cb.from_user.id})
    if not user.get("mouse_correct"): return await cb.answer("بازی تمومه!", show_alert=True)
    correct = user.get("mouse_correct", [])
    await users_collection.update_one({"user_id": cb.from_user.id}, {"$set": {"mouse_correct": []}})
    if hole in correct:
        earned = random.randint(1, 10)
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"luna_points": earned}})
        await cb.message.edit_text(f"🎯 بردی! {earned} پوینت.", reply_markup=get_back_keyboard())
    else: await cb.message.edit_text(f"❌ باختی! موش تو {correct[0]} و {correct[1]} بود.", reply_markup=get_back_keyboard())

# --- لیدربرد ---
@dp.callback_query(F.data == "menu_leaderboard")
async def menu_leaderboard(cb: types.CallbackQuery):
    top = await users_collection.find().sort("luna_points", -1).limit(10).to_list(10)
    text = "🏆 **لیدربرد**\n\n" + "\n".join([f"{i+1}. {u.get('name')} - {u.get('luna_points')}" for i, u in enumerate(top)])
    await cb.message.edit_text(text, reply_markup=get_back_keyboard())

# --- ماینر ---
@dp.callback_query(F.data == "menu_miner")
async def menu_miner(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id}); m_lvl = user.get("miner_level", 0)
    if m_lvl == 0:
        text = "⛏️ **ماینر لونا**\n\nشما هنوز هیچ ماینری ندارید!\nبا خرید ماینر می‌تونید هر ۲ ساعت لونا پوینت دربیارید.\n\n💰 **قیمت خرید:** ۱۰۰ لونا پوینت"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🛒 خرید ماینر", callback_data="miner_buy")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]])
        return await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")
    income_per_2h = m_lvl
    current_time = time.time(); last_collected = user.get("last_miner_collect", current_time); hours_passed = (current_time - last_collected) / 3600
    ready_coins = int(hours_passed / 2) * income_per_2h
    text = f"⛏️ **ماینر لونا**\n\n📈 **لول ماینر شما:** {m_lvl}\n💶 **درآمد هر ۲ ساعت:** {income_per_2h} لونا پوینت\n📦 **سکه‌های آماده دریافت:** {ready_coins} لونا پوینت\n\n⚠️ هر ۲ ساعت یک بار می‌تونید جمع‌آوری کنید."
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💰 جمع‌آوری سکه", callback_data="miner_collect"), InlineKeyboardButton(text="⬆️ ارتقا ماینر", callback_data="miner_upgrade_menu")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "miner_buy")
async def miner_buy(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    if user.get("luna_points", 0) >= 100:
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"luna_points": -100, "miner_level": 1}, "$set": {"last_miner_collect": time.time()}})
        await cb.answer("✅ ماینر خریداری شد!", show_alert=True); await menu_miner(cb)
    else: await cb.answer("❌ پوینت کافی نداری! (نیاز: ۱۰۰)", show_alert=True)

@dp.callback_query(F.data == "miner_collect")
async def miner_collect(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id}); m_lvl = user.get("miner_level", 1); income_per_2h = m_lvl
    current_time = time.time(); last_collected = user.get("last_miner_collect", current_time); hours_passed = (current_time - last_collected) / 3600
    if hours_passed < 2: return await cb.answer(f"❌ هنوز {int((2 - hours_passed) * 60)} دقیقه مونده!", show_alert=True)
    ready_coins = int(hours_passed / 2) * income_per_2h
    await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"luna_points": ready_coins}, "$set": {"last_miner_collect": current_time}})
    await cb.message.edit_text(f"✅ **{ready_coins} لونا پوینت جمع‌آوری شد!**\n\n💰 به موجودی شما اضافه شد.", reply_markup=get_back_keyboard("menu_miner"))

@dp.callback_query(F.data == "miner_upgrade_menu")
async def miner_upgrade_menu(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id}); m_lvl = user.get("miner_level", 1)
    if m_lvl >= 5: return await cb.answer("❌ ماینر شما به حداکثر لول (۵) رسیده است!", show_alert=True)
    upgrade_cost = 100 * (2 ** (m_lvl - 1))
    text = f"⬆️ **ارتقا ماینر**\n\n📈 لول فعلی: **{m_lvl}**\n📈 لول بعدی: **{m_lvl + 1}**\n💶 درآمد بعدی: **{m_lvl + 1}** لونا پوینت (هر ۲ ساعت)\n\n💰 **هزینه ارتقا:** {upgrade_cost} لونا پوینت"
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ ارتقا بده", callback_data="confirm_miner_upgrade")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_miner")]]), parse_mode="Markdown")

@dp.callback_query(F.data == "confirm_miner_upgrade")
async def confirm_miner_upgrade(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id}); m_lvl = user.get("miner_level", 1)
    if m_lvl >= 5: return await cb.answer("❌ ماینر شما به حداکثر لول رسیده است!", show_alert=True)
    upgrade_cost = 100 * (2 ** (m_lvl - 1))
    if user.get("luna_points", 0) >= upgrade_cost:
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"luna_points": -upgrade_cost, "miner_level": 1}})
        await cb.answer("✅ ماینر ارتقا یافت!", show_alert=True); await menu_miner(cb)
    else: await cb.answer(f"❌ پوینت کافی نداری! (نیاز: {upgrade_cost})", show_alert=True)

# --- پاسخ لونا ---
async def luna_response(message: types.Message):
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if user and user.get("is_blocked"): return await message.reply("⛔ بسته شده.")
    if not await is_member(message.from_user.id): return await message.reply("عضو کانال شوید.", reply_markup=get_join_keyboard())
    if not user: return await message.reply("برو /start رو بزن.")
    await process_user_stats(message.from_user.id)
    if time.time() - user.get("last_luna_call", 0) < 120: return await message.reply("هنوز خسته‌ام!")
    earned = random.randint(1, 5)
    await users_collection.update_one({"user_id": message.from_user.id}, {"$set": {"last_luna_call": time.time()}, "$inc": {"luna_points": earned}})
    await add_xp_and_check_level(message.from_user.id, 2)
    hunger_warning = f"\n\n⚠️ **گشنمه!**" if user.get("luna_hunger", 100) < 50 else ""
    gallery = [
        {"photo": "https://i.postimg.cc/jd6CJ7XP/In-Shot-20261212-034926121.jpg", "caption": f"H-Hey Hi ! چطوری🥺\nبفرما **{earned} لونا پوینت** :){hunger_warning}"},
        {"photo": "https://i.postimg.cc/sXwR55X7/In-Shot-20261212-042157285.jpg", "caption": f"𝖣𝗈ᑲɑ𝗋౿ **{earned} لونا پوینت** ִ ࣪𖤐.ᐟ{hunger_warning}"},
        {"photo": "https://i.postimg.cc/7L14YFyf/In-Shot-20261212-042237185.jpg", "caption": f"Hꪱׁׅ **{earned} لونا پوینت** ⋆˚꩜｡{hunger_warning}"},
        {"photo": "https://i.postimg.cc/QMZsDXwW/In-Shot-20261212-042301689.jpg", "caption": f"انقدر صدام نکن بیترادب😿 **{earned} لونا پوینت**{hunger_warning}"}
    ]
    chosen = random.choice(gallery)
    luna_kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🍪 کوکی", callback_data="give_patch_to_luna"), InlineKeyboardButton(text="➕ افزودن به گروه", url="https://t.me/LunaFMbot?startgroup=true")]])
    if random.random() < 0.45:
        try: await message.reply_photo(photo=chosen["photo"], caption=chosen["caption"], parse_mode="Markdown", reply_markup=luna_kb)
        except: await message.reply(chosen["caption"], parse_mode="Markdown", reply_markup=luna_kb)
    else: await message.reply(chosen["caption"], parse_mode="Markdown", reply_markup=luna_kb)

@dp.message(Command("luna", "لونا"))
@dp.message(F.text.lower().in_(["لونا", "لونا پوینت"]))
async def on_luna_called(message: types.Message): await luna_response(message)

@dp.callback_query(F.data == "give_patch_to_luna")
async def give_patch_to_luna(cb: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": cb.from_user.id})
    if user.get("inventory", {}).get("patch_patch", 0) > 0:
        new_hunger = min(100, user.get("luna_hunger", 0) + 50)
        await users_collection.update_one({"user_id": cb.from_user.id}, {"$inc": {"inventory.patch_patch": -1}, "$set": {"luna_hunger": new_hunger}})
        await cb.answer("🍪 لونا پچ‌پچ رو خورد!", show_alert=True)
    else: await cb.answer("❌ پچ‌پچ نداری!", show_alert=True)

# --- دستورات متنی ---
@dp.message(F.text.lower() == "خرید کارخانه")
async def text_buy_factory(message: types.Message):
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if user.get("luna_points", 0) >= 1500:
        await users_collection.update_one({"user_id": message.from_user.id}, {"$inc": {"luna_points": -1500, "factory_level": 1}})
        await message.reply("✅ کارخانه خریداری شد!", reply_markup=get_main_keyboard())
    else: await message.reply("❌ پوینت کمه!", reply_markup=get_main_keyboard())

@dp.message(F.text.lower().startswith("فروش بیسکوئیت "))
async def text_sell_patch(message: types.Message):
    try:
        amount = int(message.text.split()[2])
        user = await users_collection.find_one({"user_id": message.from_user.id})
        if user.get("inventory", {}).get("patch_patch", 0) >= amount:
            earned = amount * 5
            await users_collection.update_one({"user_id": message.from_user.id}, {"$inc": {"luna_points": earned, "inventory.patch_patch": -amount}})
            await message.reply(f"✅ {amount} پچ‌پچ فروختی و {earned} پوینت گرفتی!")
        else: await message.reply("❌ پچ‌پچ کمه!")
    except: await message.reply("❌ مثال: `فروش بیسکوئیت 10`")

@dp.message(F.text.lower() == "خرید پچ پچ")
async def text_buy_patch(message: types.Message):
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if user.get("luna_points", 0) >= 10:
        await users_collection.update_one({"user_id": message.from_user.id}, {"$inc": {"luna_points": -10, "inventory.patch_patch": 1}})
        await message.reply("✅ پچ‌پچ خریداری شد!", reply_markup=get_main_keyboard())
    else: await message.reply("❌ پوینت کمه!", reply_markup=get_main_keyboard())

# --- لونا فایت ---
@dp.message(F.text.lower().startswith("لونا فایت "))
async def start_luna_fight(message: types.Message):
    if message.chat.type == ChatType.PRIVATE: return await message.reply("❌ فایت فقط توی گروه‌ها انجام میشه!")
    match = re.search(r'\d+', message.text)
    if not match: return await message.reply("❌ فرمت اشتباه. مثال: `لونا فایت 1000`")
    amount = int(match.group())
    if amount <= 0: return await message.reply("❌ مقدار شرط باید بیشتر از صفر باشه.")
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if not user: return await message.reply("❌ اول /start بزن.")
    if user.get("luna_points", 0) < amount: return await message.reply(f"❌ پوینت کافی نداری! موجودی: {user.get('luna_points')}")
    fight_id = str(int(time.time()))
    await fights_collection.insert_one({"fight_id": fight_id, "starter_id": message.from_user.id, "starter_name": user.get("name"), "amount": amount, "players": [], "status": "waiting", "chat_id": message.chat.id})
    starter_mention = get_mention_html(user.get("name"), message.from_user.id)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🥊 من می‌جنگم!", callback_data=f"fight_join_{fight_id}")]])
    await message.reply(f"⚔️ **لونا فایت شروع شد!**\nشرط: **{amount} لونا پوینت**\nچه کسی جرات داره با {starter_mention} بجنگه؟! 👇", reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data.startswith("fight_join_"))
async def join_fight(cb: types.CallbackQuery):
    fight_id = cb.data.split("_")[2]; user_id = cb.from_user.id
    fight = await fights_collection.find_one_and_update({"fight_id": fight_id, "status": "waiting"}, {"$set": {"status": "processing"}})
    if not fight: return await cb.answer("❌ این فایت پر شده یا منقضی شده است.", show_alert=True)
    if user_id == fight["starter_id"]: 
        await fights_collection.update_one({"fight_id": fight_id}, {"$set": {"status": "waiting"}})
        return await cb.answer("❌ نمیتونی با خودت بجنگی!", show_alert=True)
    user = await users_collection.find_one({"user_id": user_id})
    if not user: 
        await fights_collection.update_one({"fight_id": fight_id}, {"$set": {"status": "waiting"}})
        return await cb.answer("❌ اول /start بزن.", show_alert=True)
    if user.get("luna_points", 0) < fight["amount"]:
        await fights_collection.update_one({"fight_id": fight_id}, {"$set": {"status": "waiting"}})
        return await cb.answer(f"❌ پوینت کافی نداری! نیاز: {fight['amount']}", show_alert=True)
    winner_id = random.choice([fight["starter_id"], user_id]); loser_id = fight["starter_id"] if winner_id == user_id else user_id
    winner_user = await users_collection.find_one({"user_id": winner_id}); loser_user = await users_collection.find_one({"user_id": loser_id})
    loser_update = await users_collection.update_one({"user_id": loser_id, "luna_points": {"$gte": fight["amount"]}}, {"$inc": {"luna_points": -fight["amount"]}})
    if loser_update.modified_count > 0:
        await users_collection.update_one({"user_id": winner_id}, {"$inc": {"luna_points": fight["amount"]}})
        await fights_collection.update_one({"fight_id": fight_id}, {"$set": {"status": "finished"}})
        winner_mention = get_mention_html(winner_user.get("name"), winner_id); loser_mention = get_mention_html(loser_user.get("name"), loser_id)
        final_text = f"|-نتیجه لونا فایت 🎀\n|--وینر 🎉 : {winner_mention} .✦ ݁˖\n|---لوزر 😖 : {loser_mention}\n-> انتقال **{fight['amount']} لونا پوینت** به {winner_mention} انجام شد . >⩊<.ᐟ"
        await cb.message.edit_text(final_text, reply_markup=None, parse_mode="HTML")
    else:
        await fights_collection.update_one({"fight_id": fight_id}, {"$set": {"status": "finished"}})
        await cb.message.edit_text("❌ فایت به دلیل خطای سیستمی لغو شد.", reply_markup=None)

# --- اجرای ربات ---
async def main():
    logging.basicConfig(level=logging.INFO)
    await start_web_server()
    asyncio.create_task(update_market_price())
    asyncio.create_task(background_tasks())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
