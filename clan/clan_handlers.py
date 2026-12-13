import random
import time
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from database.db import users_collection, clans_collection

router = Router()

MAX_CLAN_MEMBERS = 50
MAX_CLAN_LEVEL = 15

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

def get_clan_keyboard(user_id, is_owner=False):
    kb = [
        [InlineKeyboardButton(text="👥 لیست اعضا", callback_data=f"clan_members_{user_id}"), InlineKeyboardButton(text="💰 خزانه", callback_data=f"clan_treasury_{user_id}")],
        [InlineKeyboardButton(text="💸 واریز به خزانه", callback_data=f"clan_deposit_{user_id}"), InlineKeyboardButton(text="🚪 خروج از کلن", callback_data=f"clan_leave_{user_id}")],
        [InlineKeyboardButton(text="🏥 بیمارستان", callback_data=f"clan_hospital_{user_id}"), InlineKeyboardButton(text="🔍 جستجو", callback_data=f"clan_search_{user_id}")],
        [InlineKeyboardButton(text="📖 آموزش", callback_data=f"clan_help_{user_id}"), InlineKeyboardButton(text="➕ افزودن ربات به گروه", url="https://t.me/LunaFMbot?startgroup=true")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{user_id}")]
    ]
    if is_owner:
        kb.insert(1, [InlineKeyboardButton(text="⬆️ ارتقا", callback_data=f"clan_upgrade_{user_id}"), InlineKeyboardButton(text="👑 مدیریت", callback_data=f"clan_manage_{user_id}")])
        kb.insert(2, [InlineKeyboardButton(text="🛡️ پدافند", callback_data=f"clan_defense_{user_id}"), InlineKeyboardButton(text="⚔️ سرباز", callback_data=f"clan_soldier_{user_id}")])
    return InlineKeyboardMarkup(inline_keyboard=kb)

def get_start_keyboard(user_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 استارت ربات", url="https://t.me/LunaFMbot?start=true")],
        [InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{user_id}")]
    ])

@router.callback_query(F.data.startswith("menu_clan_"))
async def menu_clan(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("اول /start بزن.", show_alert=True)
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    
    if not clan:
        text = ("🏰 **کلن**\n\nشما هنوز عضو هیچ کلنی نیستید!\n\n🔹 **ساخت کلن:** با ۵۰۰ لونا پوینت می‌تونید کلن خودتون رو بسازید.\n🔹 **جوین شدن:** اگه UID کلن رو دارید، با دستور `جویین [UID]` وارد بشید.\n🔹 **جستجو:** برای دیدن اطلاعات یه کلن، اسم یا UID اون رو بنویسید.")
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🛠 ساخت کلن (۵۰۰ پوینت)", callback_data=f"clan_create_{owner_id}")],
            [InlineKeyboardButton(text="📖 آموزش کلن", callback_data=f"clan_help_{owner_id}")],
            [InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_main_{owner_id}")]
        ])
        return await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")
        
    is_owner = clan["owner_id"] == owner_id
    owner_user = await users_collection.find_one({"user_id": clan["owner_id"]})
    
    text = (f"🏰 **کلن: {clan.get('name', 'بی‌نام')}**\n\n👑 **مالک:** {owner_user.get('name') if owner_user else 'نامشخص'}\n👥 **تعداد اعضا:** {len(clan.get('members', []))}\n📈 **لول کلن:** {clan.get('level', 1)}\n💰 **خزانه:** {clan.get('treasury', 0)} لونا پوینت\n🛡️ **پدافند:** {clan.get('defense', 0)}\n⚔️ **سرباز:** {clan.get('soldiers', 0)}")
    
    if is_owner:
        text += f"\n🔑 **UID کلن شما:** `{clan.get('uid')}`"
        
    await cb.message.edit_text(text, reply_markup=get_clan_keyboard(owner_id, is_owner), parse_mode="Markdown")

@router.callback_query(F.data.startswith("clan_help_"))
async def clan_help(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    text = ("📖 **آموزش کلن**\n\n🏰 **ساخت کلن:** با ۵۰۰ پوینت می‌تونی کلن بسازی و مالکش بشی.\n🔑 **UID کلن:** یه کد ۳ تا ۶ رقمی که به دوستات می‌دی تا جوین بشن.\n🚪 **خروج:** هر وقت خواستی می‌تونی از کلن خارج بشی.\n💸 **واریز به خزانه:** اعضا می‌تونن پوینت به خزانه کلن واریز کنن.\n⬆️ **ارتقا:** فقط مالک می‌تونه کلن رو ارتقا بده (تا لول ۱۵).\n🛡️ **پدافند:** هر پدافند ۱۰ سرباز دشمن رو می‌کشه (قیمت: ۲۰ پوینت).\n⚔️ **سرباز:** هر ۱۰ سرباز ۲۰ پوینت (برای حمله).\n🕵️ **جاسوسی:** اطلاعات کلن دشمن رو ببین (۷۰٪ موفقیت).\n🍓 **حمله:** به کلن دشمن حمله کن و غنیمت بگیر.")
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_clan", owner_id), parse_mode="Markdown")

@router.callback_query(F.data.startswith("clan_create_"))
async def clan_create(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    user = await users_collection.find_one({"user_id": owner_id})
    if not user: return await cb.answer("اول /start بزن.", show_alert=True)
    if user.get("luna_points", 0) < 500: return await cb.answer("❌ پوینت کافی نداری! (نیاز: ۵۰۰)", show_alert=True)
    if await clans_collection.find_one({"members.user_id": owner_id}): return await cb.answer("❌ شما قبلاً عضو یه کلن هستید!", show_alert=True)
    
    clan_uid = str(random.randint(100, 999999))
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -500}})
    new_clan = {
        "uid": clan_uid,
        "name": f"کلن {user.get('name')}",
        "owner_id": owner_id,
        "members": [{"user_id": owner_id, "name": user.get("name")}],
        "level": 1,
        "treasury": 0,
        "defense": 0,
        "soldiers": 0,
        "injured_femboys": 0,
        "broken_defense": 0,
        "created_at": time.time()
    }
    await clans_collection.insert_one(new_clan)
    
    await cb.message.edit_text(
        f"✅ **کلن ساخته شد!**\n\n"
        f"🏰 **اسم کلن:** {new_clan['name']}\n"
        f"🔑 **UID کلن:** `{clan_uid}`\n\n"
        f"این UID رو به دوستات بده تا بتونن به کلن تو جوین بشن.",
        reply_markup=get_clan_keyboard(owner_id, is_owner=True),
        parse_mode="Markdown"
    )

@router.message(F.text.lower().startswith("جویین "))
async def join_clan(message: types.Message):
    try: clan_uid = message.text.split()[1].strip()
    except: return await message.reply("❌ فرمت اشتباه. مثال: `جویین 1234`")
    
    user_id = message.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    
    if not user:
        return await message.reply(
            "برای جوین شد تو کلن مد نظرت باید رباتو تو پیوی استارت کنی^^🍓",
            reply_markup=get_start_keyboard(user_id)
        )
        
    if await clans_collection.find_one({"members.user_id": user_id}):
        return await message.reply("❌ شما قبلاً عضو یه کلن هستید! اول از اون خارج بشید.")
        
    clan = await clans_collection.find_one({"uid": clan_uid})
    if not clan: return await message.reply("❌ کلنی با این UID پیدا نشد!")
    
    if len(clan.get("members", [])) >= MAX_CLAN_MEMBERS:
        return await message.reply(f"❌ این کلن پره! (حداکثر {MAX_CLAN_MEMBERS} عضو)")
    
    await clans_collection.update_one(
        {"uid": clan_uid},
        {"$push": {"members": {"user_id": user_id, "name": user.get("name")}}}
    )
    
    try: await message.bot.send_message(clan["owner_id"], f"🎀 **عضو جدید!**\n{user.get('name')} به کلن شما پیوست!")
    except: pass
        
    await message.reply(f"✅ **شما به کلن {clan.get('name')} پیوستید!**", reply_markup=get_clan_keyboard(user_id))

@router.callback_query(F.data.startswith("clan_leave_"))
async def clan_leave(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not clan: return await cb.answer("❌ شما عضو هیچ کلنی نیستید!", show_alert=True)
    
    if clan["owner_id"] == owner_id:
        if len(clan["members"]) > 1:
            return await cb.answer("❌ شما مالک هستید! اول مالکیت رو انتقال بدید یا اعضا رو اخراج کنید.", show_alert=True)
        else:
            await clans_collection.delete_one({"uid": clan["uid"]})
            return await cb.message.edit_text("✅ کلن منحل شد و شما از اون خارج شدید.", reply_markup=get_main_keyboard(owner_id))
            
    await clans_collection.update_one({"uid": clan["uid"]}, {"$pull": {"members": {"user_id": owner_id}}})
    try: await cb.bot.send_message(clan["owner_id"], f"🚪 **عضو خارج شد!**\n[کاربر] از کلن شما خارج شد.")
    except: pass
    await cb.message.edit_text("✅ شما از کلن خارج شدید.", reply_markup=get_main_keyboard(owner_id))

@router.callback_query(F.data.startswith("clan_treasury_"))
async def clan_treasury(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not clan: return await cb.answer("شما عضو کلن نیستید!", show_alert=True)
    
    text = f"💰 **خزانه کلن {clan.get('name')}:**\n\n{clan.get('treasury', 0)} لونا پوینت"
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_clan", owner_id), parse_mode="Markdown")

@router.callback_query(F.data.startswith("clan_deposit_"))
async def clan_deposit(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    await cb.message.edit_text("💸 **واریز به خزانه**\n\nبرای واریز، دستور زیر رو بفرست:\n`واریز [عدد]`\nمثال: `واریز 100`", reply_markup=get_back_keyboard("menu_clan", owner_id))

@router.message(F.text.lower().startswith("واریز "))
async def deposit_to_treasury(message: types.Message):
    try: amount = int(message.text.split()[1])
    except: return await message.reply("❌ مثال: `واریز 100`")
    if amount <= 0: return await message.reply("❌ عدد باید بزرگتر از صفر باشه!")
    
    user_id = message.from_user.id
    user = await users_collection.find_one({"user_id": user_id})
    clan = await clans_collection.find_one({"members.user_id": user_id})
    
    if not clan: return await message.reply("❌ شما عضو کلن نیستید!")
    if user.get("luna_points", 0) < amount: return await message.reply("❌ پوینت کافی نداری!")
    
    await users_collection.update_one({"user_id": user_id}, {"$inc": {"luna_points": -amount}})
    await clans_collection.update_one({"uid": clan["uid"]}, {"$inc": {"treasury": amount}})
    await message.reply(f"✅ {amount} لونا پوینت به خزانه کلن واریز شد!")

@router.callback_query(F.data.startswith("clan_manage_"))
async def clan_manage(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not clan or clan["owner_id"] != owner_id: return await cb.answer("فقط مالک می‌تونه مدیریت کنه!", show_alert=True)
    
    text = (
        "👑 **مدیریت کلن**\n\n"
        "🔹 **بن کردن عضو:** `بن [اسم فم‌بوی]`\n"
        "🔹 **انتقال مالکیت:** `تعویض مالکیت [اسم فم‌بوی]`\n"
        "🔹 **انتقال خزانه:** `انتقال خزانه [عدد]`"
    )
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_clan", owner_id), parse_mode="Markdown")

@router.message(F.text.lower().startswith("بن "))
async def ban_member(message: types.Message):
    user_id = message.from_user.id
    clan = await clans_collection.find_one({"members.user_id": user_id})
    if not clan or clan["owner_id"] != user_id: return await message.reply("❌ فقط مالک می‌تونه بن کنه!")
    
    target_name = message.text.replace("بن ", "").strip()
    target_member = next((m for m in clan["members"] if m["name"] == target_name), None)
    if not target_member: return await message.reply("❌ این عضو توی کلن نیست!")
    if target_member["user_id"] == user_id: return await message.reply("❌ نمی‌تونی خودت رو بن کنی!")
    
    await clans_collection.update_one({"uid": clan["uid"]}, {"$pull": {"members": {"user_id": target_member["user_id"]}}})
    await message.reply(f"✅ {target_name} از کلن بن شد!")

@router.message(F.text.lower().startswith("تعویض مالکیت "))
async def transfer_ownership(message: types.Message):
    user_id = message.from_user.id
    clan = await clans_collection.find_one({"members.user_id": user_id})
    if not clan or clan["owner_id"] != user_id: return await message.reply("❌ فقط مالک می‌تونه مالکیت رو انتقال بده!")
    
    target_name = message.text.replace("تعویض مالکیت ", "").strip()
    target_member = next((m for m in clan["members"] if m["name"] == target_name), None)
    if not target_member: return await message.reply("❌ این عضو توی کلن نیست!")
    
    target_user = await users_collection.find_one({"user_id": target_member["user_id"]})
    if not target_user: return await message.reply("❌ این کاربر ربات رو استارت نکرده!")
    
    await clans_collection.update_one({"uid": clan["uid"]}, {"$set": {"owner_id": target_member["user_id"]}})
    await message.reply(f"✅ مالکیت کلن به {target_name} منتقل شد!")
    
    try: await message.bot.send_message(target_member["user_id"], f"👑 **شما مالک جدید کلن {clan.get('name')} شدید!**")
    except: pass

@router.message(F.text.lower().startswith("انتقال خزانه "))
async def divide_treasury(message: types.Message):
    user_id = message.from_user.id
    clan = await clans_collection.find_one({"members.user_id": user_id})
    if not clan or clan["owner_id"] != user_id: return await message.reply("❌ فقط مالک می‌تونه خزانه رو تقسیم کنه!")
    
    try: amount = int(message.text.split()[2])
    except: return await message.reply("❌ مثال: `انتقال خزانه 100`")
    
    if amount <= 0: return await message.reply("❌ عدد باید بزرگتر از صفر باشه!")
    if clan.get("treasury", 0) < amount: return await message.reply("❌ خزانه به اندازه کافی پوینت نداره!")
    
    members = clan.get("members", [])
    if not members: return await message.reply("❌ کلن هیچ عضوی نداره!")
    
    share = amount // len(members)
    if share <= 0: return await message.reply("❌ مقدار خیلی کمه و بین اعضا تقسیم نمی‌شه!")
    
    for m in members:
        await users_collection.update_one({"user_id": m["user_id"]}, {"$inc": {"luna_points": share}})
        
    total_distributed = share * len(members)
    await clans_collection.update_one({"uid": clan["uid"]}, {"$inc": {"treasury": -total_distributed}})
    await message.reply(f"✅ {total_distributed} پوینت بین {len(members)} عضو تقسیم شد! (هر نفر {share} پوینت)")

@router.callback_query(F.data.startswith("clan_upgrade_"))
async def clan_upgrade(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not clan: return await cb.answer("شما عضو کلن نیستید!", show_alert=True)
    if clan["owner_id"] != owner_id: return await cb.answer("فقط مالک می‌تونه ارتقا بده!", show_alert=True)
    if clan.get("level", 1) >= MAX_CLAN_LEVEL: return await cb.answer(f"کلن به حداکثر لول ({MAX_CLAN_LEVEL}) رسیده!", show_alert=True)
    
    cost = clan.get("level", 1) * 500
    user = await users_collection.find_one({"user_id": owner_id})
    
    if user.get("luna_points", 0) < cost: return await cb.answer(f"❌ نیاز به {cost} پوینت!", show_alert=True)
    
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -cost}})
    await clans_collection.update_one({"uid": clan["uid"]}, {"$inc": {"level": 1}})
    await cb.answer("✅ کلن ارتقا یافت!", show_alert=True)
    await menu_clan(cb)

@router.callback_query(F.data.startswith("clan_defense_"))
async def clan_defense(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not clan: return await cb.answer("شما عضو کلن نیستید!", show_alert=True)
    if clan.get("defense", 0) >= 40: return await cb.answer("پدافند به حداکثر (۴۰) رسیده!", show_alert=True)
    
    user = await users_collection.find_one({"user_id": owner_id})
    if user.get("luna_points", 0) < 20: return await cb.answer("❌ نیاز به ۲۰ پوینت!", show_alert=True)
    
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -20}})
    await clans_collection.update_one({"uid": clan["uid"]}, {"$inc": {"defense": 1}})
    await cb.answer("🛡️ پدافند خریده شد!", show_alert=True)
    await menu_clan(cb)

@router.callback_query(F.data.startswith("clan_soldier_"))
async def clan_soldier(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not clan: return await cb.answer("شما عضو کلن نیستید!", show_alert=True)
    if clan.get("soldiers", 0) >= 400: return await cb.answer("سرباز به حداکثر (۴۰۰) رسیده!", show_alert=True)
    
    user = await users_collection.find_one({"user_id": owner_id})
    if user.get("luna_points", 0) < 20: return await cb.answer("❌ نیاز به ۲۰ پوینت!", show_alert=True)
    
    await users_collection.update_one({"user_id": owner_id}, {"$inc": {"luna_points": -20}})
    await clans_collection.update_one({"uid": clan["uid"]}, {"$inc": {"soldiers": 10}})
    await cb.answer("⚔️ ۱۰ سرباز خریده شد!", show_alert=True)
    await menu_clan(cb)

@router.callback_query(F.data.startswith("clan_members_"))
async def clan_members(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not clan: return await cb.answer("شما عضو کلن نیستید!", show_alert=True)
    
    members_list = "\n".join([f"{i+1}. {m['name']}" for i, m in enumerate(clan.get("members", []))])
    if not members_list: members_list = "هیچ عضوی وجود ندارد."
    text = f"👥 **لیست اعضای کلن {clan.get('name')}:**\n\n{members_list}"
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_clan", owner_id), parse_mode="Markdown")

@router.callback_query(F.data.startswith("clan_search_"))
async def clan_search_menu(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    await cb.message.edit_text("🔍 **جستجوی کلن**\n\nبرای دیدن اطلاعات یه کلن، اسم یا UID اون رو بنویسید:\n`کلن [اسم یا UID]`", reply_markup=get_back_keyboard("menu_clan", owner_id))

@router.message(F.text.lower().startswith("کلن "))
async def show_clan_info(message: types.Message):
    query = message.text.replace("کلن ", "").strip()
    clan = await clans_collection.find_one({"$or": [{"uid": query}, {"name": query}]})
    if not clan: return await message.reply("❌ کلنی با این مشخصات پیدا نشد!")
    
    members_list = "\n".join([f"{i+1}. {m['name']}" for i, m in enumerate(clan.get("members", []))])
    text = f"🏰 **نام کلن:** {clan.get('name')}\n👥 **اعضا:**\n{members_list}\n📈 **سطح کلن:** {clan.get('level', 1)}"
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🕵️ جاسوسی", callback_data=f"clan_spy_{clan['uid']}_{message.from_user.id}")],
        [InlineKeyboardButton(text="🍓 حمله فمبویا", callback_data=f"clan_attack_{clan['uid']}_{message.from_user.id}")],
        [InlineKeyboardButton(text="🔙 برگشت", callback_data=f"menu_clan_{message.from_user.id}")]
    ])
    await message.reply(text, reply_markup=kb, parse_mode="Markdown")

@router.callback_query(F.data.startswith("clan_spy_"))
async def clan_spy(cb: types.CallbackQuery):
    parts = cb.data.split("_")
    clan_uid = parts[2]
    owner_id = int(parts[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"uid": clan_uid})
    if not clan: return await cb.answer("❌ کلن پیدا نشد!", show_alert=True)
    
    my_clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not my_clan: return await cb.answer("❌ برای جاسوسی باید عضو یه کلن باشی!", show_alert=True)
    if my_clan["uid"] == clan_uid: return await cb.answer("❌ نمی‌تونی کلن خودت رو جاسوسی کنی!", show_alert=True)
    
    if random.random() < 0.7:
        text = (
            f"🕵️ **نتیجه جاسوسی از {clan.get('name')}:**\n\n"
            f"💰 خزانه: {clan.get('treasury', 0)} لونا پوینت\n"
            f"🛡️ پدافند: {clan.get('defense', 0)}\n"
            f"⚔️ سرباز: {clan.get('soldiers', 0)}"
        )
    else:
        text = "🕵️ **جاسوسی ناموفق بود!**\nدشمن متوجه شد و اطلاعاتی به دست نیاوردی."
        
    await cb.message.edit_text(text, reply_markup=get_back_keyboard("menu_clan", owner_id), parse_mode="Markdown")

@router.callback_query(F.data.startswith("clan_attack_"))
async def clan_attack(cb: types.CallbackQuery):
    parts = cb.data.split("_")
    target_uid = parts[2]
    owner_id = int(parts[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    attacker_clan = await clans_collection.find_one({"members.user_id": owner_id})
    target_clan = await clans_collection.find_one({"uid": target_uid})
    
    if not attacker_clan or not target_clan: return await cb.answer("❌ کلن پیدا نشد!", show_alert=True)
    if attacker_clan["uid"] == target_clan["uid"]: return await cb.answer("❌ نمی‌تونی به کلن خودت حمله کنی!", show_alert=True)
        
    attacker_soldiers = attacker_clan.get("soldiers", 0)
    target_defense = target_clan.get("defense", 0) * 10
    target_soldiers = target_clan.get("soldiers", 0)
    
    if attacker_soldiers == 0: return await cb.answer("❌ شما هیچ سربازی ندارید! اول سرباز بخرید.", show_alert=True)
        
    attacker_loss = min(attacker_soldiers, target_defense)
    remaining_attackers = attacker_soldiers - attacker_loss
    target_loss = min(target_soldiers, remaining_attackers)
    
    injured_count = random.randint(1, 3)
    broken_def = random.randint(1, 2) if target_clan.get("defense", 0) > 0 else 0
    
    if remaining_attackers > 0:
        winner_clan = attacker_clan
        loser_clan = target_clan
        loser_treasury = loser_clan.get("treasury", 0)
        
        await clans_collection.update_one({"uid": winner_clan["uid"]}, {"$inc": {"treasury": loser_treasury, "soldiers": -attacker_loss}})
        await clans_collection.update_one({"uid": loser_clan["uid"]}, {"$set": {"treasury": 0}, "$inc": {"soldiers": -target_loss, "defense": -max(0, target_defense // 10), "injured_femboys": injured_count, "broken_defense": broken_def}})
        
        result_text = (
            f"کلن **{attacker_clan.get('name')}** به کلن **{target_clan.get('name')}** حمله کرد🥺\n\n"
            f"|- کلن حمله کننده برنده شد 🎉\n"
            f"|-- لوزر : **{target_clan.get('name')}**\n"
            f"|--- کل خزانه به کلن وینر منتقل شد 🎉\n\n"
            f"💰 غنیمت: **{loser_treasury}** لونا پوینت\n"
            f"💀 تلفات مهاجم: **{attacker_loss}** سرباز\n"
            f"💀 تلفات مدافع: **{target_loss}** سرباز\n"
            f"🏥 مجروحین: **{injured_count}** فمبوی"
        )
    else:
        winner_clan = target_clan
        loser_clan = attacker_clan
        loser_treasury = loser_clan.get("treasury", 0)
        
        await clans_collection.update_one({"uid": winner_clan["uid"]}, {"$inc": {"treasury": loser_treasury, "soldiers": -target_loss, "defense": -max(0, target_defense // 10)}})
        await clans_collection.update_one({"uid": loser_clan["uid"]}, {"$set": {"treasury": 0}, "$inc": {"soldiers": -attacker_loss, "injured_femboys": injured_count, "broken_defense": broken_def}})
        
        result_text = (
            f"کلن **{attacker_clan.get('name')}** به کلن **{target_clan.get('name')}** حمله کرد🥺\n\n"
            f"|- کلن دفاع کننده برنده شد 🎉\n"
            f"|-- لوزر : **{attacker_clan.get('name')}**\n"
            f"|--- کل خزانه به کلن وینر منتقل شد 🎉\n\n"
            f"💰 غنیمت: **{loser_treasury}** لونا پوینت\n"
            f"💀 تلفات مهاجم: **{attacker_loss}** سرباز\n"
            f"💀 تلفات مدافع: **{target_loss}** سرباز\n"
            f"🏥 مجروحین: **{injured_count}** فمبوی"
        )
        
    await cb.message.edit_text(result_text, reply_markup=get_back_keyboard("menu_clan", owner_id), parse_mode="Markdown")
    
    try: await cb.bot.send_message(attacker_clan["owner_id"], f"⚔️ **نتیجه حمله شما:**\n\n{result_text}", parse_mode="Markdown")
    except: pass
    try: await cb.bot.send_message(target_clan["owner_id"], f"🚨 **به کلن شما حمله شد!**\n\n{result_text}", parse_mode="Markdown")
    except: pass

@router.callback_query(F.data.startswith("clan_hospital_"))
async def clan_hospital(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not clan: return await cb.answer("شما عضو کلن نیستید!", show_alert=True)
    
    injured = clan.get("injured_femboys", 0); broken_defense = clan.get("broken_defense", 0); treasury = clan.get("treasury", 0)
    heal_cost = injured * 1; repair_cost = broken_defense * 10; total_cost = heal_cost + repair_cost
    
    if injured == 0 and broken_defense == 0:
        text = "🏥 **بیمارستان و تعمیرگاه کلن**\n\n🥳 **هیچ فمبوی مجروح و هیچ پدافند خرابی نداریم!**\nهمه‌ی فمبوی‌ها سالم و پدافندها آماده‌ی جنگ هستن 🎀"
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت", callback_data=f"menu_clan_{owner_id}")]])
        return await cb.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")
        
    text = "🏥 **بیمارستان و تعمیرگاه کلن**\n\n"
    if injured > 0: text += f"🥺 **تعداد فمبوی‌های مجروح:** **{injured}** نفر\n💊 **قیمت درمان:** {heal_cost} لونا پوینت\n\n"
    if broken_defense > 0: text += f"🔧 **تعداد پدافندهای خراب:** **{broken_defense}** عدد\n🪖 **قیمت تعمیر:** {repair_cost} لونا پوینت\n\n"
    text += f"💰 **موجودی خزانه:** {treasury} لونا پوینت"
    if treasury < total_cost: text += f"\n\n⚠️ **موجودی خزانه کافی نیست!**\nبرای شارژ خزانه، دستور `واریز [مبلغ]` رو بفرست."
    
    kb = []
    if injured > 0: kb.append([InlineKeyboardButton(text="درمان کن 🚑", callback_data=f"clan_heal_{owner_id}")])
    if broken_defense > 0: kb.append([InlineKeyboardButton(text="تعمیر پدافند 🪖🍓", callback_data=f"clan_repair_defense_{owner_id}")])
    kb.append([InlineKeyboardButton(text="بزار بعدا 🔚", callback_data=f"menu_clan_{owner_id}")])
    
    await cb.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="Markdown")

@router.callback_query(F.data.startswith("clan_heal_"))
async def clan_heal(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not clan: return await cb.answer("شما عضو کلن نیستید!", show_alert=True)
    
    injured = clan.get("injured_femboys", 0)
    if injured == 0: return await cb.answer("🥳 هیچ مجروحی نداریم!", show_alert=True)
    
    cost = injured * 1; treasury = clan.get("treasury", 0)
    if treasury < cost: return await cb.answer("موجودی نداریم فرمانده فمبویا🍓❌️\nبرای این که موجودیمونو شارژ کنی کافیه بنویسی:\n`واریز [مبلغ]`", show_alert=True)
    
    await clans_collection.update_one({"uid": clan["uid"]}, {"$inc": {"treasury": -cost}, "$set": {"injured_femboys": 0}})
    await cb.message.edit_text(f"🚑 **همه‌ی فمبوی‌ها درمان شدن!**\n\n✅ {injured} فمبوی مجروح خوب شدن 🥛\n💰 {cost} لونا پوینت از خزانه کسر شد.\n\nحالا کلنت آماده‌ی جنگ بعدیه! ⚔️", reply_markup=get_back_keyboard("menu_clan", owner_id), parse_mode="Markdown")

@router.callback_query(F.data.startswith("clan_repair_defense_"))
async def clan_repair_defense(cb: types.CallbackQuery):
    owner_id = int(cb.data.split("_")[-1])
    if cb.from_user.id != owner_id: return await cb.answer()
    
    clan = await clans_collection.find_one({"members.user_id": owner_id})
    if not clan: return await cb.answer("شما عضو کلن نیستید!", show_alert=True)
    
    broken = clan.get("broken_defense", 0)
    if broken == 0: return await cb.answer("🥳 هیچ پدافند خرابی نداریم!", show_alert=True)
    
    cost = broken * 10; treasury = clan.get("treasury", 0)
    if treasury < cost: return await cb.answer("موجودی نداریم فرمانده فمبویا🍓❌️\nبرای این که موجودیمونو شارژ کنی کافیه بنویسی:\n`واریز [مبلغ]`", show_alert=True)
    
    await clans_collection.update_one({"uid": clan["uid"]}, {"$inc": {"treasury": -cost}, "$set": {"broken_defense": 0}})
    await cb.message.edit_text(f"🔧 **همه‌ی پدافندها تعمیر شدن!**\n\n✅ {broken} پدافند خراب درست شدن 🪖\n💰 {cost} لونا پوینت از خزانه کسر شد.\n\nحالا کلنت آماده‌ی دفاع در برابر حملاته! ⚔️", reply_markup=get_back_keyboard("menu_clan", owner_id), parse_mode="Markdown")
