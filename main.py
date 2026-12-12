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
LUNA_COIN_PRICE = 5 # قیمت پایه هر لونا ارز به لونا پوینت

bot = Bot(token=TOKEN)
dp = Dispatcher()

# --- اتصال به دیتابیس MongoDB ---
cluster = AsyncIOMotorClient(MONGO_URI)
db = cluster["LunaGame"]
users_collection = db["users"]

# --- وضعیت‌های ربات ---
class RegisterState(StatesGroup):
    waiting_for_name = State()

# --- وب‌سرور برای Render ---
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

# --- چک کردن عضویت ---
async def is_member(user_id):
    try:
        member = await bot.get_chat_member(chat_id=SPONSOR_CHANNEL, user_id=user_id)
        return member.status in ["member", "administrator", "creator"]
    except:
        return False

# --- کیبوردها ---
def get_main_keyboard():
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🐱 مزرعه گربه‌ها", callback_data="menu_farm"),
            InlineKeyboardButton(text="⛏️ ماینر", callback_data="menu_miner")
        ],
        [
            InlineKeyboardButton(text="💎 بازار مالی لونا", callback_data="menu_exchange")
        ],
        [
            InlineKeyboardButton(text="🏆 لیدربرد", callback_data="menu_leaderboard"),
            InlineKeyboardButton(text="💼 کیف پول من", callback_data="menu_wallet")
        ],
        [
            InlineKeyboardButton(text="➕ افزودن به گروه خودت", url="https://t.me/LunaFMbot?startgroup=true")
        ]
    ])
    return kb

def get_back_keyboard(callback_data="menu_main"):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data=callback_data)]
    ])
    return kb

# --- محاسبه XP و لول ---
async def add_xp_and_check_level(user_id, xp_amount):
    user = await users_collection.find_one({"user_id": user_id})
    if not user: return
    
    new_xp = user["luna_xp"] + xp_amount
    new_level = new_xp // 10
    new_age = 2 + (new_level // 2)
    
    is_max = new_age >= 90
    if is_max:
        new_age = 90
        new_level = 180
    
    await users_collection.update_one(
        {"user_id": user_id},
        {"$set": {"luna_xp": new_xp, "luna_level": new_level, "luna_age": new_age}}
    )

# --- دستور /start ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    
    if not await is_member(user_id):
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 عضویت در کانال", url="https://t.me/Magic_playlist")],
            [InlineKeyboardButton(text="✅ عضو شدم", callback_data="check_join")]
        ])
        return await message.reply("برای استفاده از ربات لطفاً اول در کانال ما عضو شوید:", reply_markup=kb)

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
        await message.reply(private_welcome, reply_markup=kb)
    else:
        group_welcome = (
            "من لونام :) یه فمبوی بازیگوش👈👉 !\n"
            "اگه میخوای باهام ارتباط بگیری باید بلد باشی چطوری باهام رفتار کنی^^ "
            "و اگر نه باهات دوست نمیشم😶\n"
            "کافیه از /help استفاده کنی !"
        )
        await message.reply(group_welcome)
        
        user = await users_collection.find_one({"user_id": user_id})
        if not user:
            await message.reply("س-سلام :) فکر کنم تو قراره صاحاب من باشی^^ اسم منو چی میزاری؟😶")
            await state.set_state(RegisterState.waiting_for_name)
        else:
            await message.reply(f"خوش برگشتی {user['name']}! 🐱", reply_markup=get_main_keyboard())

@dp.callback_query(F.data == "check_join")
async def check_join_callback(callback: types.CallbackQuery):
    if await is_member(callback.from_user.id):
        await callback.message.edit_text("✅ عضو شدی! حالا /start رو بزن.")
    else:
        await callback.answer("❌ هنوز عضو نشدی!", show_alert=True)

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

    new_user = {
        "user_id": user_id, "name": user_name, "luna_points": 0, "luna_xp": 0,
        "luna_level": 1, "luna_age": 2, "luna_hunger": 100, "last_luna_call": 0,
        "inventory": {"milk": 0, "strawberry": 0, "cake": 0},
        "cats": 0, "miner_level": 0, "luna_coin": 0, "is_blocked": False
    }
    await users_collection.insert_one(new_user)
    
    await message.reply(
        f"وقتی گفت بگو یعنی الان اسمم **{user_name}** شده؟؟؟ چه باحاله🤗\n"
        "من الان ۲ سالمه D: اگه می‌خوای باهم ارتباط بگیری از /help استفاده کن",
        reply_markup=get_main_keyboard()
    )
    await state.clear()

# --- متن راهنما (Help) ---
HELP_TEXT = """
🌙 **درود! من لونام، راهنمای تو توی این بازی!** 🐱

**1️⃣ صدا زدن من:** منو صدا بزن تا بهت لونا پوینت بدم! (هر ۲ دقیقه)
**2️⃣ مزرعه گربه‌ها:** گربه بخر و بهشون شیر بده تا تولیدمثل کنن!
**3️⃣ ماینر:** ماینر بخر تا برات پوینت دربیاره!
**4️⃣ بازار مالی:** **لونا ارز** بخر و بفروش!
**5️⃣ کیف پول:** وضعیت خودت رو ببین!
**6️⃣ لیدربرد:** با بقیه رقابت کن!

✨ **حالا برو صدام کن، منتظرتم!** 🌙🐱
"""

# --- دستورات help و راهنما و پنل ---
@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    if not await is_member(message.from_user.id):
        return await message.reply("لطفاً اول در کانال @Magic_playlist عضو شوید.")
    await message.reply(HELP_TEXT, parse_mode="Markdown", reply_markup=get_main_keyboard())

@dp.message(F.text.lower() == "راهنما")
async def cmd_rahnama(message: types.Message):
    if not await is_member(message.from_user.id):
        return await message.reply("لطفاً اول در کانال @Magic_playlist عضو شوید.")
    await message.reply(HELP_TEXT, parse_mode="Markdown", reply_markup=get_main_keyboard())

@dp.message(F.text.lower() == "پنل")
async def cmd_panel(message: types.Message):
    user = await users_collection.find_one({"user_id": message.from_user.id})
    if not user:
        return await message.reply("لطفاً اول /start رو بزن.")
    
    panel_text = (
        f"👤 **پنل کاربری شما**\n"
        f"📛 اسم لونا: **{user['name']}**\n"
        f"📈 لول: **{user['luna_level']}** (XP: {user['luna_xp']})\n"
        f"🎂 سن لونا: **{user['luna_age']} سال**\n"
        f"💰 لونا پوینت: **{user['luna_points']}**\n"
        f"🪙 لونا ارز: **{user.get('luna_coin', 0)}**\n"
        f"🍼 گشنگی: **{user['luna_hunger']}٪**\n\n"
        f"🐱 تعداد گربه‌ها: {user.get('cats', 0)}\n"
        f"⛏️ لول ماینر: {user.get('miner_level', 0)}"
    )
    await message.reply(panel_text, parse_mode="Markdown", reply_markup=get_main_keyboard())

# --- مدیریت دکمه‌های شیشه‌ای ---
@dp.callback_query(F.data.startswith("menu_") | F.data.startswith("ex_"))
async def menu_callbacks(callback: types.CallbackQuery):
    action = callback.data.split("_")[1] if callback.data.startswith("menu_") else callback.data
    user_id = callback.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    
    if not user: return await callback.answer("لطفاً اول /start رو بزن.", show_alert=True)

    if action == "main":
        await callback.message.edit_text("منوی اصلی لونا:", reply_markup=get_main_keyboard())
        
    elif action == "farm":
        cats = user.get("cats", 0)
        milk = user.get("inventory", {}).get("milk", 0)
        text = f"🐱 **مزرعه گربه‌ها**\nتعداد گربه‌ها: {cats}\nشیر موجود: {milk}\n\nهر گربه برای بزرگ شدن به شیر نیاز داره."
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🐈 خرید گربه (۱۰۰ پوینت)", callback_data="farm_buy_cat")],
            [InlineKeyboardButton(text="🥛 خرید شیر (۱۰ پوینت)", callback_data="farm_buy_milk")],
            [InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]
        ])
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

    elif action == "miner":
        m_lvl = user.get("miner_level", 0)
        text = "⛏️ **ماینر**\nشما هنوز ماینر ندارید!\nقیمت خرید: ۱۰۰ لونا پوینت" if m_lvl == 0 else f"⛏️ **ماینر**\nلول ماینر: {m_lvl}\nبرای ارتقا نیاز به پوینت دارید."
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="خرید ماینر" if m_lvl == 0 else "ارتقا ماینر", callback_data="miner_buy")],
            [InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]
        ])
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

    # --- بخش بازار مالی ---
    elif action == "exchange":
        text = (
            f"💎 **بازار مالی لونا**\n"
            f"💰 لونا پوینت: {user.get('luna_points', 0)}\n"
            f"🪙 لونا ارز: {user.get('luna_coin', 0)}\n"
            f"📈 قیمت هر واحد: {LUNA_COIN_PRICE} پوینت\n\n"
            f"می‌خوای چیکار کنی؟"
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🟢 خرید لونا ارز", callback_data="ex_buy_0")],
            [InlineKeyboardButton(text="🔴 فروش لونا ارز", callback_data="ex_sell_0")],
            [InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]
        ])
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

    # --- بخش تنظیم مقدار خرید/فروش ---
    elif action.startswith("buy_") or action.startswith("sell_"):
        parts = action.split("_")
        mode = parts[0] # buy or sell
        amount = int(parts[1])
        
        mode_name = "خرید" if mode == "buy" else "فروش"
        price = amount * LUNA_COIN_PRICE
        
        text = (
            f"💎 **تنظیم مقدار {mode_name}**\n\n"
            f"📊 مقدار انتخابی: **{amount}** لونا ارز\n"
            f"💰 قیمت کل: **{price}** لونا پوینت\n\n"
            f"برای تغییر مقدار از دکمه‌های زیر استفاده کن:"
        )
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="زیاد <", callback_data=f"ex_{mode}_{amount + 5}"),
                InlineKeyboardButton(text=f" {amount} ", callback_data="ignore"),
                InlineKeyboardButton(text="> کم", callback_data=f"ex_{mode}_{max(0, amount - 5)}")
            ],
            [InlineKeyboardButton(text="✅ ثبت", callback_data=f"ex_submit_{mode}_{amount}")],
            [InlineKeyboardButton(text="🔙 انصراف", callback_data="menu_exchange")]
        ])
        await callback.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")
        
    # --- ثبت نهایی خرید/فروش ---
    elif action.startswith("submit_"):
        parts = action.split("_")
        mode = parts[1] # buy or sell
        amount = int(parts[2])
        
        if amount == 0:
            return await callback.answer("❌ مقدار نمی‌تونه صفر باشه!", show_alert=True)
            
        price = amount * LUNA_COIN_PRICE
        
        if mode == "buy":
            if user.get("luna_points", 0) >= price:
                await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": -price, "luna_coin": amount}})
                await callback.answer("✅ خرید با موفقیت انجام شد!", show_alert=True)
                # برگشت به صفحه اصلی بازار
                await callback.message.edit_text("💎 معامله با موفقیت ثبت شد!", reply_markup=get_back_keyboard("menu_exchange"))
            else:
                await callback.answer("❌ لونا پوینت کافی نداری!", show_alert=True)
        else:
            if user.get("luna_coin", 0) >= amount:
                await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": price, "luna_coin": -amount}})
                await callback.answer("✅ فروش با موفقیت انجام شد!", show_alert=True)
                await callback.message.edit_text("💎 معامله با موفقیت ثبت شد!", reply_markup=get_back_keyboard("menu_exchange"))
            else:
                await callback.answer("❌ لونا ارز کافی نداری!", show_alert=True)

    elif action == "leaderboard":
        top_users = await users_collection.find().sort("luna_points", -1).limit(10).to_list(10)
        text = "🏆 **لیدربرد کامیونیتی لونا**\n\n"
        for idx, u in enumerate(top_users):
            tag = "👑 (ریش سفید)" if u.get("luna_age", 2) >= 90 else ""
            text += f"{idx+1}. {u.get('name', 'ناشناس')} - {u.get('luna_points', 0)} پوینت {tag}\n"
        await callback.message.edit_text(text, reply_markup=get_back_keyboard(), parse_mode="Markdown")

    elif action == "wallet":
        panel_text = (
            f"👤 **کیف پول و پروفایل**\n"
            f"📛 اسم لونا: **{user.get('name')}**\n"
            f"📈 لول: **{user.get('luna_level')}** (XP: {user.get('luna_xp')})\n"
            f"🎂 سن لونا: **{user.get('luna_age')} سال**\n"
            f"💰 لونا پوینت: **{user.get('luna_points')}**\n"
            f"🪙 لونا ارز: **{user.get('luna_coin', 0)}**\n"
            f"🍼 گشنگی: **{user.get('luna_hunger')}٪**\n\n"
            f"🐱 تعداد گربه‌ها: {user.get('cats', 0)}\n"
            f"⛏️ لول ماینر: {user.get('miner_level', 0)}"
        )
        await callback.message.edit_text(panel_text, parse_mode="Markdown", reply_markup=get_back_keyboard())

# --- دکمه‌های خرید گربه و ماینر ---
@dp.callback_query(F.data == "farm_buy_cat")
async def farm_buy_cat(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    if user.get("luna_points", 0) >= 100:
        await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": -100, "cats": 1}})
        await callback.answer("✅ یک گربه خریداری شد!", show_alert=True)
        await menu_callbacks(callback)
    else:
        await callback.answer("❌ لونا پوینت کافی نداری!", show_alert=True)

@dp.callback_query(F.data == "miner_buy")
async def miner_buy(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    if user.get("luna_points", 0) >= 100:
        await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": -100, "miner_level": 1}})
        await callback.answer("✅ ماینر خریداری شد!", show_alert=True)
        await menu_callbacks(callback)
    else:
        await callback.answer("❌ لونا پوینت کافی نداری!", show_alert=True)

# --- پاسخ به لونا ---
async def luna_response(message: types.Message):
    user_id = message.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    
    if user and user.get("is_blocked"): return await message.reply("⛔ دسترسی شما توسط ادمین بسته شده.")
    if not await is_member(user_id): return await message.reply("لطفاً اول در کانال @Magic_playlist عضو شوید.")
    if not user: return await message.reply("هنوز اسم منو انتخاب نکردی! برو /start رو بزن تا باهام آشنا بشی 🐱")
    
    current_time = time.time()
    last_call = user.get("last_luna_call", 0)
    if current_time - last_call < 120:
        remaining = int(120 - (current_time - last_call))
        return await message.reply(f"هنوز خسته‌ام، {remaining} ثانیه دیگه صبر کن! 😴")

    earned_points = random.randint(1, 5)
    await users_collection.update_one({"user_id": user_id}, {"$set": {"last_luna_call": current_time}, "$inc": {"luna_points": earned_points}})
    await add_xp_and_check_level(user_id, 2)
    
    luna_gallery = [
        {"photo": "https://i.postimg.cc/jd6CJ7XP/In-Shot-20261212-034926121.jpg", "caption": f"H-Hey Hi ! چطوری🥺\nلونا پوینت میخوای ؟ بفرما **{earned_points} لونا پوینت** :)"},
        {"photo": "https://i.postimg.cc/sXwR55X7/In-Shot-20261212-042157285.jpg", "caption": f"𝖣𝗈ᑲɑ𝗋౿ 𝖫υ𐓣ɑρ𝗈ꪱᜒ𐓣𝗍 ოꪱᜒƙ𝗁ɑɣ:)?? **{earned_points} لونا پوینت** ִ ࣪𖤐.ᐟ"},
        {"photo": "https://i.postimg.cc/7L14YFyf/In-Shot-20261212-042237185.jpg", "caption": f"Hꪱׁׅ  ꩇׁׅ݊ᨮ꫶ׁׅ֮ ɑׁׅ֮ꪀׁׅᧁׁꫀׁׅܻᥣׁׅ֪  𝜗𝜚⋆₊˚ \n**{earned_points} لونا پوینت** ⋆˚꩜｡"},
        {"photo": "https://i.postimg.cc/QMZsDXwW/In-Shot-20261212-042301689.jpg", "caption": f"انقدر صدام نکن بیترادب😿 ولی میبخشمت👈👉 **{earned_points} لونا پوینت**"}
    ]
    chosen = random.choice(luna_gallery)
    
    if random.random() < 0.45:
        try: await message.reply_photo(photo=chosen["photo"], caption=chosen["caption"], parse_mode="Markdown")
        except: await message.reply(chosen["caption"], parse_mode="Markdown")
    else:
        await message.reply(chosen["caption"], parse_mode="Markdown")

# --- ثبت هندلرها ---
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
        await message.reply(f"✅ {amount} لونا پوینت به کاربر {target_uid} اضافه شد.")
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
            await message.reply(f"✅ {amount} لونا پوینت از کاربر {target_uid} کم شد.")
        else: await message.reply("❌ کاربر موجودی کافی ندارد!")
    except: await message.reply("❌ فرمت اشتباه. مثال: `برداشت #123456 500`")

# --- اجرای ربات ---
async def main():
    logging.basicConfig(level=logging.INFO)
    await start_web_server()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
