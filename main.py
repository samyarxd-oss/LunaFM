import logging
import random
import time
import os
import asyncio
import re
from datetime import datetime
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
clans_collection = db["clans"]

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
    except Exception as e:
        logging.error(f"Error checking membership for {user_id}: {e}")
        return False

# --- نمودار XP ---
def get_xp_bar(xp):
    current_xp_in_level = xp % 10
    filled_circles = min(4, int(current_xp_in_level / 2.5))
    blocks = []
    for i in range(4):
        blocks.append("●○○○" if i < filled_circles else "○○○○")
    return " | ".join(blocks)

def get_mention_html(name, user_id):
    safe_name = name if name else "کاربر"
    return f'<a href="tg://user?id={user_id}">{safe_name}</a>'

BAD_WORDS = ["فحش", "مادر", "کوس", "کیر", "جنده", "خارکسه", "حرومزاده", "بی ناموس", "سگ", "حرومی", "کونی", "کس"]

# --- کیبوردها ---
def get_main_keyboard(user_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="مای لونا😖", callback_data=f"menu_my_luna_{user_id}")],
        [InlineKeyboardButton(text="🏰 کلن", callback_data=f"menu_clan_{user_id}")],
        [InlineKeyboardButton(text="🏦 بانک", callback_data=f"menu_bank_{user_id}")], 
        [InlineKeyboardButton(text="🐱 مزرعه گربه‌ها", callback_data=f"menu_farm_{user_id}"), InlineKeyboardButton(text="⛏️ ماینر", callback_data=f"menu_miner_{user_id}")],
        [InlineKeyboardButton(text="لونا ارز ( بیزینس💶)", callback_data=f"menu_exchange_{user_id}"), InlineKeyboardButton(text="🛒 سوپرمارکت", callback_data=f"menu_shop_{user_id}")],
        [InlineKeyboardButton(text="کارخونه فمبویا🍪", callback_data=f"menu_factory_{user_id}"), InlineKeyboardButton(text="لونا فرند🎀", callback_data=f"menu_luna_friend_{user_id}")],
        [InlineKeyboardButton(text="🏙️ شهر فمبوی‌ها", callback_data=f"menu_city_{user_id}"), InlineKeyboardButton(text="🐭 شکار موش", callback_data=f"menu_mouse_{user_id}")],
        [InlineKeyboardButton(text="🏆 لیدربرد", callback_data=f"menu_leaderboard_{user_id}")],
        [InlineKeyboardButton(text="➕ افزودن به گروه خودت", url="https://t.me/LunaFMbot?startgroup=true")]
    ])

def get_back_keyboard(target, user_id):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"{target}_{user_id}")]])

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
        LUNA_COIN_PRICE = max(0.1, round(LUNA_COIN_PRICE + random.uniform(-0.05, 0.05), 2))
        await asyncio.sleep(0.5)

async def background_tasks():
    while True:
        current_time = time.time()
        for user in await users_collection.find({"male_cats": {"$gte": 1}, "female_cats": {"$gte": 1}, "inventory.milk": {"$gt": 0}}).to_list(None):
            if current_time - user.get("last_cat_birth", 0) >= 86400:
                kittens = random.randint(1, 3)
                await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"last_cat_birth": current_time}, "$inc": {"kittens": kittens, "inventory.milk": -1}})
                try: await bot.send_message(user["user_id"], f"🐱 **خبر خوش!**\nگربه‌هات {kittens} تا بچه گربه به دنیا آوردن! (۱ شیر مصرف شد)")
                except: pass
        for user in await users_collection.find({"kittens": {"$gt": 0}, "sick_kitten": False}).to_list(None):
            if random.random() < 0.05:
                await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"sick_kitten": True}})
                kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="پرداخت ۱۰ سکه D:", callback_data=f"heal_kitten_{user['user_id']}")],[InlineKeyboardButton(text="بزار بمیره:)", callback_data=f"kill_kitten_{user['user_id']}")]])
                try: await bot.send_message(user["user_id"], "🦠 **بچه گربه‌ت مریض شده!**\nهزینه دوای اون ۱۰ لونا پوینت هست.", reply_markup=kb)
                except: pass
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
        for user in await users_collection.find({"factory_level": {"$gte": 1}}).to_list(None):
            fl = user.get("factory_level", 1)
            produce_time = (15 - (fl - 1)) * 60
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
        private_welcome = ("درود ! من لونام 😶\nمن یه فمبویم 👈👉\nاگه میخوای منو بشناسی منو باید بیاری تو گروهتون !\nآیدی من یعنی @LunaFMbot رو بده بهش و بگو منو عضو کنه^^\nاگه خودت مالکی کافیه بزنی رو دکمه زیر 👇")
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ افزودن به گروه", url="https://t.me/LunaFMbot?startgroup=true")]])
        await message.reply(private_welcome, reply_markup=kb)
    else:
        await message.reply("من لونام :) یه فمبوی بازیگوش👈👉 !\nاگه میخوای باهام ارتباط بگیری باید بلد باشی چطوری باهام رفتار کنی^^ و اگر نه باهات دوست نمیشم😶\nکافیه از /help استفاده کنی !")
        user = await users_collection.find_one({"user_id": user_id})
        if not user:
            await message.reply("س-سلام :) فکر کنم تو قراره صاحاب من باشی^^ اسم منو چی میزاری؟😶")
            await state.set_state(RegisterState.waiting_for_name)
        else: await message.reply(f"خوش برگشتی {user['name']}! 🐱", reply_markup=get_main_keyboard(user_id))

@dp.callback_query(F.data == "check_join")
async def check_join(callback: types.CallbackQuery):
    if await is_member(callback.from_user.id): await callback.message.edit_text("✅ عضو شدی! حالا /start رو بزن.")
    else: await callback.answer("❌ هنوز عضو نشدی!", show_alert=True)

@dp.message(RegisterState.waiting_for_name, F.text)
async def process_name(message: types.Message, state: FSMContext):
    if message.chat.type == ChatType.PRIVATE or message.text.startswith('/'): return
    user_name = message.text.strip()
    if any(bad in user_name.lower() for bad in BAD_WORDS): return await message.reply("ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔")
    if await users_collection.find_one({"user_id": message.from_user.id}):
        await state.clear(); return await message.reply("ثبت‌نام کردی!")
    await users_collection.insert_one({
        "user_id": message.from_user.id, "name": user_name, "luna_points": 0, "luna_xp": 0, "luna_level": 1, 
        "luna_age": 2, "luna_hunger": 100, "last_luna_call": 0, "last_hunger_update": time.time(),
        "inventory": {"milk": 0, "strawberry": 0, "cake": 0, "patch_patch": 0}, "collection": [], "friends": [],
        "cats": 0, "male_cats": 0, "female_cats": 0, "last_cat_birth": 0, "kittens": 0, "sick_kitten": False, 
        "miner_level": 0, "last_miner_collect": 0, "luna_coin": 0, "is_blocked": False, "last_mouse_time": 0, "mouse_correct": [], 
        "achievements": [], "city_population": 0, "city_houses": 0, "last_city_rent": time.time(), 
        "city_10_bonus": False, "factory_level": 0, "last_factory_produce": 0, "last_cat_pet": 0,
        "last_steal_time": 0, "bank_level": 1, "bank_balance": 0, "last_luna_pet": 0, "last_chat_id": 0
    })
    await message.reply(f"وقتی گفت بگو یعنی الان اسمم **{user_name}** شده؟؟؟ چه باحاله🤗", reply_markup=get_main_keyboard(message.from_user.id))
    await state.clear()

# --- راهنما و پنل ---
HELP_TEXT = (
    "🌙 **راهنمای کامل لونا**\n\n"
    "**دستورات متنی:**\n"
    "`لونا` / `لونا پوینت`: گرفتن پوینت\n"
    "`ناز`: نوازش لونا (۱ تا ۲۰ پوینت)\n"
    "`پنل` / `مای لونا`: دیدن وضعیت\n"
    "`لونا فایت [عدد]`: شروع شرط‌بندی\n"
    "`دوست شو`: دوست شدن (با ریپلای)\n"
    "`هدیه تدی/گیفت/ستاره`: هدیه دادن (با ریپلای)\n"
    "`دزدی`: دزدی از کاربر (با ریپلای، ۱ تا ۲۰ پوینت)\n"
    "`انتقال [عدد]`: انتقال لونا پوینت به کاربر (با ریپلای)\n"
    "`واریز بانک [مبلغ]`: واریز به بانک (۵٪ مالیات)\n"
    "`برداشت بانک [مبلغ]`: برداشت از بانک (۵٪ مالیات)\n\n"
    "**🏦 بانک:**\n"
    "با واریز پوینت به بانک، ازش محافظت کن (۵٪ مالیات).\n"
    "سطح بانک رو ارتقا بده تا سقف بیشتری داشته باشی.\n\n"
    "**🏆 لیدربرد:**\n"
    "دو نوع لیدربرد داری: **گروه خودت** و **کامیونیتی**.\n\n"
    "**بخش‌های منو:**\n"
    "مای لونا😖\n🏰 کلن\n🏦 بانک\n🐱 مزرعه گربه‌ها\n⛏️ ماینر\n💎 لونا ارز\n🛒 سوپرمارکت\n🍪 کارخونه فمبویا\n🎀 لونا فرند\n🏙️ شهر فمبوی‌ها\n🐭 شکار موش\n🏆 لیدربرد"
)

@dp.message(Command("help"))
@dp.message(F.text.lower().in_(["راهنما", "help"]))
async def cmd_help(message: types.Message): await message.reply(HELP_TEXT, parse_mode="Markdown", reply_markup=get_main_keyboard(message.from_user.id))

@dp.message(F.text.lower().in_(["پنل", "مای لونا"]))
async def cmd_panel(message: types.Message):
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if not user: return await message.reply("اول /start رو بزن.")
    await process_user_stats(message.from_user.id)
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if user.get("luna_age", 2) >= 10 and not user.get("city_10_bonus"):
        await users_collection.update_one({"user_id": message.from_user.id}, {"$inc": {"luna_points": 1000}, "$set": {"city_10_bonus": True}})
        await message.reply("🎉 **شهر فمبوی‌ها برات باز شد✅️**\nلونا به ۱۰ سالگی رسید و ۱۰۰۰ لونا پوینت هدیه گرفت!")
    xp_bar = get_xp_bar(user['luna_xp'])
    total_cats = user.get('male_cats', 0) + user.get('female_cats', 0) + user.get('kittens', 0)
    panel_text = (
        f"👤 **پنل شما**\n"
        f"📛 اسم لونا: **{user['name']}**\n"
        f"👈👉 **سطح : {user['luna_level']}**  XP: {xp_bar}\n"
        f"🎂 سن لونا: {user['luna_age']} سال\n"
        f"💰 پوینت: **{user['luna_points']}**\n"
        f"🪙 ارز: **{user.get('luna_coin', 0)}**\n"
        f"🍼 گشنگی: **{user['luna_hunger']}٪**\n"
        f"🏙️ جمعیت: {user.get('city_population', 0)} | خونه: {user.get('city_houses', 0)}\n"
        f"🍪 پچ‌پچ: {user.get('inventory', {}).get('patch_patch', 0)} | کارخانه: لول {user.get('factory_level', 0)}\n"
        f"🐱 تعداد کل گربه‌ها: {total_cats} عدد"
    )
    await message.reply(panel_text, parse_mode="Markdown", reply_markup=get_main_keyboard(message.from_user.id))

# ==========================================
# بخش دکمه‌های شیشه‌ای (با امنیت کامل)
# ==========================================

@dp.callback_query(F.data.startswith("menu_main_"))
async def menu_main(cb: types.CallbackQuery, state: FSMContext):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    await state.clear()
    await cb.message.edit_text("منوی اصلی:", reply_markup=get_main_keyboard(owner_id))

@dp.callback_query(F.data.startswith("menu_my_luna_"))
async def menu_my_luna(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("اول /start بزن.", show_alert=True)
    await process_user_stats(owner_id)
    user = await users_collection.find_one({"user_id": owner_id})
    xp_bar = get_xp_bar(user['luna_xp'])
    total_cats = user.get('male_cats', 0) + user.get('female_cats', 0) + user.get('kittens', 0)
    text = (
        f"😖 **مای لونا**\n\n"
        f"📛 **اسم لونا:** {user.get('name')}\n"
        f"👈👉 **سطح : {user.get('luna_level')}**  XP: {xp_bar}\n"
        f"🎂 **سن:** {user.get('luna_age')} سال\n"
        f"💰 **لونا پوینت:** {user.get('luna_points')}\n"
        f"🍼 **گشنگی:** {user.get('luna_hunger')}٪\n"
        f"🐱 **تعداد کل گربه‌ها:** {total_cats} عدد\n"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="یخچال 🧊", callback_data=f"my_luna_fridge_{owner_id}"), InlineKeyboardButton(text="غذا دادن به لونا 🍽️", callback_data=f"my_luna_feed_{owner_id}")],
        [InlineKeyboardButton(text="هدیه غذا به دوستات 🎁", callback_data=f"my_luna_gift_food_{owner_id}"), InlineKeyboardButton(text="تغییر اسم (۵۰ پوینت) 📝", callback_data=f"my_luna_change_name_{owner_id}")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]
    ])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("my_luna_change_name_"))
async def my_luna_change_name(cb: types.CallbackQuery, state: FSMContext):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    await state.set_state(RegisterState.waiting_for_new_name)
    await cb.message.edit_text("📝 **تغییر اسم لونا**\n\nاسم جدید لونا رو به صورت متن و **حداکثر ۱۰ کلمه** بفرست:\n(هزینه: ۵۰ لونا پوینت)", reply_markup=get_back_keyboard("menu_my_luna", owner_id))

@dp.message(RegisterState.waiting_for_new_name, F.text)
async def process_new_name(message: types.Message, state: FSMContext):
    if message.text.startswith('/'): return
    new_name = message.text.strip()
    if len(new_name.split()) > 10: return await message.reply("❌ اسم نباید بیشتر از ۱۰ کلمه باشه!")
    if any(bad in new_name.lower() for bad in BAD_WORDS): return await message.reply("ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔")
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if user.get("luna_points", 0) < 50:
        await state.clear(); return await message.reply("❌ پوینت کافی نداری! (نیاز: ۵۰)", reply_markup=get_back_keyboard("menu_my_luna", message.from_user.id))
    await users_collection.update_one({"user_id": message.from_user.id}, {"$set": {"name": new_name}, "$inc": {"luna_points": -50}})
    await clans_collection.update_many({"members.user_id": message.from_user.id}, {"$set": {"members.$[elem].name": new_name}}, array_filters=[{"elem.user_id": message.from_user.id}])
    await users_collection.update_many({"friends.user_id": message.from_user.id}, {"$set": {"friends.$[elem].name": new_name}}, array_filters=[{"elem.user_id": message.from_user.id}])
    await message.reply(f"✅ اسم لونا با موفقیت به **{new_name}** تغییر کرد! (۵۰ پوینت کسر شد)", reply_markup=get_main_keyboard(message.from_user.id))
    await state.clear()

@dp.callback_query(F.data.startswith("my_luna_fridge_"))
async def my_luna_fridge(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); inv = user.get("inventory", {})
    text = f"🧊 **یخچال لونا**\n\n🥛 شیر: {inv.get('milk', 0)}\n🍓 توت‌فرنگی: {inv.get('strawberry', 0)}\n🍰 کیک: {inv.get('cake', 0)}\n🍪 پچ‌پچ: {inv.get('patch_patch', 0)}\n"
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_my_luna", owner_id), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("my_luna_feed_"))
async def my_luna_feed(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); inv = user.get("inventory", {})
    kb_buttons = []
    if inv.get("milk", 0) > 0: kb_buttons.append([InlineKeyboardButton(text="دادن شیر 🥛", callback_data=f"feed_milk_{owner_id}")])
    if inv.get("strawberry", 0) > 0: kb_buttons.append([InlineKeyboardButton(text="دادن توت‌فرنگی 🍓", callback_data=f"feed_strawberry_{owner_id}")])
    if inv.get("cake", 0) > 0: kb_buttons.append([InlineKeyboardButton(text="دادن کیک 🍰", callback_data=f"feed_cake_{owner_id}")])
    if inv.get("patch_patch", 0) > 0: kb_buttons.append([InlineKeyboardButton(text="دادن پچ‌پچ 🍪", callback_data=f"feed_patch_{owner_id}")])
    if not kb_buttons:
        text = "🍽️ **غذا دادن به لونا**\n\nشما هیچ غذایی توی یخچال ندارید!\nاز سوپرمارکت خرید کنید."
    else:
        text = "🍽️ **غذا دادن به لونا**\n\nچه غذایی بهش میدی؟"
    kb_buttons.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_my_luna_{owner_id}")])
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("feed_"))
async def process_feeding(cb: types.CallbackQuery):
    parts = cb.data.split("_")
    food_type = parts[1]
    owner_id = int(parts[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    food_info = {"milk": {"name": "شیر", "emoji": "🥛", "hunger": 20}, "strawberry": {"name": "توت‌فرنگی", "emoji": "🍓", "hunger": 40}, "cake": {"name": "کیک", "emoji": "🍰", "hunger": 60}, "patch": {"name": "پچ‌پچ", "emoji": "🍪", "hunger": 80}}
    if food_type not in food_info: return
    item_key = "patch_patch" if food_type == "patch" else food_type
    if user.get("inventory", {}).get(item_key, 0) > 0:
        new_hunger = min(100, user.get("luna_hunger", 0) + food_info[food_type]["hunger"])
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {f"inventory.{item_key}": -1}, "$set": {"luna_hunger": new_hunger}})
        await cb.message.edit_text(f"😋 لونا {food_info[food_type]['emoji']} {food_info[food_type]['name']} رو خورد!\n🍼 گشنگی‌اش به {new_hunger}٪ رسید.", reply_markup=get_back_keyboard("menu_my_luna", owner_id))
    else: await cb.answer("❌ این غذا رو نداری!", show_alert=True)

@dp.callback_query(F.data.startswith("my_luna_gift_food_"))
async def my_luna_gift_food(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    friends = user.get("friends", [])
    if not friends:
        return await cb.message.edit_text("شما هیچ دوستی ندارید!", reply_markup=get_back_keyboard("menu_my_luna", owner_id))
    kb = []
    for f in friends[:10]: 
        kb.append([InlineKeyboardButton(text=f["name"], callback_data=f"gift_food_to_{f['user_id']}_{owner_id}")])
    kb.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_my_luna_{owner_id}")])
    await cb.message.edit_text("🎁 به کدوم دوستت غذا هدیه بدی؟ (۱ شیر)", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))

@dp.callback_query(F.data.startswith("gift_food_to_"))
async def gift_food_to(cb: types.CallbackQuery):
    parts = cb.data.split("_")
    target_id = int(parts[-2]); owner_id = int(parts[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    owner_user = await users_collection.find_one({"user_id": owner_id})
    if not any(f["user_id"] == target_id for f in owner_user.get("friends", [])):
        return await cb.answer("❌ این کاربر دوست شما نیست!", show_alert=True)
    if owner_user.get("inventory", {}).get("milk", 0) > 0:
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"inventory.milk": -1}})
        await users_collection.update_one({"user_id": target_id}, {"$inc": {"inventory.milk": 1}})
        await cb.message.edit_text("✅ ۱ شیر به دوستت هدیه دادی!", reply_markup=get_back_keyboard("menu_my_luna", owner_id))
        try: await cb.bot.send_message(target_id, f"🎁 دوستت {owner_user.get('name')} بهت ۱ شیر هدیه داد!")
        except: pass
    else: await cb.answer("❌ شیر نداری!", show_alert=True)

@dp.callback_query(F.data.startswith("menu_luna_friend_"))
async def menu_luna_friend(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); friends_count = len(user.get("friends", []))
    text = f"🎀 **لونا فرند**\n\nتعداد دوستام: **{friends_count}** نفر\n\nبا دوستات هدیه رد و بدل کن و کلکسیونت رو کامل کن!"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 لیست دوستان", callback_data=f"friend_list_{owner_id}"), InlineKeyboardButton(text="✨ کلکسیون من", callback_data=f"friend_collection_{owner_id}")],
        [InlineKeyboardButton(text="🎁 راهنمای لونا فرند", callback_data=f"friend_help_{owner_id}")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]
    ])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("friend_help_"))
async def friend_help(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    text = ("🎈 **راهنمای لونا فرند**\n\n**چطور دوست بشم؟**\nکافیه روی پیام کسی که می‌خوای باهاش دوست بشی توی گروه ریپلای کنی و بنویسی:\n`دوست شو`\n\n**چطور هدیه بدم؟**\nبعد از دوست شدن، برو توی «مای لونا» -> «هدیه غذا به دوستات» و روی اسم دوستت بزن تا براش غذا بفرستی.\n\n**هدیه‌های کلکسیونی:**\nبرای خرید هدیه (تدی، گیفت، ستاره)، توی گروه روی پیام دوستت ریپلای کن و بنویس:\n`هدیه تدی`\n`هدیه گیفت`\n`هدیه ستاره`")
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_luna_friend", owner_id), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("friend_list_"))
async def friend_list(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); friends = user.get("friends", [])
    if not friends: text = "👥 **لیست دوستان**\n\nشما هنوز هیچ دوستی ندارید!\nبرای دوست شدن، روی پیام طرف توی گروه ریپلای کن و بنویس `دوست شو`"
    else:
        text = "👥 **لیست دوستان**\n\n"
        for idx, f in enumerate(friends[-10:]): text += f"{idx+1}. {f['name']}\n"
        if len(friends) > 10: text += f"+{len(friends) - 10} نفر دیگر"
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_luna_friend", owner_id), parse_mode="Markdown")

@dp.message(F.text.lower() == "دوست شو")
async def become_friends(message: types.Message):
    if message.chat.type == ChatType.PRIVATE: return await message.reply("❌ دوست شدن فقط توی گروه‌ها انجام میشه!")
    if not message.reply_to_message: return await message.reply("❌ روی پیام کسی که می‌خوای باهاش دوست بشی ریپلای کن.")
    sender_uid = message.from_user.id; target_uid = message.reply_to_message.from_user.id
    if sender_uid == target_uid: return await message.reply("❌ نمی‌تونی با خودت دوست بشی!")
    sender = await users_collection.find_one({"user_id": sender_uid}); target = await users_collection.find_one({"user_id": target_uid})
    if not sender or not target: return await message.reply("❌ هر دو کاربر باید توی ربات ثبت‌نام کرده باشن.")
    sender_friends = sender.get("friends", [])
    if any(f["user_id"] == target_uid for f in sender_friends): return await message.reply("❌ شما قبلاً با این شخص دوست شدید!")
    await users_collection.update_one({"user_id": sender_uid}, {"$push": {"friends": {"user_id": target_uid, "name": target.get("name")}}})
    await users_collection.update_one({"user_id": target_uid}, {"$push": {"friends": {"user_id": sender_uid, "name": sender.get("name")}}})
    sender_mention = get_mention_html(sender.get("name"), sender_uid); target_mention = get_mention_html(target.get("name"), target_uid)
    await message.reply(f"🎀 **دوستی جدید!**\n{sender_mention} و {target_mention} حالا با هم دوست شدن! .✦ ݁˖", parse_mode="HTML")

@dp.callback_query(F.data.startswith("friend_collection_"))
async def friend_collection(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); collection = user.get("collection", [])
    if not collection: text = "✨️ **کلکسیون من**\n\nهنوز هیچ هدیه‌ای نگرفتی!"
    else:
        text = "✨️ **کلکسیون من**\n\n"
        for idx, item in enumerate(collection[-3:]): text += f"{idx+1}. از {item['sender_name']} یه {item['name']} گرفتی ݁ ˖Ი𐑼ֶָ֢\n"
        if len(collection) > 3: text += f"+{len(collection) - 3} نفر دیگر\n"
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="آمار هدایا", callback_data=f"friend_stats_{owner_id}")],[InlineKeyboardButton(text="بازگشت🔚", callback_data=f"menu_luna_friend_{owner_id}")]]), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("friend_stats_"))
async def friend_stats(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); collection = user.get("collection", [])
    gift_counts = {"🧸": 0, "🎁": 0, "⭐️": 0}
    for item in collection:
        if item["name"] in gift_counts: gift_counts[item["name"]] += 1
    text = f"تعداد هدایای شما:\n\n🧸: {gift_counts['🧸']}\n🎁: {gift_counts['🎁']}\n⭐️: {gift_counts['⭐️']}"
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("friend_collection", owner_id), parse_mode="Markdown")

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
    except Exception as e: await message.reply("❌ فرمت اشتباه. مثال: `هدیه تدی` (به همراه ریپلای)")

@dp.callback_query(F.data.startswith("menu_farm_"))
async def menu_farm(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    text = (
        f"🐱 **مزرعه گربه‌ها**\n\n"
        f"👦 گربه‌های پسر: **{user.get('male_cats', 0)}**\n"
        f"👧 گربه‌های دختر: **{user.get('female_cats', 0)}**\n"
        f"🍼 بچه گربه‌ها: **{user.get('kittens', 0)}**\n"
        f"🥛 شیر موجود در یخچال: **{user.get('inventory', {}).get('milk', 0)}**\n\n"
        f"💡 **نکته:** گربه‌ها برای بچه‌دار شدن باید شیر کافی داشته باشن!\n"
        f"🎮 می‌تونی گربه‌هات رو نوازش کنی و جایزه بگیری."
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👦 خرید پسر (۱۵)", callback_data=f"farm_buy_male_{owner_id}"), InlineKeyboardButton(text="👧 خرید دختر (۱۵)", callback_data=f"farm_buy_female_{owner_id}")],
        [InlineKeyboardButton(text="🥛 خرید شیر (۱)", callback_data=f"shop_milk_{owner_id}"), InlineKeyboardButton(text="🎮 نوازش گربه‌ها", callback_data=f"farm_pet_{owner_id}")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]
    ])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("farm_buy_male_"))
async def buy_male(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if user.get("luna_points", 0) >= 15:
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -15, "male_cats": 1, "cats": 1}})
        await cb.answer("✅ گربه پسر خریدی!", show_alert=True); await menu_farm(cb)
    else: await cb.answer("❌ پوینت کمه!", show_alert=True)

@dp.callback_query(F.data.startswith("farm_buy_female_"))
async def buy_female(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if user.get("luna_points", 0) >= 15:
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -15, "female_cats": 1, "cats": 1}})
        await cb.answer("✅ گربه دختر خریدی!", show_alert=True); await menu_farm(cb)
    else: await cb.answer("❌ پوینت کمه!", show_alert=True)

@dp.callback_query(F.data.startswith("farm_pet_"))
async def farm_pet(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    total_cats = user.get('male_cats', 0) + user.get('female_cats', 0) + user.get('kittens', 0)
    if total_cats == 0: return await cb.answer("❌ اول باید یه گربه بخری!", show_alert=True)
    current_time = time.time(); last_pet = user.get("last_cat_pet", 0)
    if current_time - last_pet < 3600: return await cb.answer(f"❌ گربه‌ها خسته شدن! {int((3600 - (current_time - last_pet)) // 60)} دقیقه صبر کن.", show_alert=True)
    earned = random.randint(1, 5) * total_cats
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": earned}, "$set": {"last_cat_pet": current_time}})
    await cb.message.edit_text(f"🎮 **نوازش گربه‌ها**\n\nتو گربه‌هات رو نوازش کردی و اونا خیلی خوشحال شدن! 🥰\n✨ بابت این کار **{earned} لونا پوینت** گرفتی!", reply_markup=get_back_keyboard("menu_farm", owner_id))

@dp.callback_query(F.data.startswith("menu_shop_"))
async def menu_shop(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    await cb.message.edit_text(
        "🛒 **سوپرمارکت**",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🍓 توت (۳)", callback_data=f"shop_strawberry_{owner_id}"), InlineKeyboardButton(text="🍰 کیک (۵)", callback_data=f"shop_cake_{owner_id}")],
            [InlineKeyboardButton(text="🍪 پچ‌پچ (۱۰)", callback_data=f"shop_patch_{owner_id}")],
            [InlineKeyboardButton(text="🥛 شیر (۱)", callback_data=f"shop_milk_{owner_id}")],
            [InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]
        ])
    )

@dp.callback_query(F.data.startswith("shop_"))
async def shop_buy(cb: types.CallbackQuery):
    if cb.data.startswith("shop_shield"): return
    parts = cb.data.split("_")
    item = parts[1]
    owner_id = int(parts[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    prices = {"strawberry": 3, "cake": 5, "milk": 1, "patch": 10}
    if item not in prices: return
    if user.get("luna_points", 0) >= prices[item]:
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -prices[item], f"inventory.{item if item != 'patch' else 'patch_patch'}": 1}})
        await cb.answer("✅ خریداری شد!", show_alert=True); await menu_shop(cb)
    else: await cb.answer("❌ پوینت کمه!", show_alert=True)

@dp.callback_query(F.data.startswith("menu_factory_"))
async def menu_factory(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); fl = user.get("factory_level", 0)
    if fl == 0:
        text = "🍪 **کارخانه**\nقیمت: ۱۵۰۰ پوینت"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="خرید", callback_data=f"factory_buy_{owner_id}")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]])
    else:
        produce_time = 15 - (fl - 1); sell_price = 10 + (fl * 5)
        text = f"🍪 **کارخانه**\nلول: {fl}\n⏱ زمان تولید: {produce_time} دقیقه\n💶 قیمت فروش (۱۰ تا): {sell_price} پوینت"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🎀 ارتقا", callback_data=f"factory_upgrade_{owner_id}"), InlineKeyboardButton(text="🍪 فروش پچ‌پچ", callback_data=f"factory_sell_menu_{owner_id}")],[InlineKeyboardButton(text="🏭 فروش کارخانه", callback_data=f"factory_sell_factory_{owner_id}")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("factory_buy_"))
async def factory_buy(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if user.get("luna_points", 0) >= 1500:
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -1500, "factory_level": 1}, "$set": {"last_factory_produce": time.time()}})
        await cb.answer("✅ کارخانه خریداری شد!", show_alert=True); await menu_factory(cb)
    else: await cb.answer("❌ پوینت کمه!", show_alert=True)

@dp.callback_query(F.data.startswith("factory_sell_menu_"))
async def factory_sell_menu(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); fl = user.get("factory_level", 1); patch_count = user.get("inventory", {}).get("patch_patch", 0)
    sellable = patch_count // 10; price = 10 + (fl * 5); income = sellable * price
    text = f"~ | تعداد پچ‌پچ: **{patch_count}**\n~ ~ | درآمد: **{income}** پوینت"
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🍪 بفروش", callback_data=f"do_sell_patch_{owner_id}")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_factory_{owner_id}")]]), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("do_sell_patch_"))
async def do_sell_patch(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); fl = user.get("factory_level", 1); patch_count = user.get("inventory", {}).get("patch_patch", 0)
    sellable = patch_count // 10
    if sellable == 0: return await cb.answer("❌ نیاز به حداقل ۱۰ پچ‌پچ!", show_alert=True)
    amount = sellable * 10; price = 10 + (fl * 5); income = sellable * price
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": income, "inventory.patch_patch": -amount}})
    await cb.message.edit_text(f"**{income}** عدد سود کردی و به لونا پوینت هات اضافه شد >⩊<.ᐟ😖💶", reply_markup=get_back_keyboard("menu_factory", owner_id))

@dp.callback_query(F.data.startswith("factory_upgrade_"))
async def factory_upgrade(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); fl = user.get("factory_level", 1)
    if fl >= 10: return await cb.answer("❌ کارخانه به حداکثر لول (۱۰) رسیده!", show_alert=True)
    cost = fl * 500; next_time = 15 - fl; next_price = 10 + ((fl + 1) * 5)
    text = (f"|-لول فعلی کارخونه فمبویا 🎀 **{fl}** .✦ ݁˖\n|--لول بعد ارتقاع کارخونت🍪 **{fl+1}**\n|---سرعت بعد ارتفاع💶 : هر ۱۰ پچ‌پچ در **{next_time}** دقیقه\n|---قیمت فروش بعدی💶 : **{next_price}** لونا پوینت\n\n💰 **هزینه ارتقا:** {cost} لونا پوینت")
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ ارتقا بده", callback_data=f"confirm_factory_upgrade_{owner_id}")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_factory_{owner_id}")]]), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("confirm_factory_upgrade_"))
async def confirm_factory_upgrade(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); fl = user.get("factory_level", 1); cost = fl * 500
    if user.get("luna_points", 0) >= cost:
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -cost, "factory_level": 1}})
        await cb.answer("✅ کارخانه ارتقا یافت!", show_alert=True); await menu_factory(cb)
    else: await cb.answer(f"❌ پوینت کمه! (نیاز: {cost})", show_alert=True)

@dp.callback_query(F.data.startswith("factory_sell_factory_"))
async def factory_sell_factory(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); fl = user.get("factory_level", 1)
    refund = (fl * 500) // 2
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": refund, "factory_level": -fl}})
    await cb.answer(f"✅ کارخانه فروخته شد و {refund} پوینت گرفتی.", show_alert=True); await menu_factory(cb)

@dp.callback_query(F.data.startswith("menu_city_"))
async def menu_city(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if user.get("luna_age", 2) < 10: return await cb.answer("🔒 شهر فقط در ۱۰ سالگی!", show_alert=True)
    text = f"🏙️ شهر\nجمعیت: {user.get('city_population', 0)} | خونه: {user.get('city_houses', 0)}"
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🏠 ساخت خونه (۸۰۰)", callback_data=f"city_build_house_{owner_id}")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]]))

@dp.callback_query(F.data.startswith("city_build_house_"))
async def city_build_house(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if user.get("luna_points", 0) >= 800:
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -800, "city_houses": 1}})
        await cb.answer("✅ خونه ساخته شد!", show_alert=True); await menu_city(cb)
    else: await cb.answer("❌ پوینت کمه!", show_alert=True)

@dp.callback_query(F.data.startswith("menu_mouse_"))
async def menu_mouse(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if time.time() - user.get("last_mouse_time", 0) < 300: return await cb.answer("۵ دقیقه صبر کن!", show_alert=True)
    holes = random.sample([1,2,3,4,5,6], 2)
    await users_collection.update_one({"user_id": owner_id}, {"$set": {"mouse_correct": holes, "last_mouse_time": time.time()}})
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🐁", callback_data=f"mouse_1_{owner_id}"), InlineKeyboardButton(text="🐁", callback_data=f"mouse_2_{owner_id}"), InlineKeyboardButton(text="🐁", callback_data=f"mouse_3_{owner_id}")],[InlineKeyboardButton(text="🐁", callback_data=f"mouse_4_{owner_id}"), InlineKeyboardButton(text="🐁", callback_data=f"mouse_5_{owner_id}"), InlineKeyboardButton(text="🐁", callback_data=f"mouse_6_{owner_id}")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]])
    await cb.message.edit_text("🐭 موش کجاست؟ روی یکی از موش‌ها بزن.", reply_markup=kb)

@dp.callback_query(F.data.startswith("mouse_"))
async def mouse_click(cb: types.CallbackQuery):
    parts = cb.data.split("_")
    hole = int(parts[1])
    owner_id = int(parts[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if not user.get("mouse_correct"): return await cb.answer("بازی تمومه!", show_alert=True)
    correct = user.get("mouse_correct", [])
    await users_collection.update_one({"user_id": owner_id}, {"$set": {"mouse_correct": []}})
    if hole in correct:
        earned = random.randint(1, 10)
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": earned}})
        await cb.message.edit_text(f"🎯 بردی! {earned} پوینت.", reply_markup=get_back_keyboard("menu_main", owner_id))
    else: await cb.message.edit_text(f"❌ باختی! موش تو {correct[0]} و {correct[1]} بود.", reply_markup=get_back_keyboard("menu_main", owner_id))

@dp.callback_query(F.data.startswith("menu_leaderboard_"))
async def menu_leaderboard(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    text = "🏆 **لیدربرد**\n\nکدوم لیدربرد رو می‌خوای ببینی؟"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="لیدربرد همین گروه🐮", callback_data=f"leaderboard_group_{owner_id}"), InlineKeyboardButton(text="کامیونیتی لونا🌙", callback_data=f"leaderboard_community_{owner_id}")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]
    ])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("leaderboard_community_"))
async def leaderboard_community(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    top_users = await users_collection.find().sort("luna_points", -1).limit(10).to_list(10)
    top_clans = await clans_collection.find().sort([("level", -1), ("treasury", -1)]).limit(10).to_list(10)
    text = "🌙 **کامیونیتی لونا - ۱۰ برتر**\n\n"
    text += "👑 **کاربران برتر (بر اساس لونا پوینت):**\n"
    if not top_users: text += "هنوز کاربری نیست.\n"
    else:
        for i, u in enumerate(top_users, 1):
            medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
            text += f"{medal} {u.get('name', 'بی‌نام')} - **{u.get('luna_points', 0):,}** پوینت | سطح {u.get('luna_level', 1)} | سن {u.get('luna_age', 2)}\n"
    text += "\n🏰 **کلن‌های برتر (بر اساس سطح و خزانه):**\n"
    if not top_clans: text += "هنوز کلنی نیست.\n"
    else:
        for i, c in enumerate(top_clans, 1):
            medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
            text += f"{medal} {c.get('name', 'بی‌نام')} (سطح {c.get('level', 1)}) - خزانه: {c.get('treasury', 0):,} | UID: `{c.get('uid', 'نامشخص')}`\n"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_leaderboard_{owner_id}")]])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("leaderboard_group_"))
async def leaderboard_group(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    if cb.message.chat.type not in ["group", "supergroup"]:
        return await cb.answer("❌ این لیدربرد فقط توی گروه‌ها قابل مشاهده است!", show_alert=True)
    chat_id = cb.message.chat.id
    group_name = cb.message.chat.title or "این گروه"
    top_users = await users_collection.find({"last_chat_id": chat_id}).sort("luna_points", -1).limit(10).to_list(10)
    text = f"🐮 **لیدربرد {group_name}**\n\n"
    if not top_users:
        text += "❌ **هنوز هیچ کاربری توی این گروه ثبت‌نام نکرده!**\n\n💡 **راهنما:** کاربرایی که توی این گروه بازی می‌کنن یا پیام می‌دن، توی این لیست قرار می‌گیرن.\nاگه جدیداً عضو شدی، یه بار `/start` بزن یا یه پیام توی گروه بفرست تا توی لیست بیای."
    else:
        text += "👑 **۱۰ برتر این گروه (بر اساس لونا پوینت):**\n\n"
        for i, u in enumerate(top_users, 1):
            medal = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
            text += f"{medal} {u.get('name', 'بی‌نام')} - **{u.get('luna_points', 0):,}** پوینت | سطح {u.get('luna_level', 1)} | سن {u.get('luna_age', 2)}\n"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_leaderboard_{owner_id}")]])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("menu_miner_"))
async def menu_miner(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); m_lvl = user.get("miner_level", 0)
    if m_lvl == 0:
        text = "⛏️ **ماینر لونا**\n\nشما هنوز هیچ ماینری ندارید!\nبا خرید ماینر می‌تونید هر ۲ ساعت لونا پوینت دربیارید.\n\n💰 **قیمت خرید:** ۱۰۰ لونا پوینت"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🛒 خرید ماینر", callback_data=f"miner_buy_{owner_id}")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]])
        return await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")
    income_per_2h = m_lvl
    current_time = time.time(); last_collected = user.get("last_miner_collect", current_time); hours_passed = (current_time - last_collected) / 3600
    ready_coins = int(hours_passed / 2) * income_per_2h
    text = f"⛏️ **ماینر لونا**\n\n📈 **لول ماینر شما:** {m_lvl}\n💶 **درآمد هر ۲ ساعت:** {income_per_2h} لونا پوینت\n📦 **سکه‌های آماده دریافت:** {ready_coins} لونا پوینت\n\n⚠️ هر ۲ ساعت یک بار می‌تونید جمع‌آوری کنید."
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="💰 جمع‌آوری سکه", callback_data=f"miner_collect_{owner_id}"), InlineKeyboardButton(text="⬆️ ارتقا ماینر", callback_data=f"miner_upgrade_menu_{owner_id}")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data.startswith("miner_buy_"))
async def miner_buy(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if user.get("luna_points", 0) >= 100:
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -100, "miner_level": 1}, "$set": {"last_miner_collect": time.time()}})
        await cb.answer("✅ ماینر خریداری شد!", show_alert=True); await menu_miner(cb)
    else: await cb.answer("❌ پوینت کافی نداری! (نیاز: ۱۰۰)", show_alert=True)

@dp.callback_query(F.data.startswith("miner_collect_"))
async def miner_collect(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); m_lvl = user.get("miner_level", 1); income_per_2h = m_lvl
    current_time = time.time(); last_collected = user.get("last_miner_collect", current_time); hours_passed = (current_time - last_collected) / 3600
    if hours_passed < 2: return await cb.answer(f"❌ هنوز {int((2 - hours_passed) * 60)} دقیقه مونده!", show_alert=True)
    ready_coins = int(hours_passed / 2) * income_per_2h
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": ready_coins}, "$set": {"last_miner_collect": current_time}})
    await cb.message.edit_text(f"✅ **{ready_coins} لونا پوینت جمع‌آوری شد!**\n\n💰 به موجودی شما اضافه شد.", reply_markup=get_back_keyboard("menu_miner", owner_id))

@dp.callback_query(F.data.startswith("miner_upgrade_menu_"))
async def miner_upgrade_menu(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); m_lvl = user.get("miner_level", 1)
    if m_lvl >= 5: return await cb.answer("❌ ماینر شما به حداکثر لول (۵) رسیده است!", show_alert=True)
    upgrade_cost = 100 * (2 ** (m_lvl - 1))
    text = f"⬆️ **ارتقا ماینر**\n\n📈 لول فعلی: **{m_lvl}**\n📈 لول بعدی: **{m_lvl + 1}**\n💶 درآمد بعدی: **{m_lvl + 1}** لونا پوینت (هر ۲ ساعت)\n\n💰 **هزینه ارتقا:** {upgrade_cost} لونا پوینت"
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ ارتقا بده", callback_data=f"confirm_miner_upgrade_{owner_id}")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_miner_{owner_id}")]]), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("confirm_miner_upgrade_"))
async def confirm_miner_upgrade(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); m_lvl = user.get("miner_level", 1)
    if m_lvl >= 5: return await cb.answer("❌ ماینر شما به حداکثر لول رسیده است!", show_alert=True)
    upgrade_cost = 100 * (2 ** (m_lvl - 1))
    if user.get("luna_points", 0) >= upgrade_cost:
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -upgrade_cost, "miner_level": 1}})
        await cb.answer("✅ ماینر ارتقا یافت!", show_alert=True); await menu_miner(cb)
    else: await cb.answer(f"❌ پوینت کافی نداری! (نیاز: {upgrade_cost})", show_alert=True)

async def luna_response(message: types.Message):
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if user and user.get("is_blocked"): return await message.reply("⛔ بسته شده.")
    if not await is_member(message.from_user.id): return await message.reply("عضو کانال شوید.", reply_markup=get_join_keyboard())
    if not user: return await message.reply("برو /start رو بزن.")
    await process_user_stats(message.from_user.id)
    if time.time() - user.get("last_luna_call", 0) < 120: 
        return await message.reply("هنوز خستم👈👉 2 دقیقه صبر کن")
    earned = random.randint(1, 5)
    await users_collection.update_one({"user_id": message.from_user.id}, {"$set": {"last_luna_call": time.time()}, "$inc": {"luna_points": earned}})
    await add_xp_and_check_level(message.from_user.id, 2)
    hunger_warning = "\n\nکم کم داره گشنم میشه😖🍔 بریم برام غذا بکیر با از دکمه پایین واسم کوکی بگیر بخورم 👈👉:)" if user.get("luna_hunger", 100) < 50 else ""
    
    gallery = [
        {"photo": "https://i.postimg.cc/jd6CJ7XP/In-Shot-20261212-034926121.jpg", "caption": f"H-Hey Hi ! چطوری🥺\nبفرما **{earned} لونا پوینت** :){hunger_warning}"},
        {"photo": "https://i.postimg.cc/sXwR55X7/In-Shot-20261212-042157285.jpg", "caption": f"𝖣𝗈ᑲɑ𝗋౿ **{earned} لونا پوینت** ִ ࣪𖤐.ᐟ{hunger_warning}"},
        {"photo": "https://i.postimg.cc/7L14YFyf/In-Shot-20261212-042237185.jpg", "caption": f"Hꪱׁׅ **{earned} لونا پوینت** ⋆˚꩜｡{hunger_warning}"},
        {"photo": "https://i.postimg.cc/QMZsDXwW/In-Shot-20261212-042301689.jpg", "caption": f"انقدر صدام نکن بیترادب😿 **{earned} لونا پوینت**{hunger_warning}"}
    ]
    
    chosen = random.choice(gallery)
    luna_kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🍪 کوکی", callback_data=f"give_patch_to_luna_{message.from_user.id}"), InlineKeyboardButton(text="➕ افزودن به گروه", url="https://t.me/LunaFMbot?startgroup=true")]])
    if random.random() < 0.45:
        try: await message.reply_photo(photo=chosen["photo"], caption=chosen["caption"], parse_mode="Markdown", reply_markup=luna_kb)
        except: await message.reply(chosen["caption"], parse_mode="Markdown", reply_markup=luna_kb)
    else: await message.reply(chosen["caption"], parse_mode="Markdown", reply_markup=luna_kb)

@dp.message(Command("luna", "لونا"))
@dp.message(F.text.lower().in_(["لونا", "لونا پوینت"]))
async def on_luna_called(message: types.Message): await luna_response(message)

@dp.message(F.text.lower() == "ناز")
async def pet_luna_command(message: types.Message):
    user_id = message.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    if not user: return await message.reply("❌ اول /start بزن تا باهام آشنا بشی!")
    last_pet = user.get("last_luna_pet", 0)
    if time.time() - last_pet < 60:
        remaining = int(60 - (time.time() - last_pet))
        return await message.reply(f"😖 هنوز خستم! {remaining} ثانیه دیگه دوباره نازم کن...")
    earned = random.randint(1, 20)
    await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": earned}, "$set": {"last_luna_pet": time.time()}})
    await add_xp_and_check_level(user_id, 1)
    await message.reply(f"م-مرسی نازم کردی😖:) بیا این **{earned}** لونا پوینت مال تو 🐈‍⬛️", parse_mode="Markdown")

@dp.callback_query(F.data.startswith("give_patch_to_luna_"))
async def give_patch_to_luna(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if user.get("inventory", {}).get("patch_patch", 0) > 0:
        new_hunger = min(100, user.get("luna_hunger", 0) + 50)
        await users_collection.update_one({"user_id": owner_id}, {"$inc": {"inventory.patch_patch": -1}, "$set": {"luna_hunger": new_hunger}})
        try:
            await cb.message.edit_caption(caption="مرسی سیرم کردییی:))", reply_markup=None)
        except:
            await cb.answer("مرسی سیرم کردییی:))", show_alert=True)
    else: await cb.answer("❌ پچ‌پچ نداری!", show_alert=True)

@dp.message(F.text.lower() == "خرید کارخانه")
async def text_buy_factory(message: types.Message):
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if user.get("luna_points", 0) >= 1500:
        await users_collection.update_one({"user_id": message.from_user.id}, {"$inc": {"luna_points": -1500, "factory_level": 1}})
        await message.reply("✅ کارخانه خریداری شد!", reply_markup=get_main_keyboard(message.from_user.id))
    else: await message.reply("❌ پوینت کمه!", reply_markup=get_main_keyboard(message.from_user.id))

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
        await message.reply("✅ پچ‌پچ خریداری شد!", reply_markup=get_main_keyboard(message.from_user.id))
    else: await message.reply("❌ پوینت کمه!", reply_markup=get_main_keyboard(message.from_user.id))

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
    await fights_collection.update_many({"chat_id": message.chat.id, "status": "waiting", "fight_id": {"$lt": str(int(time.time() - 300))}}, {"$set": {"status": "expired"}})
    fight_id = str(int(time.time()))
    await fights_collection.insert_one({"fight_id": fight_id, "starter_id": message.from_user.id, "starter_name": user.get("name"), "amount": amount, "players": [], "status": "waiting", "chat_id": message.chat.id})
    starter_mention = get_mention_html(user.get("name"), message.from_user.id)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🥊 من می‌جنگم!", callback_data=f"fight_join_{fight_id}")]])
    await message.reply(f"⚔️ **لونا فایت شروع شد!**\nشرط: **{amount} لونا پوینت**\nچه کسی جرات داره با {starter_mention} بجنگه؟! 👇", reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data.startswith("fight_join_"))
async def join_fight(cb: types.CallbackQuery):
    fight_id = cb.data.split("_")[2]
    user_id = cb.from_user.id
    fight = await fights_collection.find_one({"fight_id": fight_id})
    if not fight: return await cb.answer("❌ این فایت وجود نداره یا حذف شده.", show_alert=True)
    if fight["status"] != "waiting": return await cb.answer("❌ این فایت پر شده یا منقضی شده است.", show_alert=True)
    fight_start = int(fight_id)
    if time.time() - fight_start > 300:
        await fights_collection.update_one({"fight_id": fight_id}, {"$set": {"status": "expired"}})
        return await cb.answer("⏰ زمان این فایت تموم شده! یه فایت جدید بساز.", show_alert=True)
    if user_id == fight["starter_id"]: return await cb.answer("❌ نمیتونی با خودت بجنگی!", show_alert=True)
    user = await users_collection.find_one({"user_id": user_id})
    if not user: return await cb.answer("❌ اول /start بزن.", show_alert=True)
    if user.get("luna_points", 0) < fight["amount"]: return await cb.answer(f"❌ پوینت کافی نداری! نیاز: {fight['amount']}", show_alert=True)
    
    updated = await fights_collection.update_one({"fight_id": fight_id, "status": "waiting"}, {"$set": {"status": "processing", "opponent_id": user_id, "opponent_name": user.get("name")}})
    if updated.modified_count == 0: return await cb.answer("❌ این فایت پر شده یا یکی دیگه زودتر زده!", show_alert=True)
    
    winner_id = random.choice([fight["starter_id"], user_id])
    loser_id = fight["starter_id"] if winner_id == user_id else user_id
    winner_user = await users_collection.find_one({"user_id": winner_id})
    loser_user = await users_collection.find_one({"user_id": loser_id})
    loser_update = await users_collection.update_one({"user_id": loser_id, "luna_points": {"$gte": fight["amount"]}}, {"$inc": {"luna_points": -fight["amount"]}})
    if loser_update.modified_count > 0:
        await users_collection.update_one({"user_id": winner_id}, {"$inc": {"luna_points": fight["amount"]}})
        await fights_collection.update_one({"fight_id": fight_id}, {"$set": {"status": "finished", "winner_id": winner_id}})
        winner_mention = get_mention_html(winner_user.get("name"), winner_id)
        loser_mention = get_mention_html(loser_user.get("name"), loser_id)
        final_text = (f"|-نتیجه لونا فایت 🎀\n|--وینر 🎉 : {winner_mention} .✦ ݁˖\n|---لوزر 😖 : {loser_mention}\n-> انتقال **{fight['amount']} لونا پوینت** به {winner_mention} انجام شد . >⩊<.ᐟ")
        try: await cb.message.delete()
        except: pass
        await cb.message.answer(final_text, parse_mode="HTML")
    else:
        await fights_collection.update_one({"fight_id": fight_id}, {"$set": {"status": "finished"}})
        try: await cb.message.delete()
        except: pass
        await cb.message.answer("❌ فایت به دلیل خطای سیستمی لغو شد.")

@dp.message(F.text.lower() == "دزدی")
async def steal_from_user(message: types.Message):
    if message.chat.type == ChatType.PRIVATE: return await message.reply("❌ دزدی فقط توی گروه‌ها انجام میشه!")
    if not message.reply_to_message: return await message.reply("❌ روی پیام کسی که می‌خوای ازش دزدی کنی ریپلای کن!")
    thief_id = message.from_user.id
    victim_id = message.reply_to_message.from_user.id
    if thief_id == victim_id: return await message.reply("❌ نمیتونی از خودت دزدی کنی! 😅")
    thief = await users_collection.find_one({"user_id": thief_id})
    victim = await users_collection.find_one({"user_id": victim_id})
    if not thief: return await message.reply("❌ اول /start بزن.")
    if not victim: return await message.reply("❌ این کاربر توی ربات ثبت‌نام نکرده!")
    last_steal = thief.get("last_steal_time", 0)
    if time.time() - last_steal < 3600:
        remaining = int((3600 - (time.time() - last_steal)) // 60)
        return await message.reply(f"⏰ هنوز {remaining} دقیقه تا دزدی بعدی مونده!")
    steal_amount = random.randint(1, 20)
    victim_points = victim.get("luna_points", 0)
    if victim_points <= 0:
        await users_collection.update_one({"user_id": thief_id}, {"$set": {"last_steal_time": time.time()}})
        return await message.reply("❌ طرف هیچ پوینتی توی جیبش نداره که دزدی کنی! 😅")
    if victim_points < steal_amount: steal_amount = victim_points
    await users_collection.update_one({"user_id": victim_id}, {"$inc": {"luna_points": -steal_amount}})
    await users_collection.update_one({"user_id": thief_id}, {"$inc": {"luna_points": steal_amount}, "$set": {"last_steal_time": time.time()}})
    victim_mention = get_mention_html(victim.get("name"), victim_id)
    await message.reply(f"دزدی با موفقیت انجام شد😼 **{steal_amount}** لونا پوینت از {victim_mention} دزدیدیم🥷", parse_mode="HTML")

@dp.message(F.text.lower().startswith("انتقال "))
async def transfer_points(message: types.Message):
    if message.text.lower().startswith("انتقال خزانه"): return
    if message.chat.type == ChatType.PRIVATE: return await message.reply("❌ انتقال پوینت فقط توی گروه‌ها انجام میشه!")
    if not message.reply_to_message: return await message.reply("❌ روی پیام کسی که می‌خوای بهش پوینت بدی ریپلای کن!")
    try: amount = int(message.text.split()[1])
    except: return await message.reply("❌ فرمت اشتباه. مثال: `انتقال 100` (با ریپلای)")
    if amount <= 0: return await message.reply("❌ مقدار باید بیشتر از صفر باشه!")
    sender_id = message.from_user.id
    receiver_id = message.reply_to_message.from_user.id
    if sender_id == receiver_id: return await message.reply("❌ نمی‌تونی به خودت پوینت بدی! 😅")
    sender = await users_collection.find_one({"user_id": sender_id})
    receiver = await users_collection.find_one({"user_id": receiver_id})
    if not sender: return await message.reply("❌ اول /start بزن.")
    if not receiver: return await message.reply("❌ این کاربر توی ربات ثبت‌نام نکرده!")
    if sender.get("luna_points", 0) < amount: return await message.reply(f"❌ پوینت کافی نداری! موجودی: {sender.get('luna_points', 0)}")
    await users_collection.update_one({"user_id": sender_id}, {"$inc": {"luna_points": -amount}})
    await users_collection.update_one({"user_id": receiver_id}, {"$inc": {"luna_points": amount}})
    sender_mention = get_mention_html(sender.get("name"), sender_id)
    receiver_mention = get_mention_html(receiver.get("name"), receiver_id)
    await message.reply(f"💸 **انتقال انجام شد!**\n{sender_mention} **{amount}** لونا پوینت به {receiver_mention} داد! 🎀", parse_mode="HTML")

BANK_LEVELS = {1: {"cap": 50, "upgrade_cost": 25}, 2: {"cap": 100, "upgrade_cost": 50}, 3: {"cap": 200, "upgrade_cost": 100}, 4: {"cap": 400, "upgrade_cost": 200}, 5: {"cap": 5000, "upgrade_cost": 0}}
BANK_TAX = 0.05

def get_bank_cap(level): return BANK_LEVELS.get(level, BANK_LEVELS[1])["cap"]

@dp.callback_query(F.data.startswith("menu_bank_"))
async def menu_bank(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("اول /start بزن.", show_alert=True)
    level = user.get("bank_level", 1); balance = user.get("bank_balance", 0); cap = get_bank_cap(level)
    text = (f"🏦 **بانک لونا**\n\n📊 سطح بانک: **{level}**\n💳 موجودی: **{balance}** / **{cap}** لونا پوینت\n💰 مالیات: **{int(BANK_TAX * 100)}٪**\n\n")
    kb = []
    if balance > 0: kb.append([InlineKeyboardButton(text="💸 برداشت", callback_data=f"bank_withdraw_{owner_id}")])
    kb.append([InlineKeyboardButton(text="💰 واریز", callback_data=f"bank_deposit_{owner_id}")])
    if level < max(BANK_LEVELS.keys()):
        next_cost = BANK_LEVELS[level + 1]["upgrade_cost"]; next_cap = BANK_LEVELS[level + 1]["cap"]
        kb.append([InlineKeyboardButton(text=f"⬆️ ارتقا به سطح {level+1} ({next_cost} پوینت)", callback_data=f"bank_upgrade_{owner_id}")])
    kb.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")])
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="Markdown")

@dp.callback_query(F.data.startswith("bank_upgrade_"))
async def bank_upgrade(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id}); level = user.get("bank_level", 1)
    if level >= max(BANK_LEVELS.keys()): return await cb.answer("❌ بانک شما به حداکثر سطح رسیده!", show_alert=True)
    next_cost = BANK_LEVELS[level + 1]["upgrade_cost"]
    if user.get("luna_points", 0) < next_cost: return await cb.answer(f"❌ پوینت کافی نداری! نیاز: {next_cost}", show_alert=True)
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -next_cost, "bank_level": 1}})
    await cb.answer(f"✅ بانک به سطح {level + 1} ارتقا یافت!", show_alert=True)
    await menu_bank(cb)

@dp.callback_query(F.data.startswith("bank_deposit_"))
async def bank_deposit_menu(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    await cb.message.edit_text("💰 **واریز به بانک**\n\nدستور زیر رو بفرست:\n`واریز بانک [مبلغ]`\nمثال: `واریز بانک 100`\n\n" f"⚠️ توجه: **{int(BANK_TAX * 100)}٪ مالیات** از مبلغ واریزی کم میشه.", reply_markup=get_back_keyboard("menu_bank", owner_id))

@dp.callback_query(F.data.startswith("bank_withdraw_"))
async def bank_withdraw_menu(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    await cb.message.edit_text("💸 **برداشت از بانک**\n\nدستور زیر رو بفرست:\n`برداشت بانک [مبلغ]`\nمثال: `برداشت بانک 100`\n\n" f"⚠️ توجه: **{int(BANK_TAX * 100)}٪ مالیات** از مبلغ برداشتی کم میشه.", reply_markup=get_back_keyboard("menu_bank", owner_id))

@dp.message(F.text.lower().startswith("واریز بانک "))
async def bank_deposit(message: types.Message):
    try: amount = int(message.text.split()[2])
    except: return await message.reply("❌ فرمت اشتباه. مثال: `واریز بانک 100`")
    if amount <= 0: return await message.reply("❌ مقدار باید بیشتر از صفر باشه!")
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if not user: return await message.reply("❌ اول /start بزن.")
    level = user.get("bank_level", 1); cap = get_bank_cap(level); balance = user.get("bank_balance", 0)
    tax = int(amount * BANK_TAX); net_amount = amount - tax
    if balance + net_amount > cap: return await message.reply(f"❌ سقف بانک شما {cap} پوینته! نمی‌تونی بیشتر از این واریز کنی.\n(موجودی فعلی: {balance})")
    if user.get("luna_points", 0) < amount: return await message.reply(f"❌ پوینت کافی نداری! موجودی: {user.get('luna_points', 0)}")
    await users_collection.update_one({"user_id": message.from_user.id}, {"$inc": {"luna_points": -amount, "bank_balance": net_amount}})
    await message.reply(f"✅ **واریز موفق!**\n\n💰 مبلغ: {amount} پوینت\n💸 مالیات: {tax} پوینت ({int(BANK_TAX * 100)}٪)\n💳 واریز شده به بانک: **{net_amount}** پوینت\n🏦 موجودی بانک: **{balance + net_amount}** / {cap}")

@dp.message(F.text.lower().startswith("برداشت بانک "))
async def bank_withdraw(message: types.Message):
    try: amount = int(message.text.split()[2])
    except: return await message.reply("❌ فرمت اشتباه. مثال: `برداشت بانک 100`")
    if amount <= 0: return await message.reply("❌ مقدار باید بیشتر از صفر باشه!")
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if not user: return await message.reply("❌ اول /start بزن.")
    balance = user.get("bank_balance", 0)
    if balance < amount: return await message.reply(f"❌ موجودی بانک کافی نیست! موجودی: {balance}")
    tax = int(amount * BANK_TAX); net_amount = amount - tax
    await users_collection.update_one({"user_id": message.from_user.id}, {"$inc": {"luna_points": net_amount, "bank_balance": -amount}})
    await message.reply(f"✅ **برداشت موفق!**\n\n💰 مبلغ: {amount} پوینت\n💸 مالیات: {tax} پوینت ({int(BANK_TAX * 100)}٪)\n💳 به موجودی شما اضافه شد: **{net_amount}** پوینت\n🏦 موجودی بانک: **{balance - amount}**")

@dp.callback_query(F.data.startswith("menu_exchange_"))
async def menu_exchange(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("اول /start بزن.", show_alert=True)
    current_price = LUNA_COIN_PRICE; user_coins = user.get("luna_coin", 0); user_points = user.get("luna_points", 0)
    text = (f"💶 **لونا ارز (بیزینس)**\n\n📈 قیمت لحظه‌ای هر لونا کوین: **{current_price:.2f}** لونا پوینت\n🪙 موجودی لونا کوین شما: **{user_coins}**\n💰 موجودی لونا پوینت شما: **{user_points}**\n\n💡 **راهنما:**\n🔹 با خرید لونا کوین، می‌تونی بعداً با قیمت بالاتر بفروشی و سود کنی.\n🔹 قیمت هر ۲ ثانیه تغییر می‌کنه!\n🔹 هر ۱ لونا کوین = {current_price:.2f} لونا پوینت")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛒 خرید ۱ لونا کوین", callback_data=f"exchange_buy_1_{owner_id}"), InlineKeyboardButton(text="🛒 خرید ۱۰ لونا کوین", callback_data=f"exchange_buy_10_{owner_id}")],
        [InlineKeyboardButton(text="💸 فروش ۱ لونا کوین", callback_data=f"exchange_sell_1_{owner_id}"), InlineKeyboardButton(text="💸 فروش همه لونا کوین", callback_data=f"exchange_sell_all_{owner_id}")],
        [InlineKeyboardButton(text="🔄 بروزرسانی قیمت", callback_data=f"exchange_refresh_{owner_id}")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]
    ])
    try:
        await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")
    except Exception as e:
        if "message is not modified" in str(e): await cb.answer("قیمت هنوز تغییر نکرده! چند لحظه دیگه امتحان کن.")
        else: await cb.answer("خطا در بروزرسانی!")

@dp.callback_query(F.data.startswith("exchange_refresh_"))
async def exchange_refresh(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    await cb.answer("🔄 قیمت بروزرسانی شد!")
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return
    current_price = LUNA_COIN_PRICE; user_coins = user.get("luna_coin", 0); user_points = user.get("luna_points", 0)
    text = (f"💶 **لونا ارز (بیزینس)**\n\n📈 قیمت لحظه‌ای هر لونا کوین: **{current_price:.2f}** لونا پوینت\n🪙 موجودی لونا کوین شما: **{user_coins}**\n💰 موجودی لونا پوینت شما: **{user_points}**\n\n💡 **راهنما:**\n🔹 با خرید لونا کوین، می‌تونی بعداً با قیمت بالاتر بفروشی و سود کنی.\n🔹 قیمت هر ۲ ثانیه تغییر می‌کنه!\n🔹 هر ۱ لونا کوین = {current_price:.2f} لونا پوینت")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛒 خرید ۱ لونا کوین", callback_data=f"exchange_buy_1_{owner_id}"), InlineKeyboardButton(text="🛒 خرید ۱۰ لونا کوین", callback_data=f"exchange_buy_10_{owner_id}")],
        [InlineKeyboardButton(text="💸 فروش ۱ لونا کوین", callback_data=f"exchange_sell_1_{owner_id}"), InlineKeyboardButton(text="💸 فروش همه لونا کوین", callback_data=f"exchange_sell_all_{owner_id}")],
        [InlineKeyboardButton(text="🔄 بروزرسانی قیمت", callback_data=f"exchange_refresh_{owner_id}")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]
    ])
    try:
        await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")
    except Exception as e:
        if "message is not modified" in str(e):
            await cb.message.answer(text, reply_markup=kb, parse_mode="Markdown")
        else: pass

@dp.callback_query(F.data.startswith("exchange_buy_"))
async def exchange_buy(cb: types.CallbackQuery):
    parts = cb.data.split("_")
    amount = int(parts[-2])
    owner_id = int(parts[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("اول /start بزن.", show_alert=True)
    current_price = LUNA_COIN_PRICE; total_cost = int(current_price * amount)
    if user.get("luna_points", 0) < total_cost: return await cb.answer(f"❌ پوینت کافی نداری! نیاز: {total_cost} لونا پوینت", show_alert=True)
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -total_cost, "luna_coin": amount}})
    await cb.answer(f"✅ {amount} لونا کوین خریدی! ({total_cost} پوینت)", show_alert=True)
    await menu_exchange(cb)

@dp.callback_query(F.data.startswith("exchange_sell_"))
async def exchange_sell(cb: types.CallbackQuery):
    parts = cb.data.split("_")
    owner_id = int(parts[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("اول /start بزن.", show_alert=True)
    user_coins = user.get("luna_coin", 0); current_price = LUNA_COIN_PRICE
    if cb.data.startswith("exchange_sell_all"):
        if user_coins <= 0: return await cb.answer("❌ لونا کوین نداری!", show_alert=True)
        sell_amount = user_coins
    else:
        sell_amount = int(parts[-2])
        if user_coins < sell_amount: return await cb.answer(f"❌ لونا کوین کافی نداری! موجودی: {user_coins}", show_alert=True)
    earned = int(current_price * sell_amount)
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": earned, "luna_coin": -sell_amount}})
    await cb.answer(f"✅ {sell_amount} لونا کوین فروختی! ({earned} پوینت گرفتی)", show_alert=True)
    await menu_exchange(cb)

@dp.message(Command("run.py"))
async def cmd_run_py(message: types.Message):
    now = datetime.now()
    text = f"Active {now.strftime('%H:%M')} ، {now.strftime('%Y-%m-%d')} ✅️\npanel ? send /admin"
    await message.reply(text)

@dp.message(F.chat.type.in_(["group", "supergroup"]))
async def save_last_chat_id(message: types.Message):
    if message.from_user.is_bot: return
    await users_collection.update_one({"user_id": message.from_user.id}, {"$set": {"last_chat_id": message.chat.id}})

# --- اجرای ربات ---
async def main():
    logging.basicConfig(level=logging.INFO)
    await start_web_server()
    asyncio.create_task(update_market_price())
    asyncio.create_task(background_tasks())
    from clan.clan_handlers import router as clan_router
    dp.include_router(clan_router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
