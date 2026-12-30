
export async function getUser(env, user_id) {
  return env.DB.prepare('SELECT * FROM users WHERE user_id = ?').bind(user_id).first();
}

export async function createUser(env, user_id, name) {
  const now = Math.floor(Date.now() / 1000);
  return env.DB.prepare(`
    INSERT INTO users (user_id, name, last_hunger_update, last_city_rent)
    VALUES (?, ?, ?, ?)
  `).bind(user_id, name, now, now).run();
}

export async function updateUser(env, user_id, fields) {
  const keys = Object.keys(fields);
  const sets = keys.map(k => `${k} = ?`).join(', ');
  const values = keys.map(k => fields[k]);
  return env.DB.prepare(`UPDATE users SET ${sets} WHERE user_id = ?`)
    .bind(...values, user_id).run();
}

export async function incrementUser(env, user_id, fields) {
  const keys = Object.keys(fields);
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
