# handlers/main_menu.py
import random
import time
from aiogram import Router, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.db import users_collection, fights_collection

router = Router()

# ⚠️ مهم: RegisterState باید فقط یک‌جا تعریف بشه.
# چون توی main.py هم داریش، اینجا ازش استفاده نمی‌کنیم و state جدا نمی‌سازیم.
# به‌جاش از State خاص خودش استفاده می‌کنیم:
class ChangeNameState(StatesGroup):
    waiting_for_new_name = State()

# --- کیبورد اصلی ---
def get_main_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="مای لونا😖", callback_data="menu_my_luna")],
        [InlineKeyboardButton(text="🏰 کلن", callback_data="menu_clan")],
        [InlineKeyboardButton(text="🐱 مزرعه گربه‌ها", callback_data="menu_farm"), InlineKeyboardButton(text="⛏️ ماینر", callback_data="menu_miner")],
        [InlineKeyboardButton(text="لونا ارز ( بیزینس💶)", callback_data="menu_exchange"), InlineKeyboardButton(text="🛒 سوپرمارکت", callback_data="menu_shop")],
        [InlineKeyboardButton(text="کارخونه فمبویا🍪", callback_data="menu_factory"), InlineKeyboardButton(text="لونا فرند🎀", callback_data="menu_luna_friend")],
        [InlineKeyboardButton(text="🏙️ شهر فمبوی‌ها", callback_data="menu_city"), InlineKeyboardButton(text="🐭 شکار موش", callback_data="menu_mouse")],
        [InlineKeyboardButton(text="🏆 لیدربرد", callback_data="menu_leaderboard")],
        [InlineKeyboardButton(text="➕ افزودن به گروه خودت", url="https://t.me/LunaFMbot?startgroup=true")]
    ])

def get_back_keyboard(callback_data="menu_main"):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت", callback_data=callback_data)]])

# --- منوی اصلی ---
@router.callback_query(F.data == "menu_main")
async def menu_main(cb: types.CallbackQuery, state: FSMContext):
    await state.clear()  # پاک کردن State هنگام بازگشت
    await cb.message.edit_text("منوی اصلی:", reply_markup=get_main_keyboard())

# --- مای لونا ---
@router.callback_query(F.data == "menu_my_luna")
async def menu_my_luna(cb: types.CallbackQuery):
    owner_id = cb.from_user.id
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("اول /start بزن.", show_alert=True)
    
    total_cats = user.get('male_cats', 0) + user.get('female_cats', 0) + user.get('kittens', 0)
    text = (
        f"😖 **مای لونا**\n\n📛 **اسم لونا:** {user.get('name')}\n"
        f"🎂 **سن:** {user.get('luna_age')} سال\n💰 **لونا پوینت:** {user.get('luna_points')}\n"
        f"🍼 **گشنگی:** {user.get('luna_hunger')}٪\n🐱 **تعداد کل گربه‌ها:** {total_cats} عدد\n"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="یخچال 🧊", callback_data=f"my_luna_fridge_{owner_id}"), InlineKeyboardButton(text="غذا دادن 🍽️", callback_data=f"my_luna_feed_{owner_id}")],
        [InlineKeyboardButton(text="هدیه غذا 🎁", callback_data=f"my_luna_gift_food_{owner_id}"), InlineKeyboardButton(text="تغییر اسم 📝", callback_data=f"my_luna_change_name_{owner_id}")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data="menu_main")]
    ])
    await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")

# --- یخچال ---
@router.callback_query(F.data.startswith("my_luna_fridge_"))
async def my_luna_fridge(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[3])
    if cb.from_user.id != owner_id: return await cb.answer("❌ این دکمه مال شما نیست!", show_alert=True)
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("کاربر پیدا نشد.", show_alert=True)
    inv = user.get("inventory", {})
    text = f"🧊 **یخچال لونا**\n\n🥛 شیر: {inv.get('milk', 0)}\n🍓 توت: {inv.get('strawberry', 0)}\n🍰 کیک: {inv.get('cake', 0)}\n🍪 پچ‌پچ: {inv.get('patch_patch', 0)}\n"
    await cb.message.edit_text(text, reply_markup=get_back_keyboard(f"menu_my_luna"), parse_mode="Markdown")

# --- غذا دادن ---
@router.callback_query(F.data.startswith("my_luna_feed_"))
async def my_luna_feed(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[3])
    if cb.from_user.id != owner_id: return await cb.answer("❌ این دکمه مال شما نیست!", show_alert=True)
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("کاربر پیدا نشد.", show_alert=True)
    inv = user.get("inventory", {})
    kb = []
    if inv.get("milk", 0) > 0: kb.append([InlineKeyboardButton(text="شیر 🥛", callback_data=f"feed_milk_{owner_id}")])
    if inv.get("strawberry", 0) > 0: kb.append([InlineKeyboardButton(text="توت 🍓", callback_data=f"feed_strawberry_{owner_id}")])
    if inv.get("cake", 0) > 0: kb.append([InlineKeyboardButton(text="کیک 🍰", callback_data=f"feed_cake_{owner_id}")])
    if inv.get("patch_patch", 0) > 0: kb.append([InlineKeyboardButton(text="پچ‌پچ 🍪", callback_data=f"feed_patch_{owner_id}")])
    
    if not kb:
        text = "🍽️ شما هیچ غذایی ندارید!"
    else:
        text = "🍽️ چه غذایی بهش میدی؟"
    
    kb.append([InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_my_luna")])
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="Markdown")

# --- پردازش غذا ---
@router.callback_query(F.data.startswith("feed_"))
async def process_feeding(cb: types.CallbackQuery):
    parts = cb.data.split("_")
    if len(parts) < 3: return
    food_type = parts[1]
    try: owner_id = int(parts[2])
    except: return
    
    if cb.from_user.id != owner_id: return await cb.answer("❌ این دکمه مال شما نیست!", show_alert=True)
    
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("کاربر پیدا نشد.", show_alert=True)
    
    food_info = {
        "milk": {"name": "شیر", "emoji": "🥛", "hunger": 20},
        "strawberry": {"name": "توت", "emoji": "🍓", "hunger": 40},
        "cake": {"name": "کیک", "emoji": "🍰", "hunger": 60},
        "patch": {"name": "پچ‌پچ", "emoji": "🍪", "hunger": 80}
    }
    if food_type not in food_info: return
    
    item_key = "patch_patch" if food_type == "patch" else food_type
    if user.get("inventory", {}).get(item_key, 0) > 0:
        new_hunger = min(100, user.get("luna_hunger", 0) + food_info[food_type]["hunger"])
        await users_collection.update_one(
            {"user_id": owner_id},
            {"$inc": {f"inventory.{item_key}": -1}, "$set": {"luna_hunger": new_hunger}}
        )
        await cb.message.edit_text(
            f"😋 لونا {food_info[food_type]['name']} رو خورد!\n🍼 گشنگی: {new_hunger}٪",
            reply_markup=get_back_keyboard(f"menu_my_luna")
        )
    else:
        await cb.answer("❌ این غذا رو نداری!", show_alert=True)

# --- تغییر اسم ---
@router.callback_query(F.data.startswith("my_luna_change_name_"))
async def my_luna_change_name(cb: types.CallbackQuery, state: FSMContext):
    owner_id = int(cb.data.split("_")[4])
    if cb.from_user.id != owner_id: return await cb.answer("❌ این دکمه مال شما نیست!", show_alert=True)
    
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("کاربر پیدا نشد.", show_alert=True)
    
    if user.get("luna_points", 0) < 50:
        return await cb.answer("❌ لونا پوینت کافی نداری! (نیاز: ۵۰)", show_alert=True)
    
    await state.set_state(ChangeNameState.waiting_for_new_name)
    await state.update_data(owner_id=owner_id)  # ذخیره owner_id برای مرحله بعد
    await cb.message.edit_text(
        "📝 **تغییر اسم لونا**\n\nاسم جدید لونا رو به صورت متن و **حداکثر ۱۰ کلمه** بفرست:\n(هزینه: ۵۰ لونا پوینت)",
        reply_markup=get_back_keyboard(f"menu_my_luna")
    )

# --- هندلر دریافت اسم جدید (این قبلاً نبود!) ---
@router.message(ChangeNameState.waiting_for_new_name, F.text)
async def process_new_name(message: types.Message, state: FSMContext):
    data = await state.get_data()
    owner_id = data.get("owner_id")
    if not owner_id: 
        await state.clear()
        return
    
    new_name = message.text.strip()
    if len(new_name) > 30:
        return await message.reply("❌ اسم خیلی طولانیه! حداکثر ۳۰ کاراکتر.")
    
    user = await users_collection.find_one({"user_id": owner_id})
    if not user or user.get("luna_points", 0) < 50:
        await state.clear()
        return await message.reply("❌ لونا پوینت کافی نداری!")
    
    await users_collection.update_one(
        {"user_id": owner_id},
        {"$inc": {"luna_points": -50}, "$set": {"name": new_name}}
    )
    await state.clear()
    await message.reply(f"✅ اسم لونا با موفقیت به «{new_name}» تغییر کرد!\n(۵۰ لونا پوینت کسر شد)")

# --- کلن ---
@router.callback_query(F.data == "menu_clan")
async def menu_clan_redirect(cb: types.CallbackQuery):
    # TODO: بعداً به clan_router وصلش می‌کنیم
    await cb.answer("بخش کلن به‌زودی!", show_alert=False)
