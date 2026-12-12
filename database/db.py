import os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()
MONGO_URI = os.getenv("MONGO_URI")

# اتصال به دیتابیس
cluster = AsyncIOMotorClient(MONGO_URI)
db = cluster["LunaGame"]

# کالکشن‌ها (جدول‌های دیتابیس)
users_collection = db["users"]
fights_collection = db["fights"]
clans_collection = db["clans"]
