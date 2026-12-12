import logging
import asyncio
import os
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.enums import ChatType
from aiohttp import web
from dotenv import load_dotenv

# ایمپورت دیتابیس و روترها
from database.db import users_collection
from handlers.main_menu import router as main_router
from clan.clan_handlers import router as clan_router

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
PORT = int(os.getenv("PORT", 8080))

bot = Bot(token=TOKEN)
dp = Dispatcher()

# وضعیت ثبت‌نام
class RegisterState(StatesGroup):
    waiting_for_name = State()

# --- وب‌سرور برای Render ---
async def handle(request): return web.Response(text="Luna Bot is Alive!")
async def start_web_server():
    app = web.Application(); app.router.add_get("/", handle)
    runner = web.AppRunner(app); await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT); await site.start()

# --- چک عضویت در کانال ---
async def is_member(user_id):
    try:
        member = await bot.get_chat_member(chat_id="@Magic_playlist", user_id=user_id)
        return member.status in ["member", "administrator", "creator"]
    except: return False

# --- دستور /start ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    if not await is_member(user_id): 
        return await message.reply("لطفاً اول در کانال ما عضو شوید.")
        
    if message.chat.type == ChatType.PRIVATE:
        await message.reply("درود ! من لونام 😶\nمن یه فمبویم 👈👉", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ افزودن به گروه", url="https://t.me/LunaFMbot?startgroup=true")]]))
    else:
        user = await users_collection.find_one({"user_id": user_id})
        if not user:
            await message.reply("س-سلام :) اسم منو چی میزاری؟😶")
            await state.set_state(RegisterState.waiting_for_name)
        else: 
            await message.reply(f"خوش برگشتی {user['name']}! 🐱")

# --- دریافت اسم ---
@dp.message(RegisterState.waiting_for_name, F.text)
async def process_name(message: types.Message, state: FSMContext):
    if message.chat.type == ChatType.PRIVATE or message.text.startswith('/'): return
    user_name = message.text.strip()
    await users_collection.insert_one({
        "user_id": message.from_user.id, "name": user_name, "luna_points": 0, "luna_xp": 0, "luna_level": 1, 
        "luna_age": 2, "luna_hunger": 100, "last_luna_call": 0, "last_hunger_update": 0,
        "inventory": {"milk": 0, "strawberry": 0, "cake": 0, "patch_patch": 0}, "collection": [], "friends": [],
        "cats": 0, "male_cats": 0, "female_cats": 0, "last_cat_birth": 0, "kittens": 0, "sick_kitten": False, 
        "miner_level": 0, "last_miner_collect": 0, "luna_coin": 0, "is_blocked": False, "last_mouse_time": 0, "mouse_correct": [], 
        "achievements": [], "city_population": 0, "city_houses": 0, "last_city_rent": 0, 
        "city_10_bonus": False, "factory_level": 0, "last_factory_produce": 0, "last_cat_pet": 0
    })
    await message.reply(f"ثبت‌نام شدی!")
    await state.clear()

# --- اجرای اصلی ---
async def main():
    logging.basicConfig(level=logging.INFO)
    await start_web_server()
    
    # اتصال روترها
    dp.include_router(main_router)
    dp.include_router(clan_router)
    
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
