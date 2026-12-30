export async function tg(env, method, payload) {
  try {
    const res = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!data.ok) {
      console.error(`tg [${method}] failed:`, data.error_code, data.description);
    }
    return data;
  } catch (e) {
    console.error(`tg [${method}] network error:`, e);
    return { ok: false, error: String(e) };
  }
}

export async function sendMessage(env, chat_id, text, extra = {}) {
  return tg(env, 'sendMessage', { parse_mode: 'HTML', ...extra, chat_id, text });
}

export async function editMessageText(env, chat_id, message_id, text, extra = {}) {
  const res = await tg(env, 'editMessageText', { parse_mode: 'HTML', ...extra, chat_id, message_id, text });
  if (!res.ok && res.description && res.description.includes('message is not modified')) {
    return { ok: true, result: null };
  }
  return res;
}

export async function editMessageCaption(env, chat_id, message_id, caption, extra = {}) {
  const res = await tg(env, 'editMessageCaption', { parse_mode: 'HTML', ...extra, chat_id, message_id, caption });
  if (!res.ok && res.description && res.description.includes('message is not modified')) {
    return { ok: true, result: null };
  }
  return res;
}

export async function answerCallback(env, callback_query_id, text = '', show_alert = false) {
  return tg(env, 'answerCallbackQuery', { callback_query_id, text, show_alert });
}

export async function sendPhoto(env, chat_id, photo, caption, extra = {}) {
  return tg(env, 'sendPhoto', { parse_mode: 'HTML', ...extra, chat_id, photo, caption });
}

export async function getChatMember(env, chat_id, user_id) {
  const res = await tg(env, 'getChatMember', { chat_id, user_id });
  if (!res.ok) {
    console.error('getChatMember failed:', res.description);
    return null;
  }
  return res.result;
}

export async function deleteMessage(env, chat_id, message_id) {
  return tg(env, 'deleteMessage', { chat_id, message_id });
}

export async function forwardMessage(env, chat_id, from_chat_id, message_id) {
  return tg(env, 'forwardMessage', { chat_id, from_chat_id, message_id });
}
