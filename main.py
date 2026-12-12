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

class RegisterState(StatesGroup):
    waiting_for_name = State()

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

BAD_WORDS = ["فحش", "مادر", "کوس", "کیر", "جنده", "خارکسه", "حرومزاده", "بی ناموس", "سگ", "حرومی"]

# --- کیبوردها ---
def get_main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐱 مزرعه گربه‌ها", callback_data="menu_farm"), InlineKeyboardButton(text="⛏️ ماینر", callback_data="menu_miner")],
        [InlineKeyboardButton(text="💎 بازار مالی لونا", callback_data="menu_exchange"), InlineKeyboardButton(text="🛒 سوپرمارکت", callback_data="menu_shop")],
        [InlineKeyboardButton(text="🍪 کارخانه", callback_data="menu_factory"), InlineKeyboardButton(text="🎁 جعبه شانس", callback_data="menu_lootbox")],
        [InlineKeyboardButton(text="🏙️ شهر فمبوی‌ها", callback_data="menu_city"), InlineKeyboardButton(text="🐭 شکار موش", callback_data="menu_mouse")],
        [InlineKeyboardButton(text="🏆 لیدربرد", callback_data="menu_leaderboard"), InlineKeyboardButton(text="💼 کیف پول من", callback_data="menu_wallet")],
        [InlineKeyboardButton(text="➕ افزودن به گروه خودت", url="https://t.me/LunaFMbot?startgroup=true")]
    ])

def get_back_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت به منو", callback_data="menu_main")]])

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

async def update_market_price():
    global LUNA_COIN_PRICE
    while True:
        LUNA_COIN_PRICE = max(0.1, round(LUNA_COIN_PRICE + random.uniform(-0.01, 0.01), 2))
        await asyncio.sleep(2)

async def background_tasks():
    while True:
        current_time = time.time()
        # تولیدمثل
        for user in await users_collection.find({"male_cats": {"$gte": 1}, "female_cats": {"$gte": 1}}).to_list(None):
            if current_time - user.get("last_cat_birth", 0) >= 86400:
                kittens = random.randint(1, 3)
                await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"last_cat_birth": current_time}, "$inc": {"kittens": kittens}})
                try: await bot.send_message(user["user_id"], f"🐱 **خبر خوش!**\nگربه‌هات {kittens} تا بچه گربه به دنیا آوردن!")
                except: pass
        # بیماری
        for user in await users_collection.find({"kittens": {"$gt": 0}, "sick_kitten": False}).to_list(None):
            if random.random() < 0.05:
                await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"sick_kitten": True}})
                kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="پرداخت ۱۰ سکه D:", callback_data=f"heal_kitten_{user['user_id']}")],[InlineKeyboardButton(text="بزار بمیره:)", callback_data=f"kill_kitten_{user['user_id']}")]])
                try: await bot.send_message(user["user_id"], "🦠 **بچه گربه‌ت مریض شده!**\nهزینه دوای اون ۱۰ لونا پوینت هست.", reply_markup=kb)
                except: pass
        # شهر
        for user in await users_collection.find({"city_population": {"$gt": 0}}).to_list(None):
            if current_time - user.get("last_city_rent", 0) >= 86400:
                pop, houses = user.get("city_population", 0), user.get("city_houses", 0)
                if pop > houses:
                    deaths = pop - houses
                    await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"city_population": houses, "last_city_rent": current_time}})
                    try: await bot.send_message(user["user_id"], f"❄️🔥 **فاجعه!**\n{deaths} نفر به خاطر نداشتن خونه تلف شدن!")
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
            if current_time - user.get("last_factory_produce", 0) >= 86400:
                produced = 10 * user.get("factory_level", 1)
                await users_collection.update_one({"user_id": user["user_id"]}, {"$set": {"last_factory_produce": current_time}, "$inc": {"inventory.patch_patch": produced}})
                try: await bot.send_message(user["user_id"], f"🍪 **کارخانه {produced} بیسکوئیت تولید کرد!**")
                except: pass
        await asyncio.sleep(3600)

# --- بخش ادمین (مخفی و امن) ---
@dp.message(Command("admin"))
async def cmd_admin(message: types.Message):
    if message.from_user.id not in ADMINS: return # سکوت مطلق برای بقیه
    await message.reply("👑 **پنل مدیریت مخفی**\nاز دکمه‌های زیر استفاده کنید:", reply_markup=get_admin_keyboard())

@dp.callback_query(F.data == "admin_broadcast_help")
async def admin_broadcast_help(cb: types.CallbackQuery):
    if cb.from_user.id not in ADMINS: return
    await cb.message.edit_text("📢 **ارسال پیام همگانی:**\nبرای ارسال متن: `/send متن شما`\nبرای فوروارد پست: روی پست ریپلای کن و بنویس `/send`", parse_mode="Markdown")

@dp.callback_query(F.data == "admin_charge_help")
async def admin_charge_help(cb: types.CallbackQuery):
    if cb.from_user.id not in ADMINS: return
    await cb.message.edit_text("💰 **راهنمای شارژ:**\nبا آیدی: `شارژ پوینت 123456789 9999`\nبا ریپلای: `+ شارژ پوینت 9999`", parse_mode="Markdown")

@dp.callback_query(F.data == "admin_stats")
async def admin_stats(cb: types.CallbackQuery):
    if cb.from_user.id not in ADMINS: return
    total_users = await users_collection.count_documents({})
    blocked_users = await users_collection.count_documents({"is_blocked": True})
    pipeline = [{"$group": {"_id": None, "total_points": {"$sum": "$luna_points"}, "total_cats": {"$sum": "$cats"}}}]
    stats = await users_collection.aggregate(pipeline).to_list(1)
    total_points = stats[0].get("total_points", 0) if stats else 0
    total_cats = stats[0].get("total_cats", 0) if stats else 0
    
    text = (
        f"📊 **آمار کلی ربات**\n\n"
        f"👥 کل کاربران: **{total_users}**\n"
        f"🚫 بلاک شده‌ها: **{blocked_users}**\n"
        f"💰 مجموع پوینت‌ها: **{total_points:,}**\n"
        f"🐱 مجموع گربه‌ها: **{total_cats:,}**\n"
    )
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
            if message.reply_to_message:
                await bot.forward_message(chat_id=u["user_id"], from_chat_id=message.chat.id, message_id=message.reply_to_message.message_id)
            elif content:
                await bot.send_message(chat_id=u["user_id"], text=content)
            success += 1
            await asyncio.sleep(0.05)
        except: failed += 1
    await msg.edit_text(f"✅ **ارسال تمام شد!**\nموفق: {success}\nناموفق: {failed}")

# --- شارژ و کسر پوینت (فقط ادمین) ---
@dp.message(F.text.lower().startswith("شارژ پوینت ") | F.text.lower().startswith("+ شارژ پوینت "))
async def admin_add_points(message: types.Message):
    if message.from_user.id not in ADMINS: return # بقیه نمی‌تونن
    try:
        if message.reply_to_message:
            target_uid = message.reply_to_message.from_user.id
            amount = int(message.text.split()[-1])
        else:
            parts = message.text.split()
            target_uid = int(parts[2])
            amount = int(parts[3])
            
        await users_collection.update_one({"user_id": target_uid}, {"$inc": {"luna_points": amount}})
        await message.reply(f"✅ {amount} لونا پوینت به کاربر {target_uid} اضافه شد.")
    except:
        await message.reply("❌ فرمت اشتباه است.")

@dp.message(F.text.lower().startswith("کسر پوینت ") | F.text.lower().startswith("- کسر پوینت "))
async def admin_remove_points(message: types.Message):
    if message.from_user.id not in ADMINS: return
    try:
        if message.reply_to_message:
            target_uid = message.reply_to_message.from_user.id
            amount = int(message.text.split()[-1])
        else:
            parts = message.text.split()
            target_uid = int(parts[2])
            amount = int(parts[3])
            
        await users_collection.update_one({"user_id": target_uid}, {"$inc": {"luna_points": -amount}})
        await message.reply(f"✅ {amount} لونا پوینت از کاربر {target_uid} کسر شد.")
    except:
        await message.reply("❌ فرمت اشتباه است.")

# --- شروع و بقیه بخش‌ها ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if not await is_member(user_id): return await message.reply("لطفاً اول در کانال ما عضو شوید:", reply_markup=get_join_keyboard())

    if message.chat.type == ChatType.PRIVATE:
        await message.reply("درود ! من لونام 😶\nمن یه فمبویم 👈👉", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ افزودن به گروه", url="https://t.me/LunaFMbot?startgroup=true")]]))
    else:
        await message.reply("من لونام :) یه فمبوی بازیگوش👈👉 !\nکافیه از /help استفاده کنی !")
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
        return await message.reply("❌ این اسم مناسب نیست!")
    if await users_collection.find_one({"user_id": message.from_user.id}):
        await state.clear(); return await message.reply("ثبت‌نام کردی!")
    await users_collection.insert_one({
        "user_id": message.from_user.id, "name": user_name, "luna_points": 0, "luna_xp": 0, "luna_level": 1, 
        "luna_age": 2, "luna_hunger": 100, "last_luna_call": 0, "last_hunger_update": time.time(),
        "inventory": {"milk": 0, "strawberry": 0, "cake": 0, "patch_patch": 0}, 
        "cats": 0, "male_cats": 0, "female_cats": 0, "last_cat_birth": 0, "kittens": 0, "sick_kitten": False, 
        "miner_level": 0, "luna_coin": 0, "is_blocked": False, "last_mouse_time": 0, "mouse_correct": [], 
        "achievements": [], "city_population": 0, "city_houses": 0, "last_city_rent": time.time(), 
        "city_10_bonus": False, "factory_level": 0, "last_factory_produce": 0
    })
    await message.reply(f"وقتی گفت بگو یعنی الان اسمم **{user_name}** شده؟؟؟ چه باحاله🤗", reply_markup=get_main_keyboard())
    await state.clear()

# --- بقیه بخش‌ها (منوها، لونا، شهر، کارخانه و...) دقیقاً مثل قبل ---
# (کدهای قبلی که در پیام‌های قبل فرستادم رو اینجا قرار بده، این بخش تغییر نکرده)

async def main():
    logging.basicConfig(level=logging.INFO)
    await start_web_server()
    asyncio.create_task(update_market_price())
    asyncio.create_task(background_tasks())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
