import { sendMessage, editMessageText, answerCallback, getChatMember } from './telegram.js';
import { getUser, createUser, updateUser, getUserState, setUserState, clearUserState } from './db.js';

const BAD_WORDS = ["فحش", "مادر", "کوس", "کیر", "جنده", "خارکسه", "حرومزاده", "بی ناموس", "سگ", "حرومی", "کونی", "کس"];

function getMainKeyboard(user_id) {
  return {
    inline_keyboard: [
      [{ text: "مای لونا😖", callback_data: `menu_my_luna_${user_id}` }],
      [{ text: "🏦 بانک", callback_data: `menu_bank_${user_id}` }],
      [{ text: "🐱 مزرعه گربه‌ها", callback_data: `menu_farm_${user_id}` }, { text: "⛏️ ماینر", callback_data: `menu_miner_${user_id}` }],
      [{ text: "لونا ارز ( بیزینس💶)", callback_data: `menu_exchange_${user_id}` }, { text: "🛒 سوپرمارکت", callback_data: `menu_shop_${user_id}` }],
      [{ text: "کارخونه فمبویا🍪", callback_data: `menu_factory_${user_id}` }, { text: "لونا فرند🎀", callback_data: `menu_luna_friend_${user_id}` }],
      [{ text: "🏙️ شهر فمبوی‌ها", callback_data: `menu_city_${user_id}` }, { text: "🐭 شکار موش", callback_data: `menu_mouse_${user_id}` }],
      [{ text: "🏆 لیدربرد", callback_data: `menu_leaderboard_${user_id}` }],
      [{ text: "➕ افزودن به گروه خودت", url: "https://t.me/LunaFMbot?startgroup=true" }]
    ]
  };
}

function getBackKeyboard(target, user_id) {
  return { inline_keyboard: [[{ text: "🔙 بازگشت", callback_data: `${target}_${user_id}` }]] };
}

function getJoinKeyboard() {
  return {
    inline_keyboard: [
      [{ text: "📢 عضویت در کانال", url: "https://t.me/Magic_playlist" }],
      [{ text: "✅ عضو شدم", callback_data: "check_join" }]
    ]
  };
}

async function isMember(env, user_id) {
  try {
    const m = await getChatMember(env, env.SPONSOR_CHANNEL, user_id);
    return m && ["member", "administrator", "creator"].includes(m.status);
  } catch { return false; }
}

function getXpBar(xp) {
  const cur = xp % 10;
  const filled = Math.min(4, Math.floor(cur / 2.5));
  const blocks = [];
  for (let i = 0; i < 4; i++) blocks.push(i < filled ? "●○○○" : "○○○○");
  return blocks.join(" | ");
}

async function processUserStats(env, user_id) {
  const user = await getUser(env, user_id);
  if (!user) return;
  const now = Math.floor(Date.now() / 1000);
  const minutes = Math.floor((now - user.last_hunger_update) / 60);
  if (minutes > 0) {
    const newHunger = Math.max(0, user.luna_hunger - minutes);
    await updateUser(env, user_id, { luna_hunger: newHunger, last_hunger_update: now });
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === 'GET' && url.pathname === '/') {
      return new Response('Luna Bot is Alive!', { status: 200 });
    }

    if (request.method === 'POST' && url.pathname === '/webhook') {
      try {
        const update = await request.json();
        await handleUpdate(env, update);
      } catch (e) {
        console.error(e);
      }
      return new Response('ok', { status: 200 });
    }

    return new Response('Not found', { status: 404 });
  },

  async scheduled(event, env) {
    await runBackgroundTasks(env);
  }
};

async function handleUpdate(env, update) {
  if (update.message) return handleMessage(env, update.message);
  if (update.callback_query) return handleCallback(env, update.callback_query);
}

async function handleMessage(env, msg) {
  const user_id = msg.from.id;
  const chat_id = msg.chat.id;
  const text = (msg.text || '').trim();
  const isPrivate = msg.chat.type === 'private';

  if (msg.chat.type === 'group' || msg.chat.type === 'supergroup') {
    const u = await getUser(env, user_id);
    if (u) await updateUser(env, user_id, { last_chat_id: chat_id });
  }

  if (text === '/start') {
    if (!(await isMember(env, user_id))) {
      return sendMessage(env, chat_id, 'لطفاً اول در کانال ما عضو شوید:', { reply_markup: getJoinKeyboard() });
    }
    if (isPrivate) {
      const welcome = "درود ! من لونام 😶\nمن یه فمبویم 👈👉\nاگه میخوای منو بشناسی منو باید بیاری تو گروهتون !\nآیدی من یعنی @LunaFMbot رو بده بهش و بگو منو عضو کنه^^\nاگه خودت مالکی کافیه بزنی رو دکمه زیر 👇";
      await sendMessage(env, chat_id, welcome, {
        reply_markup: { inline_keyboard: [[{ text: "➕ افزودن به گروه", url: "https://t.me/LunaFMbot?startgroup=true" }]] }
      });
    } else {
      await sendMessage(env, chat_id, "من لونام :) یه فمبوی بازیگوش👈👉 !\nاگه میخوای باهام ارتباط بگیری باید بلد باشی چطوری باهام رفتار کنی^^ و اگر نه باهات دوست نمیشم😶\nکافیه از /help استفاده کنی !");
      const user = await getUser(env, user_id);
      if (!user) {
        await sendMessage(env, chat_id, "س-سلام :) فکر کنم تو قراره صاحاب من باشی^^ اسم منو چی میزاری؟😶");
        await setUserState(env, user_id, 'waiting_for_name');
      } else {
        await sendMessage(env, chat_id, `خوش برگشتی ${user.name}! 🐱`, { reply_markup: getMainKeyboard(user_id) });
      }
    }
    return;
  }

  if (text === '/help' || text === 'راهنما' || text.toLowerCase() === 'help') {
    return sendMessage(env, chat_id, "🌙 راهنمای کامل لونا\n\nاز منوی زیر استفاده کن:", { reply_markup: getMainKeyboard(user_id) });
  }

  if (text === 'پنل' || text === 'مای لونا') {
    const user = await getUser(env, user_id);
    if (!user) return sendMessage(env, chat_id, "اول /start رو بزن.");
    await processUserStats(env, user_id);
    const u = await getUser(env, user_id);
    const xpBar = getXpBar(u.luna_xp);
    const totalCats = u.male_cats + u.female_cats + u.kittens;
    const panelText =
      `👤 <b>پنل شما</b>\n` +
      `📛 اسم لونا: <b>${u.name}</b>\n` +
      `👈👉 <b>سطح : ${u.luna_level}</b>  XP: ${xpBar}\n` +
      `🎂 سن لونا: ${u.luna_age} سال\n` +
      `💰 پوینت: <b>${u.luna_points}</b>\n` +
      `🪙 ارز: <b>${u.luna_coin}</b>\n` +
      `🍼 گشنگی: <b>${u.luna_hunger}٪</b>\n` +
      `🏙️ جمعیت: ${u.city_population} | خونه: ${u.city_houses}\n` +
      `🍪 پچ‌پچ: ${u.patch_patch} | کارخانه: لول ${u.factory_level}\n` +
      `🐱 تعداد کل گربه‌ها: ${totalCats} عدد`;
    return sendMessage(env, chat_id, panelText, { reply_markup: getMainKeyboard(user_id) });
  }

  const state = await getUserState(env, user_id);
  if (state === 'waiting_for_name' && text && !text.startsWith('/')) {
    if (!isPrivate) return;
    if (BAD_WORDS.some(b => text.toLowerCase().includes(b))) {
      return sendMessage(env, chat_id, "ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔");
    }
    const existing = await getUser(env, user_id);
    if (existing) {
      await clearUserState(env, user_id);
      return sendMessage(env, chat_id, "ثبت‌نام کردی!");
    }
    await createUser(env, user_id, text);
    await clearUserState(env, user_id);
    return sendMessage(env, chat_id, `وقتی گفت بگو یعنی الان اسمم <b>${text}</b> شده؟؟؟ چه باحاله🤗`, {
      reply_markup: getMainKeyboard(user_id)
    });
  }
}

async function handleCallback(env, cb) {
  const data = cb.data || '';
  const user_id = cb.from.id;
  const chat_id = cb.message.chat.id;
  const message_id = cb.message.message_id;

  if (data === 'check_join') {
    if (await isMember(env, user_id)) {
      return editMessageText(env, chat_id, message_id, "✅ عضو شدی! حالا /start رو بزن.");
    }
    return answerCallback(env, cb.id, "❌ هنوز عضو نشدی!", true);
  }

  if (data.startsWith('menu_main_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    await clearUserState(env, user_id);
    return editMessageText(env, chat_id, message_id, "منوی اصلی:", { reply_markup: getMainKeyboard(owner) });
  }

  if (data.startsWith('menu_my_luna_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const u = await getUser(env, owner);
    if (!u) return answerCallback(env, cb.id, "اول /start بزن.", true);
    await processUserStats(env, owner);
    const user = await getUser(env, owner);
    const xpBar = getXpBar(user.luna_xp);
    const totalCats = user.male_cats + user.female_cats + user.kittens;
    const text =
      `😖 <b>مای لونا</b>\n\n` +
      `📛 <b>اسم لونا:</b> ${user.name}\n` +
      `👈👉 <b>سطح : ${user.luna_level}</b>  XP: ${xpBar}\n` +
      `🎂 <b>سن:</b> ${user.luna_age} سال\n` +
      `💰 <b>لونا پوینت:</b> ${user.luna_points}\n` +
      `🍼 <b>گشنگی:</b> ${user.luna_hunger}٪\n` +
      `🐱 <b>تعداد کل گربه‌ها:</b> ${totalCats} عدد\n`;
    const kb = {
      inline_keyboard: [
        [{ text: "یخچال 🧊", callback_data: `my_luna_fridge_${owner}` }, { text: "غذا دادن به لونا 🍽️", callback_data: `my_luna_feed_${owner}` }],
        [{ text: "هدیه غذا به دوستات 🎁", callback_data: `my_luna_gift_food_${owner}` }, { text: "تغییر اسم (۵۰ پوینت) 📝", callback_data: `my_luna_change_name_${owner}` }],
        [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}` }]
      ]
    };
    return editMessageText(env, chat_id, message_id, text, { reply_markup: kb });
  }

  return answerCallback(env, cb.id, "این بخش هنوز پیاده‌سازی نشده!", true);
}

async function runBackgroundTasks(env) {
  console.log('Cron running...');
}
