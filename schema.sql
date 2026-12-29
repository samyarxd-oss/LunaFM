CREATE TABLE IF NOT EXISTS users (
  user_id INTEGER PRIMARY KEY,
  name TEXT DEFAULT '',
  luna_points INTEGER DEFAULT 0,
  luna_xp INTEGER DEFAULT 0,
  luna_level INTEGER DEFAULT 1,
  luna_age INTEGER DEFAULT 2,
  luna_hunger INTEGER DEFAULT 100,
  last_luna_call INTEGER DEFAULT 0,
  last_hunger_update INTEGER DEFAULT 0,
  milk INTEGER DEFAULT 0,
  strawberry INTEGER DEFAULT 0,
  cake INTEGER DEFAULT 0,
  patch_patch INTEGER DEFAULT 0,
  cats INTEGER DEFAULT 0,
  male_cats INTEGER DEFAULT 0,
  female_cats INTEGER DEFAULT 0,
  last_cat_birth INTEGER DEFAULT 0,
  kittens INTEGER DEFAULT 0,
  sick_kitten INTEGER DEFAULT 0,
  miner_level INTEGER DEFAULT 0,
  last_miner_collect INTEGER DEFAULT 0,
  luna_coin INTEGER DEFAULT 0,
  is_blocked INTEGER DEFAULT 0,
  last_mouse_time INTEGER DEFAULT 0,
  mouse_correct TEXT DEFAULT '[]',
  city_population INTEGER DEFAULT 0,
  city_houses INTEGER DEFAULT 0,
  last_city_rent INTEGER DEFAULT 0,
  city_10_bonus INTEGER DEFAULT 0,
  factory_level INTEGER DEFAULT 0,
  last_factory_produce INTEGER DEFAULT 0,
  last_cat_pet INTEGER DEFAULT 0,
  last_steal_time INTEGER DEFAULT 0,
  bank_level INTEGER DEFAULT 1,
  bank_balance INTEGER DEFAULT 0,
  last_luna_pet INTEGER DEFAULT 0,
  last_chat_id INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS user_states (
  user_id INTEGER PRIMARY KEY,
  state TEXT DEFAULT '',
  updated_at INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS friends (
  user_id INTEGER,
  friend_id INTEGER,
  friend_name TEXT,
  PRIMARY KEY (user_id, friend_id)
);

CREATE TABLE IF NOT EXISTS collection (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER,
  name TEXT,
  sender_name TEXT,
  sender_id INTEGER,
  created_at INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS fights (
  fight_id TEXT PRIMARY KEY,
  starter_id INTEGER,
  starter_name TEXT,
  amount INTEGER,
  status TEXT DEFAULT 'waiting',
  chat_id INTEGER,
  opponent_id INTEGER DEFAULT 0,
  opponent_name TEXT DEFAULT '',
  winner_id INTEGER DEFAULT 0,
  created_at INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_users_points ON users(luna_points DESC);
CREATE INDEX IF NOT EXISTS idx_friends_user ON friends(user_id);
CREATE INDEX IF NOT EXISTS idx_collection_user ON collection(user_id);
