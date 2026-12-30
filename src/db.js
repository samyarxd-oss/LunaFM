const ALLOWED_UPDATE_COLS = new Set([
  'name', 'luna_points', 'luna_xp', 'luna_level', 'luna_age', 'luna_hunger',
  'last_luna_call', 'last_hunger_update', 'milk', 'strawberry', 'cake', 'patch_patch',
  'cats', 'male_cats', 'female_cats', 'last_cat_birth', 'kittens', 'sick_kitten',
  'miner_level', 'last_miner_collect', 'luna_coin', 'is_blocked', 'last_mouse_time',
  'mouse_correct', 'city_population', 'city_houses', 'last_city_rent', 'city_10_bonus',
  'factory_level', 'last_factory_produce', 'last_cat_pet', 'last_steal_time',
  'bank_level', 'bank_balance', 'last_luna_pet', 'last_chat_id'
]);

export async function getUser(env, user_id) {
  return env.DB.prepare('SELECT * FROM users WHERE user_id = ?').bind(user_id).first();
}

export async function createUser(env, user_id, name) {
  const now = Math.floor(Date.now() / 1000);
  return env.DB.prepare(`
    INSERT INTO users (user_id, name, last_hunger_update, last_city_rent)
    VALUES (?, ?, ?, ?)
    ON CONFLICT(user_id) DO NOTHING
  `).bind(user_id, name, now, now).run();
}

export async function updateUser(env, user_id, fields) {
  const keys = Object.keys(fields).filter(k => ALLOWED_UPDATE_COLS.has(k));
  if (keys.length === 0) return null;
  const sets = keys.map(k => `${k} = ?`).join(', ');
  const values = keys.map(k => fields[k]);
  return env.DB.prepare(`UPDATE users SET ${sets} WHERE user_id = ?`)
    .bind(...values, user_id).run();
}

export async function incrementUser(env, user_id, fields) {
  const keys = Object.keys(fields).filter(k => ALLOWED_UPDATE_COLS.has(k));
  if (keys.length === 0) return null;
  const sets = keys.map(k => `${k} = ${k} + ?`).join(', ');
  const values = keys.map(k => fields[k]);
  return env.DB.prepare(`UPDATE users SET ${sets} WHERE user_id = ?`)
    .bind(...values, user_id).run();
}

export async function getUserState(env, user_id) {
  const row = await env.DB.prepare('SELECT state FROM user_states WHERE user_id = ?').bind(user_id).first();
  return row ? row.state : '';
}

export async function setUserState(env, user_id, state) {
  const now = Math.floor(Date.now() / 1000);
  return env.DB.prepare(`
    INSERT INTO user_states (user_id, state, updated_at) VALUES (?, ?, ?)
    ON CONFLICT(user_id) DO UPDATE SET state = excluded.state, updated_at = excluded.updated_at
  `).bind(user_id, state, now).run();
}

export async function clearUserState(env, user_id) {
  return env.DB.prepare('DELETE FROM user_states WHERE user_id = ?').bind(user_id).run();
}
