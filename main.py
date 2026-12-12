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

LUNA_COIN_PRICE = 5.0

bot = Bot(token=TOKEN)
dp = Dispatcher()

# --- اتصال به دیتابیس ---
cluster = AsyncIOMotorClient(MONGO_URI)
db = cluster["LunaGame"]
users_collection = db["users"]

# --- وضعیت‌ها ---
class RegisterState(StatesGroup):
    waiting_for_name = State()

# --- وب‌سرور ---
async def handle(request):
    return web.Response(text="Luna Bot is Alive!")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()

# --- چک عضویت ---
async def is_member(user_id):
    try:
        member = await bot.get_chat_member(chat_id=SPONSOR_CHANNEL, user_id=user_id)
        return member.status in ["member", "administrator", "creator"]
    except:
        return False

# --- نمودار XP ---
def get_xp_bar(xp):
    filled = min(4, xp // 5)
    empty = 4 - filled
    return "●" * filled + "○" * empty

# --- کیبوردها ---
def get_main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🐱 مزرعه گربه‌ها", callback_data="menu_farm"), InlineKeyboardButton(text="⛏️ ماینر", callback_data="menu_miner")],
        [InlineKeyboardButton(text="💎 بازار مالی لونا", callback_data="menu_exchange")],
        [InlineKeyboardButton(text="🛒 سوپرمارکت", callback_data="menu_shop")],
        [InlineKeyboardButton(text="🐭 شکار موش", callback_data="menu_mouse")],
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

# --- محاسبه XP و گشنگی ---
async def process_user_stats(user_id):
    user = await users_collection.find_one({"user_id": user_id})
    if not user: return
    
    current_time = time.time()
    last_hunger = user.get("last_hunger_update", current_time)
    minutes_passed = int((current_time - last_hunger) / 60)
    
    if minutes_passed > 0:
        new_hunger = max(0, user.get("luna_hunger", 100) - minutes_passed)
        await users_collection.update_one({"user_id": user_id}, {"$set": {"luna_hunger": new_hunger, "last_hunger_update": current_time}})

async def add_xp_and_check_level(user_id, xp_amount):
    user = await users_collection.find_one({"user_id": user_id})
    if not user: return
    new_xp = user["luna_xp"] + xp_amount
    new_level = new_xp // 10
    new_age = 2 + (new_level // 2)
    if new_age >= 90:
        new_age, new_level = 90, 180
    await users_collection.update_one({"user_id": user_id}, {"$set": {"luna_xp": new_xp, "luna_level": new_level, "luna_age": new_age}})

# --- قیمت لحظه‌ای بازار ---
async def update_market_price():
    global LUNA_COIN_PRICE
    while True:
        change = random.uniform(-0.01, 0.01)
        LUNA_COIN_PRICE = max(0.1, round(LUNA_COIN_PRICE + change, 2))
        await asyncio.sleep(2)

# --- دستور /start ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if not await is_member(user_id):
        return await message.reply("برای استفاده از ربات لطفاً اول در کانال ما عضو شوید:", reply_markup=get_join_keyboard())

    if message.chat.type == ChatType.PRIVATE:
        await message.reply("درود ! من لونام 😶\nمن یه فمبویم 👈👉\nاگه میخوای منو بشناسی منو باید بیاری تو گروهتون !\nآیدی من یعنی @LunaFMbot رو بده بهش و بگو منو عضو کنه^^\nاگه خودت مالکی کافیه بزنی رو دکمه زیر 👇", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ افزودن به گروه", url="https://t.me/LunaFMbot?startgroup=true")]]))
    else:
        await message.reply("من لونام :) یه فمبوی بازیگوش👈👉 !\nاگه میخوای باهام ارتباط بگیری باید بلد باشی چطوری باهام رفتار کنی^^ و اگر نه باهات دوست نمیشم😶\nکافیه از /help استفاده کنی !")
        user = await users_collection.find_one({"user_id": user_id})
        if not user:
            await message.reply("س-سلام :) فکر کنم تو قراره صاحاب من باشی^^ اسم منو چی میزاری؟😶")
            await state.set_state(RegisterState.waiting_for_name)
        else:
            await message.reply(f"خوش برگشتی {user['name']}! 🐱", reply_markup=get_main_keyboard())

@dp.callback_query(F.data == "check_join")
async def check_join_callback(callback: types.CallbackQuery):
    if await is_member(callback.from_user.id): await callback.message.edit_text("✅ عضو شدی! حالا /start رو بزن.")
    else: await callback.answer("❌ هنوز عضو نشدی!", show_alert=True)

# --- دریافت اسم ---
@dp.message(RegisterState.waiting_for_name, F.text)
async def process_name(message: types.Message, state: FSMContext):
    if message.chat.type == ChatType.PRIVATE: return
    if message.text.startswith('/'): return await message.reply("لطفاً اسمت رو بدون اسلش (/) بفرست! 😅")
    user_name = message.text.strip()
    user_id = message.from_user.id
    if await users_collection.find_one({"user_id": user_id}):
        await state.clear()
        return await message.reply("شما قبلاً ثبت‌نام کردی! 🐱")
    await users_collection.insert_one({
        "user_id": user_id, "name": user_name, "luna_points": 0, "luna_xp": 0, "luna_level": 1, 
        "luna_age": 2, "luna_hunger": 100, "last_luna_call": 0, "last_hunger_update": time.time(),
        "inventory": {"milk": 0, "strawberry": 0, "cake": 0, "cat_food": 0},
        "cats": 0, "miner_level": 0, "luna_coin": 0, "is_blocked": False,
        "last_mouse_time": 0, "mouse_correct": []
    })
    await message.reply(f"وقتی گفت بگو یعنی الان اسمم **{user_name}** شده؟؟؟ چه باحاله🤗\nمن الان ۲ سالمه D: اگه می‌خوای باهم ارتباط بگیری از /help استفاده کن", reply_markup=get_main_keyboard())
    await state.clear()

# --- راهنما و پنل ---
HELP_TEXT = "🌙 **درود! من لونام، راهنمای تو توی این بازی!** 🐱\n\n**1️⃣ صدا زدن من:** منو صدا بزن تا بهت لونا پوینت بدم! (هر ۲ دقیقه)\n**2️⃣ مزرعه گربه‌ها:** گربه بخر!\n**3️⃣ ماینر:** ماینر بخر!\n**4️⃣ بازار مالی:** **لونا ارز** بخر و بفروش!\n**5️⃣ سوپرمارکت:** برای من و گربه‌ها غذا بخر!\n**6️⃣ شکار موش:** موش رو پیدا کن! (هر ۵ دقیقه)\n**7️⃣ کیف پول:** وضعیت خودت رو ببین!\n**8️⃣ لیدربرد:** با بقیه رقابت کن!\n\n✨ **حالا برو صدام کن، منتظرتم!** 🌙🐱"

@dp.message(Command("help"))
async def cmd_help(message: types.Message): await message.reply(HELP_TEXT, parse_mode="Markdown", reply_markup=get_main_keyboard())

@dp.message(F.text.lower().in_(["راهنما", "پنل", "مای مونا", "مای لونا"]))
async def cmd_rahnama_panel(message: types.Message): 
    await message.reply(HELP_TEXT, parse_mode="Markdown", reply_markup=get_main_keyboard())

# --- مدیریت دکمه‌ها ---
@dp.callback_query(F.data.startswith("menu_") | F.data.startswith("ex_") | F.data == "ignore")
async def menu_callbacks(callback: types.CallbackQuery):
    action = callback.data
    user_id = callback.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    
    if not user and action != "ignore":
        return await callback.answer("لطفاً اول /start رو بزن.", show_alert=True)

    if action == "ignore": return await callback.answer()

    elif action == "menu_main":
        await callback.message.edit_text("منوی اصلی لونا:", reply_markup=get_main_keyboard())
        
    elif action == "menu_farm":
        await callback.message.edit_text(f"🐱 **مزرعه گربه‌ها**\nتعداد گربه‌ها: {user.get('cats', 0)}\nشیر موجود: {user.get('inventory', {}).get('milk', 0)}", 
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🐈 خرید گربه (۱۰۰ پوینت)", callback_data="farm_buy_cat")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]]), parse_mode="Markdown")

    elif action == "menu_miner":
        m_lvl = user.get("miner_level", 0)
        text = "⛏️ **ماینر**\nشما هنوز ماینر ندارید!\nقیمت خرید: ۱۰۰ لونا پوینت" if m_lvl == 0 else f"⛏️ **ماینر**\nلول ماینر: {m_lvl}"
        await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="خرید/ارتقا ماینر", callback_data="miner_buy")],[InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]]), parse_mode="Markdown")

    elif action == "menu_shop":
        text = "🛒 **سوپرمارکت**\nاینجا می‌تونی برای خودت و گربه‌هات غذا بخری!"
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🍓 توت‌فرنگی (۳ پوینت)", callback_data="shop_strawberry"), InlineKeyboardButton(text="🍰 کیک (۵ پوینت)", callback_data="shop_cake")],
            [InlineKeyboardButton(text="🥛 شیر برای گربه (۱ پوینت)", callback_data="shop_milk")],
            [InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]
        ])
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

    # --- بخش شکار موش ---
    elif action == "menu_mouse":
        current_time = time.time()
        last_mouse = user.get("last_mouse_time", 0)
        
        if current_time - last_mouse < 300:
            remaining = int(300 - (current_time - last_mouse))
            minutes = remaining // 60
            seconds = remaining % 60
            return await callback.answer(f"موش‌ها خسته شدن! {minutes} دقیقه و {seconds} ثانیه دیگه بیا 🐭😴", show_alert=True)

        # انتخاب ۲ سوراخ تصادفی برای موش
        mouse_holes = random.sample([1, 2, 3, 4, 5, 6], 2)
        await users_collection.update_one({"user_id": user_id}, {"$set": {"mouse_correct": mouse_holes, "last_mouse_time": current_time}})

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="1️⃣", callback_data="mouse_1"), InlineKeyboardButton(text="2️⃣", callback_data="mouse_2"), InlineKeyboardButton(text="3️⃣", callback_data="mouse_3")],
            [InlineKeyboardButton(text="4️⃣", callback_data="mouse_4"), InlineKeyboardButton(text="5️⃣", callback_data="mouse_5"), InlineKeyboardButton(text="6️⃣", callback_data="mouse_6")],
            [InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]
        ])
        await callback.message.edit_text("🐭 **شکار موش**\nموش بین ۶ سوراخ قایم شده، کدوم رو انتخاب می‌کنی؟", reply_markup=kb, parse_mode="Markdown")

    elif action.startswith("mouse_"):
        hole = int(action.split("_")[1])
        correct_holes = user.get("mouse_correct", [])
        
        if not correct_holes:
            return await callback.answer("این بازی تموم شده! دوباره شروع کن.", show_alert=True)
            
        # پاک کردن وضعیت بازی
        await users_collection.update_one({"user_id": user_id}, {"$set": {"mouse_correct": []}})
        
        if hole in correct_holes:
            earned = random.randint(1, 10)
            await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": earned}})
            await callback.message.edit_text(f"🎯 ایول! موش رو گرفتی!\n✨ **{earned} لونا پوینت** جایزه گرفتی.", reply_markup=get_back_keyboard())
        else:
            await callback.message.edit_text(f"❌ موش فرار کرد! توی سوراخ {correct_holes[0]} و {correct_holes[1]} بود.", reply_markup=get_back_keyboard())

    elif action == "menu_exchange":
        await callback.message.edit_text(
            f"💎 **بازار مالی لونا**\n💰 لونا پوینت شما: {user.get('luna_points', 0)}\n🪙 لونا ارز شما: {user.get('luna_coin', 0)}\n📈 قیمت لحظه‌ای: {LUNA_COIN_PRICE} پوینت\n\nمی‌خوای چیکار کنی؟",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🟢 خرید لونا ارز", callback_data="ex_buy_0")],
                [InlineKeyboardButton(text="🔴 فروش لونا ارز", callback_data="ex_sell_0")],
                [InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]
            ]), parse_mode="Markdown")

    elif action.startswith("ex_buy_") or action.startswith("ex_sell_"):
        parts = action.split("_")
        mode = parts[1]
        amount = int(parts[2])
        price = round(amount * LUNA_COIN_PRICE, 2)
        mode_name = "خرید" if mode == "buy" else "فروش"
        
        await callback.message.edit_text(
            f"💎 **تنظیم مقدار {mode_name}**\n\n📊 مقدار انتخابی: **{amount}** لونا ارز\n💰 قیمت کل: **{price}** لونا پوینت\n📈 قیمت لحظه‌ای: {LUNA_COIN_PRICE}\n\nبرای تغییر مقدار از دکمه‌های زیر استفاده کن:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="زیاد <", callback_data=f"ex_{mode}_{amount + 5}"), InlineKeyboardButton(text=f" {amount} ", callback_data="ignore"), InlineKeyboardButton(text="> کم", callback_data=f"ex_{mode}_{max(0, amount - 5)}")],
                [InlineKeyboardButton(text="✅ ثبت", callback_data=f"ex_submit_{mode}_{amount}")],
                [InlineKeyboardButton(text="🔙 انصراف", callback_data="menu_exchange")]
            ]), parse_mode="Markdown")

    elif action.startswith("ex_submit_"):
        parts = action.split("_")
        mode = parts[2]
        amount = int(parts[3])
        if amount == 0: return await callback.answer("❌ مقدار نمی‌تونه صفر باشه!", show_alert=True)
        price = round(amount * LUNA_COIN_PRICE, 2)
        
        if mode == "buy":
            if user.get("luna_points", 0) >= price:
                await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": -price, "luna_coin": amount}})
                await callback.answer("✅ خرید انجام شد!", show_alert=True)
                await callback.message.edit_text("💎 معامله با موفقیت ثبت شد!", reply_markup=get_back_keyboard())
            else: await callback.answer("❌ لونا پوینت کافی نداری!", show_alert=True)
        else:
            if user.get("luna_coin", 0) >= amount:
                await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": price, "luna_coin": -amount}})
                await callback.answer("✅ فروش انجام شد!", show_alert=True)
                await callback.message.edit_text("💎 معامله با موفقیت ثبت شد!", reply_markup=get_back_keyboard())
            else: await callback.answer("❌ لونا ارز کافی نداری!", show_alert=True)

    elif action == "menu_leaderboard":
        top_users = await users_collection.find().sort("luna_points", -1).limit(10).to_list(10)
        text = "🏆 **لیدربرد کامیونیتی لونا**\n\n"
        for idx, u in enumerate(top_users):
            tag = "👑 (ریش سفید)" if u.get("luna_age", 2) >= 90 else ""
            text += f"{idx+1}. {u.get('name', 'ناشناس')} - {u.get('luna_points', 0)} پوینت {tag}\n"
        await callback.message.edit_text(text, reply_markup=get_back_keyboard(), parse_mode="Markdown")

    elif action == "menu_wallet":
        xp_bar = get_xp_bar(user['luna_xp'])
        panel_text = (
            f"👤 **کیف پول و پروفایل**\n📛 اسم لونا: **{user.get('name')}**\n📈 لول: **{user.get('luna_level')}** {xp_bar}\n"
            f"🎂 سن لونا: **{user.get('luna_age')} سال**\n💰 لونا پوینت: **{user.get('luna_points')}**\n🪙 لونا ارز: **{user.get('luna_coin', 0)}**\n"
            f"🍼 گشنگی: **{user.get('luna_hunger')}٪**\n\n🐱 تعداد گربه‌ها: {user.get('cats', 0)}\n⛏️ لول ماینر: {user.get('miner_level', 0)}"
        )
        await callback.message.edit_text(panel_text, parse_mode="Markdown", reply_markup=get_back_keyboard())

# --- خرید از سوپرمارکت ---
@dp.callback_query(F.data.startswith("shop_"))
async def shop_callbacks(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    item = callback.data.split("_")[1]
    user = await users_collection.find_one({"user_id": user_id})
    
    prices = {"strawberry": 3, "cake": 5, "milk": 1}
    if user.get("luna_points", 0) >= prices[item]:
        await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": -prices[item], f"inventory.{item}": 1}})
        await callback.answer(f"✅ {item} خریداری شد!", show_alert=True)
        await menu_callbacks(callback) # ویرایش صفحه
    else:
        await callback.answer("❌ پوینت کافی نداری!", show_alert=True)

# --- دکمه‌های خرید ---
@dp.callback_query(F.data == "farm_buy_cat")
async def farm_buy_cat(callback: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": callback.from_user.id})
    if user.get("luna_points", 0) >= 100:
        await users_collection.update_one({"user_id": callback.from_user.id}, {"$inc": {"luna_points": -100, "cats": 1}})
        await callback.answer("✅ گربه خریداری شد!", show_alert=True)
        await menu_callbacks(callback)
    else: await callback.answer("❌ پوینت کافی نداری!", show_alert=True)

@dp.callback_query(F.data == "miner_buy")
async def miner_buy(callback: types.CallbackQuery):
    user = await users_collection.find_one({"user_id": callback.from_user.id})
    if user.get("luna_points", 0) >= 100:
        await users_collection.update_one({"user_id": callback.from_user.id}, {"$inc": {"luna_points": -100, "miner_level": 1}})
        await callback.answer("✅ ماینر خریداری/ارتقا یافت!", show_alert=True)
        await menu_callbacks(callback)
    else: await callback.answer("❌ پوینت کافی نداری!", show_alert=True)

# --- پاسخ به لونا (با سیستم گشنگی) ---
async def luna_response(message: types.Message):
    user_id = message.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    
    if user and user.get("is_blocked"): return await message.reply("⛔ دسترسی شما بسته شده.")
    if not await is_member(user_id): return await message.reply("لطفاً اول در کانال @Magic_playlist عضو شوید.", reply_markup=get_join_keyboard())
    if not user: return await message.reply("برو /start رو بزن تا باهام آشنا بشی 🐱")
    
    await process_user_stats(user_id)
    user = await users_collection.find_one({"user_id": user_id})
    
    current_time = time.time()
    if current_time - user.get("last_luna_call", 0) < 120:
        remaining = int(120 - (current_time - user.get("last_luna_call", 0)))
        return await message.reply(f"هنوز خسته‌ام، {remaining} ثانیه دیگه صبر کن! 😴")

    earned_points = random.randint(1, 5)
    await users_collection.update_one({"user_id": user_id}, {"$set": {"last_luna_call": current_time}, "$inc": {"luna_points": earned_points}})
    await add_xp_and_check_level(user_id, 2)
    
    hunger_warning = ""
    if user.get("luna_hunger", 100) < 50:
        hunger_warning = f"\n\n⚠️ **من خیلی گشنمه! گشنگی‌ام {user['luna_hunger']}٪ هست، یه چیزی بخر!** 🥺"

    gallery = [
        {"photo": "https://i.postimg.cc/jd6CJ7XP/In-Shot-20261212-034926121.jpg", "caption": f"H-Hey Hi ! چطوری🥺\nلونا پوینت میخوای ؟ بفرما **{earned_points} لونا پوینت** :){hunger_warning}"},
        {"photo": "https://i.postimg.cc/sXwR55X7/In-Shot-20261212-042157285.jpg", "caption": f"𝖣𝗈ᑲɑ𝗋౿ 𝖫υ𐓣ɑρ𝗈ꪱᜒ𐓣𝗍 ოꪱᜒƙ𝗁ɑɣ:)?? **{earned_points} لونا پوینت** ִ ࣪𖤐.ᐟ{hunger_warning}"},
        {"photo": "https://i.postimg.cc/7L14YFyf/In-Shot-20261212-042237185.jpg", "caption": f"Hꪱׁׅ  ꩇׁׅ݊ᨮ꫶ׁׅ֮ ɑׁׅ֮ꪀׁׅᧁׁꫀׁׅܻᥣׁׅ֪  𝜗𝜚⋆₊˚ \n**{earned_points} لونا پوینت** ⋆˚꩜｡{hunger_warning}"},
        {"photo": "https://i.postimg.cc/QMZsDXwW/In-Shot-20261212-042301689.jpg", "caption": f"انقدر صدام نکن بیترادب😿 ولی میبخشمت👈👉 **{earned_points} لونا پوینت**{hunger_warning}"}
    ]
    chosen = random.choice(gallery)
    
    if random.random() < 0.45:
        try: await message.reply_photo(photo=chosen["photo"], caption=chosen["caption"], parse_mode="Markdown")
        except: await message.reply(chosen["caption"], parse_mode="Markdown")
    else:
        await message.reply(chosen["caption"], parse_mode="Markdown")

@dp.message(Command("luna", "لونا"))
async def on_luna_command(message: types.Message): await luna_response(message)

@dp.message(F.text.lower().contains("لونا") | F.text.lower().contains("luna"))
async def on_luna_called(message: types.Message): await luna_response(message)

# --- دستورات ادمین ---
@dp.message(F.text.startswith("rem #"))
async def admin_remove_user(message: types.Message):
    if message.from_user.id not in ADMINS: return
    try:
        target_uid = int(message.text.split("#")[1].strip())
        await users_collection.update_one({"user_id": target_uid}, {"$set": {"is_blocked": True}})
        await message.reply(f"✅ کاربر {target_uid} بلاک شد.")
    except: await message.reply("❌ فرمت اشتباه. مثال: `rem #123456`")

@dp.message(F.text.startswith("افزودن #"))
async def admin_add_points(message: types.Message):
    if message.from_user.id not in ADMINS: return
    try:
        parts = message.text.split()
        target_uid = int(parts[1].replace("#", ""))
        amount = int(parts[2])
        await users_collection.update_one({"user_id": target_uid}, {"$inc": {"luna_points": amount}})
        await message.reply(f"✅ {amount} لونا پوینت اضافه شد.")
    except: await message.reply("❌ فرمت اشتباه. مثال: `افزودن #123456 500`")

@dp.message(F.text.startswith("برداشت #"))
async def admin_remove_points(message: types.Message):
    if message.from_user.id not in ADMINS: return
    try:
        parts = message.text.split()
        target_uid = int(parts[1].replace("#", ""))
        amount = int(parts[2])
        user = await users_collection.find_one({"user_id": target_uid})
        if user and user["luna_points"] >= amount:
            await users_collection.update_one({"user_id": target_uid}, {"$inc": {"luna_points": -amount}})
            await message.reply(f"✅ {amount} لونا پوینت کم شد.")
        else: await message.reply("❌ کاربر موجودی کافی ندارد!")
    except: await message.reply("❌ فرمت اشتباه. مثال: `برداشت #123456 500`")

# --- اجرای ربات ---
async def main():
    logging.basicConfig(level=logging.INFO)
    await start_web_server()
    asyncio.create_task(update_market_price())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
