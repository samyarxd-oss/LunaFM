export async function tg(env, method, payload) {
  const res = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  return res.json();
}

export async function sendMessage(env, chat_id, text, extra = {}) {
  return tg(env, 'sendMessage', {
    chat_id,
    text,
    parse_mode: 'HTML',
    ...extra
  });
}

export async function editMessageText(env, chat_id, message_id, text, extra = {}) {
  return tg(env, 'editMessageText', {
    chat_id,
    message_id,
    text,
    parse_mode: 'HTML',
    ...extra
  });
}

export async function editMessageCaption(env, chat_id, message_id, caption, extra = {}) {
  return tg(env, 'editMessageCaption', {
    chat_id,
    message_id,
    caption,
    parse_mode: 'HTML',
    ...extra
  });
}

export async function answerCallback(env, callback_query_id, text = '', show_alert = false) {
  return tg(env, 'answerCallbackQuery', {
    callback_query_id,
    text,
    show_alert
  });
}

export async function sendPhoto(env, chat_id, photo, caption, extra = {}) {
  return tg(env, 'sendPhoto', {
    chat_id,
    photo,
    caption,
    parse_mode: 'HTML',
    ...extra
  });
}

export async function getChatMember(env, chat_id, user_id) {
  const res = await tg(env, 'getChatMember', { chat_id, user_id });
  return res.ok ? res.result : null;
}

export async function deleteMessage(env, chat_id, message_id) {
  return tg(env, 'deleteMessage', { chat_id, message_id });
}

export async function forwardMessage(env, chat_id, from_chat_id, message_id) {
  return tg(env, 'forwardMessage', { chat_id, from_chat_id, message_id });
}
