@dp.message(RegisterState.waiting_for_name, F.text)
async def process_name(message: types.Message, state: FSMContext):
    if message.chat.type == ChatType.PRIVATE or message.text.startswith('/'): return
    
    user_name = message.text.strip()
    
    # چک کردن کلمات رکیک
    if any(bad in user_name.lower() for bad in BAD_WORDS):
        return await message.reply("ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔")
        
    if await users_collection.find_one({"user_id": message.from_user.id}):
        await state.clear()
        return await message.reply("ثبت‌نام کردی!")
        
    await users_collection.insert_one({
        "user_id": message.from_user.id, "name": user_name, "luna_points": 0, "luna_xp": 0, "luna_level": 1, 
        "luna_age": 2, "luna_hunger": 100, "last_luna_call": 0, "last_hunger_update": time.time(),
        "inventory": {"milk": 0, "strawberry": 0, "cake": 0, "patch_patch": 0}, 
        "cats": 0, "male_cats": 0, "female_cats": 0, "last_cat_birth": 0, "kittens": 0, "sick_kitten": False, 
        "miner_level": 0, "luna_coin": 0, "is_blocked": False, "last_mouse_time": 0, "mouse_correct": [], 
        "achievements": [], "city_population": 0, "city_houses": 0, "last_city_rent": time.time(), 
        "city_10_bonus": False, "factory_level": 0, "last_factory_produce": 0
    })
    
    await message.reply(
        f"وقتی گفت بگو یعنی الان اسمم **{user_name}** شده؟؟؟ چه باحاله🤗", 
        reply_markup=get_main_keyboard()
    )
    await state.clear()
