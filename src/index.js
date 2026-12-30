import { tg, sendMessage, editMessageText, editMessageCaption, answerCallback, getChatMember, sendPhoto, deleteMessage } from './telegram.js';
import { getUser, createUser, updateUser, incrementUser, getUserState, setUserState, clearUserState } from './db.js';

const BAD_WORDS = ["فحش", "مادر", "کوس", "کیر", "جنده", "خارکسه", "حرومزاده", "بی ناموس", "سگ", "حرومی", "کونی", "کس"];
const ADMINS = [8222258608, 8871307379, 8819768041];
let LUNA_COIN_PRICE = 5.0;

const BANK_LEVELS = {1: {cap: 50, upgrade_cost: 25}, 2: {cap: 100, upgrade_cost: 50}, 3: {cap: 200, upgrade_cost: 100}, 4: {cap: 400, upgrade_cost: 200}, 5: {cap: 5000, upgrade_cost: 0}};
const BANK_TAX = 0.05;

function getBankCap(level) { return (BANK_LEVELS[level] || BANK_LEVELS[1]).cap; }
function nowSec() { return Math.floor(Date.now() / 1000); }

function getMainKeyboard(user_id) {
  return {
    inline_keyboard: [
      [{ text: "مای لونا😖", callback_data: `menu_my_luna_${user_id}`, style: "primary" }],
      [{ text: "🏦 بانک", callback_data: `menu_bank_${user_id}`, style: "primary" }],
      [{ text: "🐱 مزرعه گربه‌ها", callback_data: `menu_farm_${user_id}`, style: "success" }, { text: "⛏️ ماینر", callback_data: `menu_miner_${user_id}`, style: "success" }],
      [{ text: "لونا ارز ( بیزینس💶)", callback_data: `menu_exchange_${user_id}`, style: "primary" }, { text: "🛒 سوپرمارکت", callback_data: `menu_shop_${user_id}`, style: "success" }],
      [{ text: "کارخونه فمبویا🍪", callback_data: `menu_factory_${user_id}`, style: "success" }, { text: "لونا فرند🎀", callback_data: `menu_luna_friend_${user_id}`, style: "primary" }],
      [{ text: "🏙️ شهر فمبوی‌ها", callback_data: `menu_city_${user_id}`, style: "primary" }, { text: "🐭 شکار موش", callback_data: `menu_mouse_${user_id}`, style: "success" }],
      [{ text: "🏆 لیدربرد", callback_data: `menu_leaderboard_${user_id}`, style: "primary" }],
      [{ text: "➕ افزودن به گروه خودت", url: "https://t.me/LunaFMbot?startgroup=true", style: "success" }]
    ]
  };
}

function getBackKeyboard(target, user_id) {
  return { inline_keyboard: [[{ text: "🔙 بازگشت", callback_data: `${target}_${user_id}`, style: "success" }]] };
}

function getJoinKeyboard() {
  return {
    inline_keyboard: [
      [{ text: "📢 عضویت در کانال", url: "https://t.me/Magic_playlist", style: "primary" }],
      [{ text: "✅ عضو شدم", callback_data: "check_join", style: "success" }]
    ]
  };
}

function getAdminKeyboard() {
  return {
    inline_keyboard: [
      [{ text: "📢 پیام همگانی", callback_data: "admin_broadcast_help", style: "primary" }],
      [{ text: "📊 آمار ربات", callback_data: "admin_stats", style: "primary" }],
      [{ text: "💰 راهنمای شارژ", callback_data: "admin_charge_help", style: "success" }]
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

function getMentionHtml(name, user_id) {
  const safe = name || "کاربر";
  return `<a href="tg://user?id=${user_id}">${safe}</a>`;
}

async function processUserStats(env, user_id) {
  const user = await getUser(env, user_id);
  if (!user) return;
  const now = nowSec();
  const minutes = Math.floor((now - (user.last_hunger_update || now)) / 60);
  if (minutes > 0) {
    const newHunger = Math.max(0, (user.luna_hunger || 100) - minutes);
    await updateUser(env, user_id, { luna_hunger: newHunger, last_hunger_update: now });
  }
}

async function addXpAndCheckLevel(env, user_id, xp_amount) {
  const user = await getUser(env, user_id);
  if (!user) return;
  const new_xp = (user.luna_xp || 0) + xp_amount;
  const new_level = Math.floor(new_xp / 10);
  let new_age = 2 + Math.floor(new_level / 2);
  let final_level = new_level;
  if (new_age >= 90) { new_age = 90; final_level = 180; }
  if (new_age >= 10 && !user.city_10_bonus) {
    await updateUser(env, user_id, { luna_points: (user.luna_points || 0) + 1000, city_10_bonus: 1 });
    try {
      await sendMessage(env, user_id, "🎉 <b>شهر فمبوی‌ها برات باز شد✅️</b>\nلونا به ۱۰ سالگی رسید و ۱۰۰۰ لونا پوینت هدیه گرفت!");
    } catch {}
  }
  await updateUser(env, user_id, { luna_xp: new_xp, luna_level: final_level, luna_age: new_age });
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
      } catch (e) { console.error(e); }
      return new Response('ok', { status: 200 });
    }
    return new Response('Not found', { status: 404 });
  },
  async scheduled(event, env) {
    await runBackgroundTasks(env);
  }
};
async function handleUpdate(env, update) {
  try {
    if (update.message) return handleMessage(env, update.message);
    if (update.callback_query) return handleCallback(env, update.callback_query);
  } catch (e) {
    console.error('handleUpdate error:', e);
    if (update.callback_query) {
      try { await answerCallback(env, update.callback_query.id, `❌ خطا: ${e.message}`, true); } catch {}
    }
  }
}
async function handleMessage(env, msg) {
  const user_id = msg.from.id;
  const chat_id = msg.chat.id;
  const text = (msg.text || '').trim();
  const lower = text.toLowerCase();
  const isPrivate = msg.chat.type === 'private';
const state = await getUserState(env, user_id);
if (state === 'waiting_for_name' && text && !text.startsWith('/')) {
  if (BAD_WORDS.some(b => lower.includes(b))) {
    return sendMessage(env, chat_id, "ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔");
  }
  const existing = await getUser(env, user_id);
  if (existing) {
    await clearUserState(env, user_id);
    return sendMessage(env, chat_id, "ثبت‌نام کردی!");
  }
  await createUser(env, user_id, text);
  await clearUserState(env, user_id);
  return sendMessage(env, chat_id, `وقتی گفت بگو یعنی الان اسمم <b>${text}</b> شده؟؟؟ چه باحاله🤗`, { reply_markup: getMainKeyboard(user_id) });
}

if (state === 'waiting_for_new_name' && text && !text.startsWith('/')) {
  const new_name = text.trim();
  if (new_name.split(/\s+/).length > 10) return sendMessage(env, chat_id, "❌ اسم نباید بیشتر از ۱۰ کلمه باشه!");
  if (BAD_WORDS.some(b => new_name.toLowerCase().includes(b))) {
    return sendMessage(env, chat_id, "ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔");
  }
  const user = await getUser(env, user_id);
  if ((user.luna_points || 0) < 50) {
    await clearUserState(env, user_id);
    return sendMessage(env, chat_id, "❌ پوینت کافی نداری! (نیاز: ۵۰)", { reply_markup: getBackKeyboard("menu_my_luna", user_id) });
  }
  await updateUser(env, user_id, { name: new_name, luna_points: (user.luna_points || 0) - 50 });
  await env.DB.prepare('UPDATE friends SET friend_name = ? WHERE friend_id = ?').bind(new_name, user_id).run();
  await clearUserState(env, user_id);
  return sendMessage(env, chat_id, `✅ اسم لونا با موفقیت به <b>${new_name}</b> تغییر کرد! (۵۰ پوینت کسر شد)`, { reply_markup: getMainKeyboard(user_id) });
}
  if (msg.chat.type === 'group' || msg.chat.type === 'supergroup') {
    const u = await getUser(env, user_id);
    if (u) await updateUser(env, user_id, { last_chat_id: chat_id });
  }

  if (text === '/start' || lower.startsWith('/start@')) {
    if (!(await isMember(env, user_id))) {
      return sendMessage(env, chat_id, 'لطفاً اول در کانال ما عضو شوید:', { reply_markup: getJoinKeyboard() });
    }
    if (isPrivate) {
      const welcome = "درود ! من لونام 😶\nمن یه فمبویم 👈👉\nاگه میخوای منو بشناسی منو باید بیاری تو گروهتون !\nآیدی من یعنی @LunaFMbot رو بده بهش و بگو منو عضو کنه^^\nاگه خودت مالکی کافیه بزنی رو دکمه زیر 👇";
      await sendMessage(env, chat_id, welcome, {
        reply_markup: { inline_keyboard: [[{ text: "➕ افزودن به گروه", url: "https://t.me/LunaFMbot?startgroup=true", style: "success" }]] }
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

  if (text === '/admin' && ADMINS.includes(user_id)) {
    return sendMessage(env, chat_id, "👑 <b>پنل مدیریت مخفی</b>\nاز دکمه‌های زیر استفاده کنید:", { reply_markup: getAdminKeyboard() });
  }

  if (text === '/help' || lower === 'راهنما' || lower === 'help') {
    const helpText =
      "🌙 <b>راهنمای کامل لونا</b>\n\n" +
      "<b>دستورات متنی:</b>\n" +
      "`لونا` / `لونا پوینت`: گرفتن پوینت\n" +
      "`ناز`: نوازش لونا (۱ تا ۲۰ پوینت)\n" +
      "`پنل` / `مای لونا`: دیدن وضعیت\n" +
      "`لونا فایت [عدد]`: شروع شرط‌بندی\n" +
      "`دوست شو`: دوست شدن (با ریپلای)\n" +
      "`هدیه تدی/گیفت/ستاره`: هدیه دادن (با ریپلای)\n" +
      "`دزدی`: دزدی از کاربر (با ریپلای، ۱ تا ۲۰ پوینت)\n" +
      "`انتقال [عدد]`: انتقال پوینت (با ریپلای)\n" +
      "`واریز بانک [مبلغ]` / `برداشت بانک [مبلغ]`\n" +
      "`خرید کارخانه` / `فروش بیسکوئیت [عدد]` / `خرید پچ پچ`\n\n" +
      "از منوی زیر هم می‌تونی استفاده کنی:";
    return sendMessage(env, chat_id, helpText, { reply_markup: getMainKeyboard(user_id) });
  }

  if (text === 'پنل' || text === 'مای لونا') {
    const user = await getUser(env, user_id);
    if (!user) return sendMessage(env, chat_id, "اول /start رو بزن.");
    await processUserStats(env, user_id);
    const u = await getUser(env, user_id);
    if ((u.luna_age || 2) >= 10 && !u.city_10_bonus) {
      await updateUser(env, user_id, { luna_points: (u.luna_points || 0) + 1000, city_10_bonus: 1 });
      await sendMessage(env, chat_id, "🎉 <b>شهر فمبوی‌ها برات باز شد✅️</b>\nلونا به ۱۰ سالگی رسید و ۱۰۰۰ لونا پوینت هدیه گرفت!");
    }
    const u2 = await getUser(env, user_id);
    const xpBar = getXpBar(u2.luna_xp || 0);
    const totalCats = (u2.male_cats || 0) + (u2.female_cats || 0) + (u2.kittens || 0);
    const panelText =
      `👤 <b>پنل شما</b>\n` +
      `📛 اسم لونا: <b>${u2.name}</b>\n` +
      `👈👉 <b>سطح : ${u2.luna_level}</b>  XP: ${xpBar}\n` +
      `🎂 سن لونا: ${u2.luna_age} سال\n` +
      `💰 پوینت: <b>${u2.luna_points}</b>\n` +
      `🪙 ارز: <b>${u2.luna_coin}</b>\n` +
      `🍼 گشنگی: <b>${u2.luna_hunger}٪</b>\n` +
      `🏙️ جمعیت: ${u2.city_population} | خونه: ${u2.city_houses}\n` +
      `🍪 پچ‌پچ: ${u2.patch_patch} | کارخانه: لول ${u2.factory_level}\n` +
      `🐱 تعداد کل گربه‌ها: ${totalCats} عدد`;
    return sendMessage(env, chat_id, panelText, { reply_markup: getMainKeyboard(user_id) });
  }

  if (lower === 'لونا' || lower === 'لونا پوینت' || text === '/luna') {
    return lunaResponse(env, msg);
  }

  if (lower === 'ناز') {
    const user = await getUser(env, user_id);
    if (!user) return sendMessage(env, chat_id, "❌ اول /start بزن تا باهام آشنا بشی!");
    const last_pet = user.last_luna_pet || 0;
    if (nowSec() - last_pet < 60) {
      return sendMessage(env, chat_id, `😖 هنوز خستم! ${60 - (nowSec() - last_pet)} ثانیه دیگه دوباره نازم کن...`);
    }
    const earned = Math.floor(Math.random() * 20) + 1;
    await updateUser(env, user_id, { luna_points: (user.luna_points || 0) + earned, last_luna_pet: nowSec() });
    await addXpAndCheckLevel(env, user_id, 1);
    return sendMessage(env, chat_id, `م-مرسی نازم کردی😖:) بیا این <b>${earned}</b> لونا پوینت مال تو 🐈‍⬛️`);
  }

  if (lower.startsWith('لونا فایت ')) {
    if (isPrivate) return sendMessage(env, chat_id, "❌ فایت فقط توی گروه‌ها انجام میشه!");
    const m = text.match(/\d+/);
    if (!m) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `لونا فایت 1000`");
    const amount = parseInt(m[0]);
    if (amount <= 0) return sendMessage(env, chat_id, "❌ مقدار شرط باید بیشتر از صفر باشه.");
    const user = await getUser(env, user_id);
    if (!user) return sendMessage(env, chat_id, "❌ اول /start بزن.");
    if ((user.luna_points || 0) < amount) return sendMessage(env, chat_id, `❌ پوینت کافی نداری! موجودی: ${user.luna_points}`);
    await env.DB.prepare(`UPDATE fights SET status = 'expired' WHERE chat_id = ? AND status = 'waiting' AND created_at < ?`).bind(chat_id, nowSec() - 300).run();
    const fight_id = String(nowSec());
    await env.DB.prepare(`INSERT INTO fights (fight_id, starter_id, starter_name, amount, status, chat_id, created_at) VALUES (?, ?, ?, ?, 'waiting', ?, ?)`)
      .bind(fight_id, user_id, user.name, amount, chat_id, nowSec()).run();
    const mention = getMentionHtml(user.name, user_id);
    return sendMessage(env, chat_id, `⚔️ <b>لونا فایت شروع شد!</b>\nشرط: <b>${amount} لونا پوینت</b>\nچه کسی جرات داره با ${mention} بجنگه؟! 👇`, {
      reply_markup: { inline_keyboard: [[{ text: "🥊 من می‌جنگم!", callback_data: `fight_join_${fight_id}`, style: "success" }]] }
    });
  }

  if (lower === 'دزدی') {
    if (isPrivate) return sendMessage(env, chat_id, "❌ دزدی فقط توی گروه‌ها انجام میشه!");
    if (!msg.reply_to_message) return sendMessage(env, chat_id, "❌ روی پیام کسی که می‌خوای ازش دزدی کنی ریپلای کن!");
    const thief_id = user_id;
    const victim_id = msg.reply_to_message.from.id;
    if (thief_id === victim_id) return sendMessage(env, chat_id, "❌ نمیتونی از خودت دزدی کنی! 😅");
    const thief = await getUser(env, thief_id);
    const victim = await getUser(env, victim_id);
    if (!thief) return sendMessage(env, chat_id, "❌ اول /start بزن.");
    if (!victim) return sendMessage(env, chat_id, "❌ این کاربر توی ربات ثبت‌نام نکرده!");
    const last_steal = thief.last_steal_time || 0;
    if (nowSec() - last_steal < 3600) {
      return sendMessage(env, chat_id, `⏰ هنوز ${Math.floor((3600 - (nowSec() - last_steal)) / 60)} دقیقه تا دزدی بعدی مونده!`);
    }
    let steal_amount = Math.floor(Math.random() * 20) + 1;
    const victim_points = victim.luna_points || 0;
    if (victim_points <= 0) {
      await updateUser(env, thief_id, { last_steal_time: nowSec() });
      return sendMessage(env, chat_id, "❌ طرف هیچ پوینتی توی جیبش نداره که دزدی کنی! 😅");
    }
    if (victim_points < steal_amount) steal_amount = victim_points;
    await updateUser(env, victim_id, { luna_points: victim_points - steal_amount });
    await updateUser(env, thief_id, { luna_points: (thief.luna_points || 0) + steal_amount, last_steal_time: nowSec() });
    const mention = getMentionHtml(victim.name, victim_id);
    return sendMessage(env, chat_id, `دزدی با موفقیت انجام شد😼 <b>${steal_amount}</b> لونا پوینت از ${mention} دزدیدیم🥷`);
  }

  if (lower.startsWith('انتقال ')) {
    if (lower.startsWith('انتقال خزانه')) return;
    if (isPrivate) return sendMessage(env, chat_id, "❌ انتقال پوینت فقط توی گروه‌ها انجام میشه!");
    if (!msg.reply_to_message) return sendMessage(env, chat_id, "❌ روی پیام کسی که می‌خوای بهش پوینت بدی ریپلای کن!");
    const m = text.match(/\d+/);
    if (!m) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `انتقال 100` (با ریپلای)");
    const amount = parseInt(m[0]);
    if (amount <= 0) return sendMessage(env, chat_id, "❌ مقدار باید بیشتر از صفر باشه!");
    const sender = await getUser(env, user_id);
    const receiver_id = msg.reply_to_message.from.id;
    if (user_id === receiver_id) return sendMessage(env, chat_id, "❌ نمیتونی به خودت پوینت بدی! 😅");
    const receiver = await getUser(env, receiver_id);
    if (!sender) return sendMessage(env, chat_id, "❌ اول /start بزن.");
    if (!receiver) return sendMessage(env, chat_id, "❌ این کاربر توی ربات ثبت‌نام نکرده!");
    if ((sender.luna_points || 0) < amount) return sendMessage(env, chat_id, `❌ پوینت کافی نداری! موجودی: ${sender.luna_points || 0}`);
    await updateUser(env, user_id, { luna_points: (sender.luna_points || 0) - amount });
    await updateUser(env, receiver_id, { luna_points: (receiver.luna_points || 0) + amount });
    return sendMessage(env, chat_id, `💸 <b>انتقال انجام شد!</b>\n${getMentionHtml(sender.name, user_id)} <b>${amount}</b> لونا پوینت به ${getMentionHtml(receiver.name, receiver_id)} داد! 🎀`);
  }

  if (lower === 'دوست شو') {
    if (isPrivate) return sendMessage(env, chat_id, "❌ دوست شدن فقط توی گروه‌ها انجام میشه!");
    if (!msg.reply_to_message) return sendMessage(env, chat_id, "❌ روی پیام کسی که می‌خوای باهاش دوست بشی ریپلای کن.");
    const target_id = msg.reply_to_message.from.id;
    if (user_id === target_id) return sendMessage(env, chat_id, "❌ نمیتونی با خودت دوست بشی!");
    const sender = await getUser(env, user_id);
    const target = await getUser(env, target_id);
    if (!sender || !target) return sendMessage(env, chat_id, "❌ هر دو کاربر باید توی ربات ثبت‌نام کرده باشن.");
    const existing = await env.DB.prepare('SELECT * FROM friends WHERE user_id = ? AND friend_id = ?').bind(user_id, target_id).first();
    if (existing) return sendMessage(env, chat_id, "❌ شما قبلاً با این شخص دوست شدید!");
    await env.DB.prepare('INSERT INTO friends (user_id, friend_id, friend_name) VALUES (?, ?, ?)').bind(user_id, target_id, target.name).run();
    await env.DB.prepare('INSERT INTO friends (user_id, friend_id, friend_name) VALUES (?, ?, ?)').bind(target_id, user_id, sender.name).run();
    return sendMessage(env, chat_id, `🎀 <b>دوستی جدید!</b>\n${getMentionHtml(sender.name, user_id)} و ${getMentionHtml(target.name, target_id)} حالا با هم دوست شدن! .✦ ݁˖`);
  }

  if (lower.startsWith('هدیه ')) {
    if (isPrivate) return sendMessage(env, chat_id, "❌ هدیه دادن فقط توی گروه‌ها انجام میشه!");
    const parts = text.split(/\s+/);
    if (parts.length < 2) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `هدیه تدی`");
    const gift_name = parts[1];
    if (!msg.reply_to_message) return sendMessage(env, chat_id, "❌ لطفاً روی پیام کاربر ریپلای کن.");
    const target_id = msg.reply_to_message.from.id;
    if (user_id === target_id) return sendMessage(env, chat_id, "❌ نمیتونی به خودت هدیه بدی!");
    const gift_prices = {"پچ‌پچ": 10, "تدی": 50, "گیفت": 100, "ستاره": 300};
    const gift_emojis = {"پچ‌پچ": "🍪", "تدی": "🧸", "گیفت": "🎁", "ستاره": "⭐️"};
    if (!gift_prices[gift_name]) return sendMessage(env, chat_id, "❌ هدیه نامعتبر! هدیه‌های موجود: پچ‌پچ، تدی، گیفت، ستاره");
    const price = gift_prices[gift_name];
    const sender = await getUser(env, user_id);
    const target = await getUser(env, target_id);
    if (!sender || !target) return sendMessage(env, chat_id, "❌ هر دو کاربر باید توی ربات ثبت‌نام کرده باشن.");
    if ((sender.luna_points || 0) < price) return sendMessage(env, chat_id, `❌ پوینت کافی نداری! (نیاز: ${price})`);
    await updateUser(env, user_id, { luna_points: (sender.luna_points || 0) - price });
    if (gift_name === "پچ‌پچ") {
      await updateUser(env, target_id, { patch_patch: (target.patch_patch || 0) + 1 });
    } else {
      await env.DB.prepare('INSERT INTO collection (user_id, name, sender_name, sender_id, created_at) VALUES (?, ?, ?, ?, ?)')
        .bind(target_id, gift_emojis[gift_name], sender.name, user_id, nowSec()).run();
    }
    return sendMessage(env, chat_id, `🎁 <b>هدیه ارسال شد!</b>\n${getMentionHtml(sender.name, user_id)} یک ${gift_emojis[gift_name]} برای ${getMentionHtml(target.name, target_id)} فرستاد! .✦ ݁˖`);
  }

  if (lower.startsWith('واریز بانک ')) {
    const m = text.match(/\d+/);
    if (!m) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `واریز بانک 100`");
    const amount = parseInt(m[0]);
    if (amount <= 0) return sendMessage(env, chat_id, "❌ مقدار باید بیشتر از صفر باشه!");
    const user = await getUser(env, user_id);
    if (!user) return sendMessage(env, chat_id, "❌ اول /start بزن.");
    const cap = getBankCap(user.bank_level || 1);
    const tax = Math.floor(amount * BANK_TAX);
    const net = amount - tax;
    if ((user.bank_balance || 0) + net > cap) return sendMessage(env, chat_id, `❌ سقف بانک شما ${cap} پوینته! (موجودی فعلی: ${user.bank_balance || 0})`);
    if ((user.luna_points || 0) < amount) return sendMessage(env, chat_id, `❌ پوینت کافی نداری! موجودی: ${user.luna_points || 0}`);
    await updateUser(env, user_id, { luna_points: (user.luna_points || 0) - amount, bank_balance: (user.bank_balance || 0) + net });
    return sendMessage(env, chat_id, `✅ <b>واریز موفق!</b>\n💰 مبلغ: ${amount}\n💸 مالیات: ${tax} (${Math.round(BANK_TAX * 100)}٪)\n💳 واریز شده به بانک: <b>${net}</b>\n🏦 موجودی بانک: <b>${(user.bank_balance || 0) + net}</b> / ${cap}`);
  }

  if (lower.startsWith('برداشت بانک ')) {
    const m = text.match(/\d+/);
    if (!m) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `برداشت بانک 100`");
    const amount = parseInt(m[0]);
    if (amount <= 0) return sendMessage(env, chat_id, "❌ مقدار باید بیشتر از صفر باشه!");
    const user = await getUser(env, user_id);
    if (!user) return sendMessage(env, chat_id, "❌ اول /start بزن.");
    if ((user.bank_balance || 0) < amount) return sendMessage(env, chat_id, `❌ موجودی بانک کافی نیست! موجودی: ${user.bank_balance || 0}`);
    const tax = Math.floor(amount * BANK_TAX);
    const net = amount - tax;
    await updateUser(env, user_id, { luna_points: (user.luna_points || 0) + net, bank_balance: (user.bank_balance || 0) - amount });
    return sendMessage(env, chat_id, `✅ <b>برداشت موفق!</b>\n💰 مبلغ: ${amount}\n💸 مالیات: ${tax} (${Math.round(BANK_TAX * 100)}٪)\n💳 به موجودی اضافه شد: <b>${net}</b>\n🏦 موجودی بانک: <b>${(user.bank_balance || 0) - amount}</b>`);
  }

  if (text.startsWith('/send') && ADMINS.includes(user_id)) {
    const content = text.replace('/send', '').trim();
    const all_users = await env.DB.prepare('SELECT user_id FROM users WHERE is_blocked = 0').all();
    let success = 0, failed = 0;
    for (const u of all_users.results) {
      try {
        if (msg.reply_to_message) {
          await tg(env, 'forwardMessage', { chat_id: u.user_id, from_chat_id: chat_id, message_id: msg.reply_to_message.message_id });
        } else if (content) {
          await sendMessage(env, u.user_id, content);
        }
        success++;
        await new Promise(r => setTimeout(r, 50));
      } catch { failed++; }
    }
    return sendMessage(env, chat_id, `✅ <b>ارسال تمام شد!</b>\nموفق: ${success}\nناموفق: ${failed}`);
  }

  if ((lower.startsWith('شارژ پوینت ') || lower.startsWith('+ شارژ پوینت ')) && ADMINS.includes(user_id)) {
    const nums = text.match(/\d+/g);
    if (!nums) return sendMessage(env, chat_id, "❌ مثال: `+ شارژ پوینت 500`");
    const amount = parseInt(nums[0]);
    let target_uid;
    if (msg.reply_to_message) target_uid = msg.reply_to_message.from.id;
    else if (nums.length > 1) target_uid = parseInt(nums[nums.length - 1]);
    else return sendMessage(env, chat_id, "❌ کاربر رو مشخص کن (ریپلای یا آیدی).");
    const target_user = await getUser(env, target_uid);
    if (!target_user) return sendMessage(env, chat_id, "❌ کاربر پیدا نشد!");
    await updateUser(env, target_uid, { luna_points: (target_user.luna_points || 0) + amount });
    return sendMessage(env, chat_id, `✅ ${amount} لونا پوینت به ${target_user.name} اضافه شد.`);
  }

  if ((lower.startsWith('کسر پوینت ') || lower.startsWith('- کسر پوینت ')) && ADMINS.includes(user_id)) {
    const nums = text.match(/\d+/g);
    if (!nums) return sendMessage(env, chat_id, "❌ مثال: `- کسر پوینت 500`");
    const amount = parseInt(nums[0]);
    let target_uid;
    if (msg.reply_to_message) target_uid = msg.reply_to_message.from.id;
    else if (nums.length > 1) target_uid = parseInt(nums[nums.length - 1]);
    else return sendMessage(env, chat_id, "❌ کاربر رو مشخص کن.");
    const target_user = await getUser(env, target_uid);
    if (!target_user) return sendMessage(env, chat_id, "❌ کاربر پیدا نشد!");
    if ((target_user.luna_points || 0) < amount) return sendMessage(env, chat_id, "❌ موجودی کاربر کافی نیست!");
    await updateUser(env, target_uid, { luna_points: (target_user.luna_points || 0) - amount });
    return sendMessage(env, chat_id, `✅ ${amount} لونا پوینت از ${target_user.name} کسر شد.`);
  }

  if (lower === 'خرید کارخانه') {
    const user = await getUser(env, user_id);
    if ((user.luna_points || 0) >= 1500) {
      await updateUser(env, user_id, { luna_points: (user.luna_points || 0) - 1500, factory_level: 1 });
      return sendMessage(env, chat_id, "✅ کارخانه خریداری شد!", { reply_markup: getMainKeyboard(user_id) });
    }
    return sendMessage(env, chat_id, "❌ پوینت کمه!", { reply_markup: getMainKeyboard(user_id) });
  }

  if (lower.startsWith('فروش بیسکوئیت ')) {
    const m = text.match(/\d+/);
    if (!m) return sendMessage(env, chat_id, "❌ مثال: `فروش بیسکوئیت 10`");
    const amount = parseInt(m[0]);
    const user = await getUser(env, user_id);
    if ((user.patch_patch || 0) >= amount) {
      const earned = amount * 5;
      await updateUser(env, user_id, { luna_points: (user.luna_points || 0) + earned, patch_patch: (user.patch_patch || 0) - amount });
      return sendMessage(env, chat_id, `✅ ${amount} پچ‌پچ فروختی و ${earned} پوینت گرفتی!`);
    }
    return sendMessage(env, chat_id, "❌ پچ‌پچ کمه!");
  }

  if (lower === 'خرید پچ پچ') {
    const user = await getUser(env, user_id);
    if ((user.luna_points || 0) >= 10) {
      await updateUser(env, user_id, { luna_points: (user.luna_points || 0) - 10, patch_patch: (user.patch_patch || 0) + 1 });
      return sendMessage(env, chat_id, "✅ پچ‌پچ خریداری شد!", { reply_markup: getMainKeyboard(user_id) });
    }
    return sendMessage(env, chat_id, "❌ پوینت کمه!", { reply_markup: getMainKeyboard(user_id) });
  }

  if (text === '/run.py') {
  const now = new Date();
  return sendMessage(env, chat_id, `Active ${now.toTimeString().slice(0,5)} ، ${now.toISOString().slice(0,10)} ✅️\npanel ? send /admin`);
  }
}
    async function lunaResponse(env, msg) {
  const user_id = msg.from.id;
  const chat_id = msg.chat.id;
async function handleMessage(env, msg) {
  try {
    const user_id = msg.from.id;
    const chat_id = msg.chat.id;
    const text = (msg.text || '').trim();
    const lower = text.toLowerCase();
    const isPrivate = msg.chat.type === 'private';

    // === ثبت‌نام و تغییر اسم (اول از همه) ===
    const state = await getUserState(env, user_id);
    if (state === 'waiting_for_name' && text && !text.startsWith('/')) {
      if (BAD_WORDS.some(b => lower.includes(b))) {
        return sendMessage(env, chat_id, "ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔");
      }
      const existing = await getUser(env, user_id);
      if (existing) {
        await clearUserState(env, user_id);
        return sendMessage(env, chat_id, "ثبت‌نام کردی!");
      }
      await createUser(env, user_id, text);
      await clearUserState(env, user_id);
      return sendMessage(env, chat_id, `وقتی گفت بگو یعنی الان اسمم <b>${text}</b> شده؟؟؟ چه باحاله🤗`, { reply_markup: getMainKeyboard(user_id) });
    }

    if (state === 'waiting_for_new_name' && text && !text.startsWith('/')) {
      const new_name = text.trim();
      if (new_name.split(/\s+/).length > 10) return sendMessage(env, chat_id, "❌ اسم نباید بیشتر از ۱۰ کلمه باشه!");
      if (BAD_WORDS.some(b => new_name.toLowerCase().includes(b))) {
        return sendMessage(env, chat_id, "ببخشید ولی من نمیزارم روم اسم بد بزاری:))💔");
      }
      const user = await getUser(env, user_id);
      if ((user.luna_points || 0) < 50) {
        await clearUserState(env, user_id);
        return sendMessage(env, chat_id, "❌ پوینت کافی نداری! (نیاز: ۵۰)", { reply_markup: getBackKeyboard("menu_my_luna", user_id) });
      }
      await updateUser(env, user_id, { name: new_name, luna_points: (user.luna_points || 0) - 50 });
      await env.DB.prepare('UPDATE friends SET friend_name = ? WHERE friend_id = ?').bind(new_name, user_id).run();
      await clearUserState(env, user_id);
      return sendMessage(env, chat_id, `✅ اسم لونا با موفقیت به <b>${new_name}</b> تغییر کرد! (۵۰ پوینت کسر شد)`, { reply_markup: getMainKeyboard(user_id) });
    }

    // === ذخیره last_chat_id در گروه ===
    if (msg.chat.type === 'group' || msg.chat.type === 'supergroup') {
      const u = await getUser(env, user_id);
      if (u) await updateUser(env, user_id, { last_chat_id: chat_id });
    }

    // === /start ===
    if (text === '/start' || lower.startsWith('/start@')) {
      if (!(await isMember(env, user_id))) {
        return sendMessage(env, chat_id, 'لطفاً اول در کانال ما عضو شوید:', { reply_markup: getJoinKeyboard() });
      }
      if (isPrivate) {
        const welcome = "درود ! من لونام 😶\nمن یه فمبویم 👈👉\nاگه میخوای منو بشناسی منو باید بیاری تو گروهتون !\nآیدی من یعنی @LunaFMbot رو بده بهش و بگو منو عضو کنه^^\nاگه خودت مالکی کافیه بزنی رو دکمه زیر 👇";
        await sendMessage(env, chat_id, welcome, { reply_markup: { inline_keyboard: [[{ text: "➕ افزودن به گروه", url: "https://t.me/LunaFMbot?startgroup=true", style: "success" }]] } });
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

    if (text === '/admin' && ADMINS.includes(user_id)) {
      return sendMessage(env, chat_id, "👑 <b>پنل مدیریت مخفی</b>\nاز دکمه‌های زیر استفاده کنید:", { reply_markup: getAdminKeyboard() });
    }

    if (text === '/help' || lower === 'راهنما' || lower === 'help') {
      return sendMessage(env, chat_id, "🌙 <b>راهنمای کامل لونا</b>\n\nاز منوی زیر استفاده کن:", { reply_markup: getMainKeyboard(user_id) });
    }

    if (text === 'پنل' || text === 'مای لونا') {
      const user = await getUser(env, user_id);
      if (!user) return sendMessage(env, chat_id, "اول /start رو بزن.");
      await processUserStats(env, user_id);
      const u = await getUser(env, user_id);
      const xpBar = getXpBar(u.luna_xp || 0);
      const totalCats = (u.male_cats || 0) + (u.female_cats || 0) + (u.kittens || 0);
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

    if (lower === 'لونا' || lower === 'لونا پوینت' || text === '/luna') {
      return lunaResponse(env, msg);
    }

    if (lower === 'ناز') {
      const user = await getUser(env, user_id);
      if (!user) return sendMessage(env, chat_id, "❌ اول /start بزن تا باهام آشنا بشی!");
      const last_pet = user.last_luna_pet || 0;
      if (nowSec() - last_pet < 60) return sendMessage(env, chat_id, `😖 هنوز خستم! ${60 - (nowSec() - last_pet)} ثانیه دیگه دوباره نازم کن...`);
      const earned = Math.floor(Math.random() * 20) + 1;
      await updateUser(env, user_id, { luna_points: (user.luna_points || 0) + earned, last_luna_pet: nowSec() });
      await addXpAndCheckLevel(env, user_id, 1);
      return sendMessage(env, chat_id, `م-مرسی نازم کردی😖:) بیا این <b>${earned}</b> لونا پوینت مال تو 🐈‍⬛️`);
    }

    if (lower.startsWith('لونا فایت ')) {
      if (isPrivate) return sendMessage(env, chat_id, "❌ فایت فقط توی گروه‌ها انجام میشه!");
      const m = text.match(/\d+/);
      if (!m) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `لونا فایت 1000`");
      const amount = parseInt(m[0]);
      if (amount <= 0) return sendMessage(env, chat_id, "❌ مقدار شرط باید بیشتر از صفر باشه.");
      const user = await getUser(env, user_id);
      if (!user) return sendMessage(env, chat_id, "❌ اول /start بزن.");
      if ((user.luna_points || 0) < amount) return sendMessage(env, chat_id, `❌ پوینت کافی نداری! موجودی: ${user.luna_points}`);
      await env.DB.prepare(`UPDATE fights SET status = 'expired' WHERE chat_id = ? AND status = 'waiting' AND created_at < ?`).bind(chat_id, nowSec() - 300).run();
      const fight_id = String(nowSec());
      await env.DB.prepare(`INSERT INTO fights (fight_id, starter_id, starter_name, amount, status, chat_id, created_at) VALUES (?, ?, ?, ?, 'waiting', ?, ?)`).bind(fight_id, user_id, user.name, amount, chat_id, nowSec()).run();
      const mention = getMentionHtml(user.name, user_id);
      return sendMessage(env, chat_id, `⚔️ <b>لونا فایت شروع شد!</b>\nشرط: <b>${amount} لونا پوینت</b>\nچه کسی جرات داره با ${mention} بجنگه؟! 👇`, { reply_markup: { inline_keyboard: [[{ text: "🥊 من می‌جنگم!", callback_data: `fight_join_${fight_id}`, style: "success" }]] } });
    }

    if (lower === 'دزدی') {
      if (isPrivate) return sendMessage(env, chat_id, "❌ دزدی فقط توی گروه‌ها انجام میشه!");
      if (!msg.reply_to_message) return sendMessage(env, chat_id, "❌ روی پیام کسی که می‌خوای ازش دزدی کنی ریپلای کن!");
      const thief_id = user_id;
      const victim_id = msg.reply_to_message.from.id;
      if (thief_id === victim_id) return sendMessage(env, chat_id, "❌ نمیتونی از خودت دزدی کنی! 😅");
      const thief = await getUser(env, thief_id);
      const victim = await getUser(env, victim_id);
      if (!thief) return sendMessage(env, chat_id, "❌ اول /start بزن.");
      if (!victim) return sendMessage(env, chat_id, "❌ این کاربر توی ربات ثبت‌نام نکرده!");
      const last_steal = thief.last_steal_time || 0;
      if (nowSec() - last_steal < 3600) return sendMessage(env, chat_id, `⏰ هنوز ${Math.floor((3600 - (nowSec() - last_steal)) / 60)} دقیقه تا دزدی بعدی مونده!`);
      let steal_amount = Math.floor(Math.random() * 20) + 1;
      const victim_points = victim.luna_points || 0;
      if (victim_points <= 0) { await updateUser(env, thief_id, { last_steal_time: nowSec() }); return sendMessage(env, chat_id, "❌ طرف هیچ پوینتی توی جیبش نداره که دزدی کنی! 😅"); }
      if (victim_points < steal_amount) steal_amount = victim_points;
      await updateUser(env, victim_id, { luna_points: victim_points - steal_amount });
      await updateUser(env, thief_id, { luna_points: (thief.luna_points || 0) + steal_amount, last_steal_time: nowSec() });
      return sendMessage(env, chat_id, `دزدی با موفقیت انجام شد😼 <b>${steal_amount}</b> لونا پوینت از ${getMentionHtml(victim.name, victim_id)} دزدیدیم🥷`);
    }

    if (lower.startsWith('انتقال ')) {
      if (lower.startsWith('انتقال خزانه')) return;
      if (isPrivate) return sendMessage(env, chat_id, "❌ انتقال پوینت فقط توی گروه‌ها انجام میشه!");
      if (!msg.reply_to_message) return sendMessage(env, chat_id, "❌ روی پیام کسی که می‌خوای بهش پوینت بدی ریپلای کن!");
      const m = text.match(/\d+/);
      if (!m) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `انتقال 100` (با ریپلای)");
      const amount = parseInt(m[0]);
      if (amount <= 0) return sendMessage(env, chat_id, "❌ مقدار باید بیشتر از صفر باشه!");
      const sender = await getUser(env, user_id);
      const receiver_id = msg.reply_to_message.from.id;
      if (user_id === receiver_id) return sendMessage(env, chat_id, "❌ نمیتونی به خودت پوینت بدی! 😅");
      const receiver = await getUser(env, receiver_id);
      if (!sender) return sendMessage(env, chat_id, "❌ اول /start بزن.");
      if (!receiver) return sendMessage(env, chat_id, "❌ این کاربر توی ربات ثبت‌نام نکرده!");
      if ((sender.luna_points || 0) < amount) return sendMessage(env, chat_id, `❌ پوینت کافی نداری! موجودی: ${sender.luna_points || 0}`);
      await updateUser(env, user_id, { luna_points: (sender.luna_points || 0) - amount });
      await updateUser(env, receiver_id, { luna_points: (receiver.luna_points || 0) + amount });
      return sendMessage(env, chat_id, `💸 <b>انتقال انجام شد!</b>\n${getMentionHtml(sender.name, user_id)} <b>${amount}</b> لونا پوینت به ${getMentionHtml(receiver.name, receiver_id)} داد! 🎀`);
    }

    if (lower === 'دوست شو') {
      if (isPrivate) return sendMessage(env, chat_id, "❌ دوست شدن فقط توی گروه‌ها انجام میشه!");
      if (!msg.reply_to_message) return sendMessage(env, chat_id, "❌ روی پیام کسی که می‌خوای باهاش دوست بشی ریپلای کن.");
      const target_id = msg.reply_to_message.from.id;
      if (user_id === target_id) return sendMessage(env, chat_id, "❌ نمیتونی با خودت دوست بشی!");
      const sender = await getUser(env, user_id);
      const target = await getUser(env, target_id);
      if (!sender || !target) return sendMessage(env, chat_id, "❌ هر دو کاربر باید توی ربات ثبت‌نام کرده باشن.");
      const existing = await env.DB.prepare('SELECT * FROM friends WHERE user_id = ? AND friend_id = ?').bind(user_id, target_id).first();
      if (existing) return sendMessage(env, chat_id, "❌ شما قبلاً با این شخص دوست شدید!");
      await env.DB.prepare('INSERT INTO friends (user_id, friend_id, friend_name) VALUES (?, ?, ?)').bind(user_id, target_id, target.name).run();
      await env.DB.prepare('INSERT INTO friends (user_id, friend_id, friend_name) VALUES (?, ?, ?)').bind(target_id, user_id, sender.name).run();
      return sendMessage(env, chat_id, `🎀 <b>دوستی جدید!</b>\n${getMentionHtml(sender.name, user_id)} و ${getMentionHtml(target.name, target_id)} حالا با هم دوست شدن! .✦ ݁˖`);
    }

    if (lower.startsWith('هدیه ')) {
      if (isPrivate) return sendMessage(env, chat_id, "❌ هدیه دادن فقط توی گروه‌ها انجام میشه!");
      const parts = text.split(/\s+/);
      if (parts.length < 2) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `هدیه تدی`");
      const gift_name = parts[1];
      if (!msg.reply_to_message) return sendMessage(env, chat_id, "❌ لطفاً روی پیام کاربر ریپلای کن.");
      const target_id = msg.reply_to_message.from.id;
      if (user_id === target_id) return sendMessage(env, chat_id, "❌ نمیتونی به خودت هدیه بدی!");
      const gift_prices = {"پچ‌پچ": 10, "تدی": 50, "گیفت": 100, "ستاره": 300};
      const gift_emojis = {"پچ‌پچ": "🍪", "تدی": "🧸", "گیفت": "🎁", "ستاره": "⭐️"};
      if (!gift_prices[gift_name]) return sendMessage(env, chat_id, "❌ هدیه نامعتبر! هدیه‌های موجود: پچ‌پچ، تدی، گیفت، ستاره");
      const price = gift_prices[gift_name];
      const sender = await getUser(env, user_id);
      const target = await getUser(env, target_id);
      if (!sender || !target) return sendMessage(env, chat_id, "❌ هر دو کاربر باید توی ربات ثبت‌نام کرده باشن.");
      if ((sender.luna_points || 0) < price) return sendMessage(env, chat_id, `❌ پوینت کافی نداری! (نیاز: ${price})`);
      await updateUser(env, user_id, { luna_points: (sender.luna_points || 0) - price });
      if (gift_name === "پچ‌پچ") {
        await updateUser(env, target_id, { patch_patch: (target.patch_patch || 0) + 1 });
      } else {
        await env.DB.prepare('INSERT INTO collection (user_id, name, sender_name, sender_id, created_at) VALUES (?, ?, ?, ?, ?)').bind(target_id, gift_emojis[gift_name], sender.name, user_id, nowSec()).run();
      }
      return sendMessage(env, chat_id, `🎁 <b>هدیه ارسال شد!</b>\n${getMentionHtml(sender.name, user_id)} یک ${gift_emojis[gift_name]} برای ${getMentionHtml(target.name, target_id)} فرستاد! .✦ ݁˖`);
    }

    if (lower.startsWith('واریز بانک ')) {
      const m = text.match(/\d+/);
      if (!m) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `واریز بانک 100`");
      const amount = parseInt(m[0]);
      if (amount <= 0) return sendMessage(env, chat_id, "❌ مقدار باید بیشتر از صفر باشه!");
      const user = await getUser(env, user_id);
      if (!user) return sendMessage(env, chat_id, "❌ اول /start بزن.");
      const cap = getBankCap(user.bank_level || 1);
      const tax = Math.floor(amount * BANK_TAX);
      const net = amount - tax;
      if ((user.bank_balance || 0) + net > cap) return sendMessage(env, chat_id, `❌ سقف بانک شما ${cap} پوینته! (موجودی فعلی: ${user.bank_balance || 0})`);
      if ((user.luna_points || 0) < amount) return sendMessage(env, chat_id, `❌ پوینت کافی نداری! موجودی: ${user.luna_points || 0}`);
      await updateUser(env, user_id, { luna_points: (user.luna_points || 0) - amount, bank_balance: (user.bank_balance || 0) + net });
      return sendMessage(env, chat_id, `✅ <b>واریز موفق!</b>\n💰 مبلغ: ${amount}\n💸 مالیات: ${tax} (${Math.round(BANK_TAX * 100)}٪)\n💳 واریز شده به بانک: <b>${net}</b>\n🏦 موجودی بانک: <b>${(user.bank_balance || 0) + net}</b> / ${cap}`);
    }

    if (lower.startsWith('برداشت بانک ')) {
      const m = text.match(/\d+/);
      if (!m) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `برداشت بانک 100`");
      const amount = parseInt(m[0]);
      if (amount <= 0) return sendMessage(env, chat_id, "❌ مقدار باید بیشتر از صفر باشه!");
      const user = await getUser(env, user_id);
      if (!user) return sendMessage(env, chat_id, "❌ اول /start بزن.");
      if ((user.bank_balance || 0) < amount) return sendMessage(env, chat_id, `❌ موجودی بانک کافی نیست! موجودی: ${user.bank_balance || 0}`);
      const tax = Math.floor(amount * BANK_TAX);
      const net = amount - tax;
      await updateUser(env, user_id, { luna_points: (user.luna_points || 0) + net, bank_balance: (user.bank_balance || 0) - amount });
      return sendMessage(env, chat_id, `✅ <b>برداشت موفق!</b>\n💰 مبلغ: ${amount}\n💸 مالیات: ${tax} (${Math.round(BANK_TAX * 100)}٪)\n💳 به موجودی اضافه شد: <b>${net}</b>\n🏦 موجودی بانک: <b>${(user.bank_balance || 0) - amount}</b>`);
    }

    if (text.startsWith('/send') && ADMINS.includes(user_id)) {
      const content = text.replace('/send', '').trim();
      const all_users = await env.DB.prepare('SELECT user_id FROM users WHERE is_blocked = 0').all();
      let success = 0, failed = 0;
      for (const u of all_users.results) {
        try {
          if (msg.reply_to_message) {
            await tg(env, 'forwardMessage', { chat_id: u.user_id, from_chat_id: chat_id, message_id: msg.reply_to_message.message_id });
          } else if (content) {
            await sendMessage(env, u.user_id, content);
          }
          success++;
          await new Promise(r => setTimeout(r, 50));
        } catch { failed++; }
      }
      return sendMessage(env, chat_id, `✅ <b>ارسال تمام شد!</b>\nموفق: ${success}\nناموفق: ${failed}`);
    }

    if ((lower.startsWith('شارژ پوینت ') || lower.startsWith('+ شارژ پوینت ')) && ADMINS.includes(user_id)) {
      const nums = text.match(/\d+/g);
      if (!nums) return sendMessage(env, chat_id, "❌ مثال: `+ شارژ پوینت 500`");
      const amount = parseInt(nums[0]);
      let target_uid;
      if (msg.reply_to_message) target_uid = msg.reply_to_message.from.id;
      else if (nums.length > 1) target_uid = parseInt(nums[nums.length - 1]);
      else return sendMessage(env, chat_id, "❌ کاربر رو مشخص کن (ریپلای یا آیدی).");
      const target_user = await getUser(env, target_uid);
      if (!target_user) return sendMessage(env, chat_id, "❌ کاربر پیدا نشد!");
      await updateUser(env, target_uid, { luna_points: (target_user.luna_points || 0) + amount });
      return sendMessage(env, chat_id, `✅ ${amount} لونا پوینت به ${target_user.name} اضافه شد.`);
    }

    if ((lower.startsWith('کسر پوینت ') || lower.startsWith('- کسر پوینت ')) && ADMINS.includes(user_id)) {
      const nums = text.match(/\d+/g);
      if (!nums) return sendMessage(env, chat_id, "❌ مثال: `- کسر پوینت 500`");
      const amount = parseInt(nums[0]);
      let target_uid;
      if (msg.reply_to_message) target_uid = msg.reply_to_message.from.id;
      else if (nums.length > 1) target_uid = parseInt(nums[nums.length - 1]);
      else return sendMessage(env, chat_id, "❌ کاربر رو مشخص کن.");
      const target_user = await getUser(env, target_uid);
      if (!target_user) return sendMessage(env, chat_id, "❌ کاربر پیدا نشد!");
      if ((target_user.luna_points || 0) < amount) return sendMessage(env, chat_id, "❌ موجودی کاربر کافی نیست!");
      await updateUser(env, target_uid, { luna_points: (target_user.luna_points || 0) - amount });
      return sendMessage(env, chat_id, `✅ ${amount} لونا پوینت از ${target_user.name} کسر شد.`);
    }

    if (lower === 'خرید کارخانه') {
      const user = await getUser(env, user_id);
      if ((user.luna_points || 0) >= 1500) {
        await updateUser(env, user_id, { luna_points: (user.luna_points || 0) - 1500, factory_level: 1 });
        return sendMessage(env, chat_id, "✅ کارخانه خریداری شد!", { reply_markup: getMainKeyboard(user_id) });
      }
      return sendMessage(env, chat_id, "❌ پوینت کمه!", { reply_markup: getMainKeyboard(user_id) });
    }

    if (lower.startsWith('فروش بیسکوئیت ')) {
      const m = text.match(/\d+/);
      if (!m) return sendMessage(env, chat_id, "❌ مثال: `فروش بیسکوئیت 10`");
      const amount = parseInt(m[0]);
      const user = await getUser(env, user_id);
      if ((user.patch_patch || 0) >= amount) {
        const earned = amount * 5;
        await updateUser(env, user_id, { luna_points: (user.luna_points || 0) + earned, patch_patch: (user.patch_patch || 0) - amount });
        return sendMessage(env, chat_id, `✅ ${amount} پچ‌پچ فروختی و ${earned} پوینت گرفتی!`);
      }
      return sendMessage(env, chat_id, "❌ پچ‌پچ کمه!");
    }

    if (lower === 'خرید پچ پچ') {
      const user = await getUser(env, user_id);
      if ((user.luna_points || 0) >= 10) {
        await updateUser(env, user_id, { luna_points: (user.luna_points || 0) - 10, patch_patch: (user.patch_patch || 0) + 1 });
        return sendMessage(env, chat_id, "✅ پچ‌پچ خریداری شد!", { reply_markup: getMainKeyboard(user_id) });
      }
      return sendMessage(env, chat_id, "❌ پوینت کمه!", { reply_markup: getMainKeyboard(user_id) });
    }

    if (text === '/run.py') {
      const now = new Date();
      return sendMessage(env, chat_id, `Active ${now.toTimeString().slice(0,5)} ، ${now.toISOString().slice(0,10)} ✅️\npanel ? send /admin`);
    }

  } catch (e) {
    try { await sendMessage(env, msg.chat.id, `❌ خطا: ${e.message}`); } catch {}
    console.error('handleMessage error:', e);
  }
}

async function lunaResponse(env, msg) {
  const user_id = msg.from.id;
  const chat_id = msg.chat.id;
  const user = await getUser(env, user_id);
  if (user && user.is_blocked) return sendMessage(env, chat_id, "⛔ بسته شده.");
  if (!(await isMember(env, user_id))) return sendMessage(env, chat_id, "عضو کانال شوید.", { reply_markup: getJoinKeyboard() });
  if (!user) return sendMessage(env, chat_id, "برو /start رو بزن.");
  await processUserStats(env, user_id);
  if (nowSec() - (user.last_luna_call || 0) < 120) {
    return sendMessage(env, chat_id, "هنوز خستم👈👉 2 دقیقه صبر کن");
  }
  const earned = Math.floor(Math.random() * 5) + 1;
  await updateUser(env, user_id, { last_luna_call: nowSec(), luna_points: (user.luna_points || 0) + earned });
  await addXpAndCheckLevel(env, user_id, 2);
  const hunger_warning = (user.luna_hunger || 100) < 50 ? "\n\nکم کم داره گشنم میشه😖🍔 بریم برام غذا بکیر با از دکمه پایین واسم کوکی بگیر بخورم 👈👉:)" : "";
  const gallery = [
    { photo: "https://i.postimg.cc/jd6CJ7XP/In-Shot-20261212-034926121.jpg", caption: `H-Hey Hi ! چطوری🥺\nبفرما <b>${earned} لونا پوینت</b> :)${hunger_warning}` },
    { photo: "https://i.postimg.cc/sXwR55X7/In-Shot-20261212-042157285.jpg", caption: `𝖣𝗈ᑲɑ𝗋౿ <b>${earned} لونا پوینت</b> ִ ࣪𖤐.ᐟ${hunger_warning}` },
    { photo: "https://i.postimg.cc/7L14YFyf/In-Shot-20261212-042237185.jpg", caption: `Hꪱׁׅ <b>${earned} لونا پوینت</b> ⋆˚꩜｡${hunger_warning}` },
    { photo: "https://i.postimg.cc/QMZsDXwW/In-Shot-20261212-042301689.jpg", caption: `انقدر صدام نکن بیترادب😿 <b>${earned} لونا پوینت</b>${hunger_warning}` }
  ];
  const chosen = gallery[Math.floor(Math.random() * gallery.length)];
  const luna_kb = {
    inline_keyboard: [[
      { text: "🍪 کوکی", callback_data: `give_patch_to_luna_${user_id}`, style: "success" },
      { text: "➕ افزودن به گروه", url: "https://t.me/LunaFMbot?startgroup=true", style: "success" }
    ]]
  };
  if (Math.random() < 0.45) {
    try { await sendPhoto(env, chat_id, chosen.photo, chosen.caption, { reply_markup: luna_kb }); }
    catch { await sendMessage(env, chat_id, chosen.caption, { reply_markup: luna_kb }); }
  } else {
    await sendMessage(env, chat_id, chosen.caption, { reply_markup: luna_kb });
  }
}

async function handleCallback(env, cb) {
  // ... (کد کامل handleCallback که قبلاً داشتی، بدون تغییر)
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    await clearUserState(env, user_id);
    return editMessageText(env, chat_id, message_id, "منوی اصلی:", { reply_markup: getMainKeyboard(owner) });
  }

  // ===== مای لونا =====
  if (data.startsWith('menu_my_luna_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const u = await getUser(env, owner);
    if (!u) return answerCallback(env, cb.id, "اول /start بزن.", true);
    await processUserStats(env, owner);
    const user = await getUser(env, owner);
    const xpBar = getXpBar(user.luna_xp || 0);
    const totalCats = (user.male_cats || 0) + (user.female_cats || 0) + (user.kittens || 0);
    const text =
      `😖 <b>مای لونا</b>\n\n` +
      `📛 <b>اسم لونا:</b> ${user.name}\n` +
      `👈👉 <b>سطح : ${user.luna_level}</b>  XP: ${xpBar}\n` +
      `🎂 <b>سن:</b> ${user.luna_age} سال\n` +
      `💰 <b>لونا پوینت:</b> ${user.luna_points}\n` +
      `🍼 <b>گشنگی:</b> ${user.luna_hunger}٪\n` +
      `🐱 <b>تعداد کل گربه‌ها:</b> ${totalCats} عدد\n`;
    const kb = { inline_keyboard: [
      [{ text: "یخچال 🧊", callback_data: `my_luna_fridge_${owner}`, style: "primary" }, { text: "غذا دادن به لونا 🍽️", callback_data: `my_luna_feed_${owner}`, style: "success" }],
      [{ text: "هدیه غذا به دوستات 🎁", callback_data: `my_luna_gift_food_${owner}`, style: "success" }, { text: "تغییر اسم (۵۰ پوینت) 📝", callback_data: `my_luna_change_name_${owner}`, style: "primary" }],
      [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]
    ] };
    return editMessageText(env, chat_id, message_id, text, { reply_markup: kb });
  }

  if (data.startsWith('my_luna_change_name_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    await setUserState(env, user_id, 'waiting_for_new_name');
    return editMessageText(env, chat_id, message_id, "📝 <b>تغییر اسم لونا</b>\n\nاسم جدید لونا رو به صورت متن و <b>حداکثر ۱۰ کلمه</b> بفرست:\n(هزینه: ۵۰ لونا پوینت)", { reply_markup: getBackKeyboard("menu_my_luna", owner) });
  }

  if (data.startsWith('my_luna_fridge_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const text = `🧊 <b>یخچال لونا</b>\n\n🥛 شیر: ${user.milk || 0}\n🍓 توت‌فرنگی: ${user.strawberry || 0}\n🍰 کیک: ${user.cake || 0}\n🍪 پچ‌پچ: ${user.patch_patch || 0}\n`;
    return editMessageText(env, chat_id, message_id, text, { reply_markup: getBackKeyboard("menu_my_luna", owner) });
  }

  if (data.startsWith('my_luna_feed_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const kb = [];
    if ((user.milk || 0) > 0) kb.push([{ text: "دادن شیر 🥛", callback_data: `feed_milk_${owner}`, style: "success" }]);
    if ((user.strawberry || 0) > 0) kb.push([{ text: "دادن توت‌فرنگی 🍓", callback_data: `feed_strawberry_${owner}`, style: "success" }]);
    if ((user.cake || 0) > 0) kb.push([{ text: "دادن کیک 🍰", callback_data: `feed_cake_${owner}`, style: "success" }]);
    if ((user.patch_patch || 0) > 0) kb.push([{ text: "دادن پچ‌پچ 🍪", callback_data: `feed_patch_${owner}`, style: "success" }]);
    if (kb.length === 0) {
      return editMessageText(env, chat_id, message_id, "🍽️ <b>غذا دادن به لونا</b>\n\nشما هیچ غذایی توی یخچال ندارید!\nاز سوپرمارکت خرید کنید.", { reply_markup: getBackKeyboard("menu_my_luna", owner) });
    }
    kb.push([{ text: "🔙 بازگشت", callback_data: `menu_my_luna_${owner}`, style: "success" }]);
    return editMessageText(env, chat_id, message_id, "🍽️ <b>غذا دادن به لونا</b>\n\nچه غذایی بهش میدی؟", { reply_markup: { inline_keyboard: kb } });
  }

  if (data.startsWith('feed_')) {
    const parts = data.split('_');
    const food_type = parts[1];
    const owner = parseInt(parts.pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const food_info = { milk: { name: "شیر", emoji: "🥛", hunger: 20 }, strawberry: { name: "توت‌فرنگی", emoji: "🍓", hunger: 40 }, cake: { name: "کیک", emoji: "🍰", hunger: 60 }, patch: { name: "پچ‌پچ", emoji: "🍪", hunger: 80 } };
    if (!food_info[food_type]) return;
    const item_key = food_type === "patch" ? "patch_patch" : food_type;
    if ((user[item_key] || 0) > 0) {
      const new_hunger = Math.min(100, (user.luna_hunger || 0) + food_info[food_type].hunger);
      const updates = { luna_hunger: new_hunger };
      updates[item_key] = (user[item_key] || 0) - 1;
      await updateUser(env, owner, updates);
      return editMessageText(env, chat_id, message_id, `😋 لونا ${food_info[food_type].emoji} ${food_info[food_type].name} رو خورد!\n🍼 گشنگی‌اش به ${new_hunger}٪ رسید.`, { reply_markup: getBackKeyboard("menu_my_luna", owner) });
    }
    return answerCallback(env, cb.id, "❌ این غذا رو نداری!", true);
  }

  if (data.startsWith('my_luna_gift_food_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const friends = await env.DB.prepare('SELECT friend_id, friend_name FROM friends WHERE user_id = ? LIMIT 10').bind(owner).all();
    if (!friends.results || friends.results.length === 0) {
      return editMessageText(env, chat_id, message_id, "شما هیچ دوستی ندارید!", { reply_markup: getBackKeyboard("menu_my_luna", owner) });
    }
    const kb = friends.results.map(f => [{ text: f.friend_name, callback_data: `gift_food_to_${f.friend_id}_${owner}`, style: "success" }]);
    kb.push([{ text: "🔙 بازگشت", callback_data: `menu_my_luna_${owner}`, style: "success" }]);
    return editMessageText(env, chat_id, message_id, "🎁 به کدوم دوستت غذا هدیه بدی؟ (۱ شیر)", { reply_markup: { inline_keyboard: kb } });
  }

  if (data.startsWith('gift_food_to_')) {
    const parts = data.split('_');
    const target_id = parseInt(parts[parts.length - 2]);
    const owner_id = parseInt(parts[parts.length - 1]);
    if (user_id !== owner_id) return answerCallback(env, cb.id);
    const owner_user = await getUser(env, owner_id);
    const friend = await env.DB.prepare('SELECT * FROM friends WHERE user_id = ? AND friend_id = ?').bind(owner_id, target_id).first();
    if (!friend) return answerCallback(env, cb.id, "❌ این کاربر دوست شما نیست!", true);
    if ((owner_user.milk || 0) > 0) {
      await updateUser(env, owner_id, { milk: (owner_user.milk || 0) - 1 });
      const target_user = await getUser(env, target_id);
      if (target_user) await updateUser(env, target_id, { milk: (target_user.milk || 0) + 1 });
      await editMessageText(env, chat_id, message_id, "✅ ۱ شیر به دوستت هدیه دادی!", { reply_markup: getBackKeyboard("menu_my_luna", owner_id) });
      try { await sendMessage(env, target_id, `🎁 دوستت ${owner_user.name} بهت ۱ شیر هدیه داد!`); } catch {}
      return;
    }
    return answerCallback(env, cb.id, "❌ شیر نداری!", true);
  }

  // ===== ماینر =====
  if (data.startsWith('menu_miner_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if (!user) return answerCallback(env, cb.id, "اول /start بزن.", true);
    const m_lvl = user.miner_level || 0;
    if (m_lvl === 0) {
      const text = "⛏️ <b>ماینر لونا</b>\n\nشما هنوز هیچ ماینری ندارید!\nبا خرید ماینر می‌تونید هر ۲ ساعت لونا پوینت دربیارید.\n\n💰 <b>قیمت خرید:</b> ۱۰۰ لونا پوینت";
      return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [[{ text: "🛒 خرید ماینر", callback_data: `miner_buy_${owner}`, style: "success" }], [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]] } });
    }
    const income_per_2h = m_lvl;
    const now = nowSec();
    const last = user.last_miner_collect || now;
    const hours = (now - last) / 3600;
    const ready_coins = Math.floor(hours / 2) * income_per_2h;
    const text = `⛏️ <b>ماینر لونا</b>\n\n📈 <b>لول ماینر شما:</b> ${m_lvl}\n💶 <b>درآمد هر ۲ ساعت:</b> ${income_per_2h} لونا پوینت\n📦 <b>سکه‌های آماده دریافت:</b> ${ready_coins} لونا پوینت\n\n⚠️ هر ۲ ساعت یک بار می‌تونید جمع‌آوری کنید.`;
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [[{ text: "💰 جمع‌آوری سکه", callback_data: `miner_collect_${owner}`, style: "success" }, { text: "⬆️ ارتقا ماینر", callback_data: `miner_upgrade_menu_${owner}`, style: "primary" }], [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]] } });
  }

  if (data.startsWith('miner_buy_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if ((user.luna_points || 0) >= 100) {
      await updateUser(env, owner, { luna_points: (user.luna_points || 0) - 100, miner_level: 1, last_miner_collect: nowSec() });
      await answerCallback(env, cb.id, "✅ ماینر خریداری شد!", true);
      return handleCallback(env, { ...cb, data: `menu_miner_${owner}` });
    }
    return answerCallback(env, cb.id, "❌ پوینت کافی نداری! (نیاز: ۱۰۰)", true);
  }

  if (data.startsWith('miner_collect_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const m_lvl = user.miner_level || 1;
    const income_per_2h = m_lvl;
    const now = nowSec();
    const last = user.last_miner_collect || now;
    const hours = (now - last) / 3600;
    if (hours < 2) return answerCallback(env, cb.id, `❌ هنوز ${Math.floor((2 - hours) * 60)} دقیقه مونده!`, true);
    const ready_coins = Math.floor(hours / 2) * income_per_2h;
    await updateUser(env, owner, { luna_points: (user.luna_points || 0) + ready_coins, last_miner_collect: now });
    return editMessageText(env, chat_id, message_id, `✅ <b>${ready_coins} لونا پوینت جمع‌آوری شد!</b>\n\n💰 به موجودی شما اضافه شد.`, { reply_markup: getBackKeyboard("menu_miner", owner) });
  }

  if (data.startsWith('miner_upgrade_menu_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const m_lvl = user.miner_level || 1;
    if (m_lvl >= 5) return answerCallback(env, cb.id, "❌ ماینر شما به حداکثر لول (۵) رسیده است!", true);
    const upgrade_cost = 100 * Math.pow(2, m_lvl - 1);
    const text = `⬆️ <b>ارتقا ماینر</b>\n\n📈 لول فعلی: <b>${m_lvl}</b>\n📈 لول بعدی: <b>${m_lvl + 1}</b>\n💶 درآمد بعدی: <b>${m_lvl + 1}</b> لونا پوینت\n\n💰 <b>هزینه ارتقا:</b> ${upgrade_cost} لونا پوینت`;
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [[{ text: "✅ ارتقا بده", callback_data: `confirm_miner_upgrade_${owner}`, style: "success" }], [{ text: "🔙 بازگشت", callback_data: `menu_miner_${owner}`, style: "success" }]] } });
  }

  if (data.startsWith('confirm_miner_upgrade_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const m_lvl = user.miner_level || 1;
    if (m_lvl >= 5) return answerCallback(env, cb.id, "❌ ماینر شما به حداکثر لول رسیده است!", true);
    const upgrade_cost = 100 * Math.pow(2, m_lvl - 1);
    if ((user.luna_points || 0) >= upgrade_cost) {
      await updateUser(env, owner, { luna_points: (user.luna_points || 0) - upgrade_cost, miner_level: m_lvl + 1 });
      await answerCallback(env, cb.id, "✅ ماینر ارتقا یافت!", true);
      return handleCallback(env, { ...cb, data: `menu_miner_${owner}` });
    }
    return answerCallback(env, cb.id, `❌ پوینت کافی نداری! (نیاز: ${upgrade_cost})`, true);
  }

  // ===== مزرعه =====
  if (data.startsWith('menu_farm_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const text =
      `🐱 <b>مزرعه گربه‌ها</b>\n\n` +
      `👦 گربه‌های پسر: <b>${user.male_cats || 0}</b>\n` +
      `👧 گربه‌های دختر: <b>${user.female_cats || 0}</b>\n` +
      `🍼 بچه گربه‌ها: <b>${user.kittens || 0}</b>\n` +
      `🥛 شیر موجود در یخچال: <b>${user.milk || 0}</b>\n\n` +
      `💡 <b>نکته:</b> گربه‌ها برای بچه‌دار شدن باید شیر کافی داشته باشن!\n🎮 می‌تونی گربه‌هات رو نوازش کنی و جایزه بگیری.`;
    const kb = { inline_keyboard: [
      [{ text: "👦 خرید پسر (۱۵)", callback_data: `farm_buy_male_${owner}`, style: "success" }, { text: "👧 خرید دختر (۱۵)", callback_data: `farm_buy_female_${owner}`, style: "success" }],
      [{ text: "🥛 خرید شیر (۱)", callback_data: `shop_milk_${owner}`, style: "primary" }, { text: "🎮 نوازش گربه‌ها", callback_data: `farm_pet_${owner}`, style: "primary" }],
      [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]
    ] };
    return editMessageText(env, chat_id, message_id, text, { reply_markup: kb });
  }

  if (data.startsWith('farm_buy_male_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if ((user.luna_points || 0) >= 15) {
      await updateUser(env, owner, { luna_points: (user.luna_points || 0) - 15, male_cats: (user.male_cats || 0) + 1, cats: (user.cats || 0) + 1 });
      await answerCallback(env, cb.id, "✅ گربه پسر خریدی!", true);
      return handleCallback(env, { ...cb, data: `menu_farm_${owner}` });
    }
    return answerCallback(env, cb.id, "❌ پوینت کمه!", true);
  }

  if (data.startsWith('farm_buy_female_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if ((user.luna_points || 0) >= 15) {
      await updateUser(env, owner, { luna_points: (user.luna_points || 0) - 15, female_cats: (user.female_cats || 0) + 1, cats: (user.cats || 0) + 1 });
      await answerCallback(env, cb.id, "✅ گربه دختر خریدی!", true);
      return handleCallback(env, { ...cb, data: `menu_farm_${owner}` });
    }
    return answerCallback(env, cb.id, "❌ پوینت کمه!", true);
  }

  if (data.startsWith('farm_pet_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const total_cats = (user.male_cats || 0) + (user.female_cats || 0) + (user.kittens || 0);
    if (total_cats === 0) return answerCallback(env, cb.id, "❌ اول باید یه گربه بخری!", true);
    const last_pet = user.last_cat_pet || 0;
    if (nowSec() - last_pet < 3600) return answerCallback(env, cb.id, `❌ گربه‌ها خسته شدن! ${Math.floor((3600 - (nowSec() - last_pet)) / 60)} دقیقه صبر کن.`, true);
    const earned = (Math.floor(Math.random() * 5) + 1) * total_cats;
    await updateUser(env, owner, { luna_points: (user.luna_points || 0) + earned, last_cat_pet: nowSec() });
    return editMessageText(env, chat_id, message_id, `🎮 <b>نوازش گربه‌ها</b>\n\nتو گربه‌هات رو نوازش کردی و اونا خیلی خوشحال شدن! 🥰\n✨ بابت این کار <b>${earned} لونا پوینت</b> گرفتی!`, { reply_markup: getBackKeyboard("menu_farm", owner) });
  }

  // ===== سوپرمارکت =====
  if (data.startsWith('menu_shop_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    return editMessageText(env, chat_id, message_id, "🛒 <b>سوپرمارکت</b>", {
      reply_markup: { inline_keyboard: [
        [{ text: "🍓 توت (۳)", callback_data: `shop_strawberry_${owner}`, style: "success" }, { text: "🍰 کیک (۵)", callback_data: `shop_cake_${owner}`, style: "success" }],
        [{ text: "🍪 پچ‌پچ (۱۰)", callback_data: `shop_patch_${owner}`, style: "success" }],
        [{ text: "🥛 شیر (۱)", callback_data: `shop_milk_${owner}`, style: "success" }],
        [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]
      ] }
    });
  }

  if (data.startsWith('shop_')) {
    if (data.startsWith('shop_shield')) return;
    const parts = data.split('_');
    const item = parts[1];
    const owner = parseInt(parts.pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const prices = { strawberry: 3, cake: 5, milk: 1, patch: 10 };
    if (!prices[item]) return;
    if ((user.luna_points || 0) >= prices[item]) {
      const key = item === 'patch' ? 'patch_patch' : item;
      const updates = { luna_points: (user.luna_points || 0) - prices[item] };
      updates[key] = (user[key] || 0) + 1;
      await updateUser(env, owner, updates);
      await answerCallback(env, cb.id, "✅ خریداری شد!", true);
      return handleCallback(env, { ...cb, data: `menu_shop_${owner}` });
    }
    return answerCallback(env, cb.id, "❌ پوینت کمه!", true);
  }

  // ===== کارخانه =====
  if (data.startsWith('menu_factory_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const fl = user.factory_level || 0;
    let text, kb;
    if (fl === 0) {
      text = "🍪 <b>کارخانه</b>\nقیمت: ۱۵۰۰ پوینت";
      kb = { inline_keyboard: [[{ text: "خرید", callback_data: `factory_buy_${owner}`, style: "success" }], [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]] };
    } else {
      const produce_time = 15 - (fl - 1);
      const sell_price = 10 + (fl * 5);
      text = `🍪 <b>کارخانه</b>\nلول: ${fl}\n⏱ زمان تولید: ${produce_time} دقیقه\n💶 قیمت فروش (۱۰ تا): ${sell_price} پوینت`;
      kb = { inline_keyboard: [
        [{ text: "🎀 ارتقا", callback_data: `factory_upgrade_${owner}`, style: "primary" }, { text: "🍪 فروش پچ‌پچ", callback_data: `factory_sell_menu_${owner}`, style: "success" }],
        [{ text: "🏭 فروش کارخانه", callback_data: `factory_sell_factory_${owner}`, style: "danger" }],
        [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]
      ] };
    }
    return editMessageText(env, chat_id, message_id, text, { reply_markup: kb });
  }

  if (data.startsWith('factory_buy_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if ((user.luna_points || 0) >= 1500) {
      await updateUser(env, owner, { luna_points: (user.luna_points || 0) - 1500, factory_level: 1, last_factory_produce: nowSec() });
      await answerCallback(env, cb.id, "✅ کارخانه خریداری شد!", true);
      return handleCallback(env, { ...cb, data: `menu_factory_${owner}` });
    }
    return answerCallback(env, cb.id, "❌ پوینت کمه!", true);
  }

  if (data.startsWith('factory_sell_menu_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const fl = user.factory_level || 1;
    const patch_count = user.patch_patch || 0;
    const sellable = Math.floor(patch_count / 10);
    const price = 10 + (fl * 5);
    const income = sellable * price;
    const text = `~ | تعداد پچ‌پچ: <b>${patch_count}</b>\n~ ~ | درآمد: <b>${income}</b> پوینت`;
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [[{ text: "🍪 بفروش", callback_data: `do_sell_patch_${owner}`, style: "success" }], [{ text: "🔙 بازگشت", callback_data: `menu_factory_${owner}`, style: "success" }]] } });
  }

  if (data.startsWith('do_sell_patch_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const fl = user.factory_level || 1;
    const patch_count = user.patch_patch || 0;
    const sellable = Math.floor(patch_count / 10);
    if (sellable === 0) return answerCallback(env, cb.id, "❌ نیاز به حداقل ۱۰ پچ‌پچ!", true);
    const amount = sellable * 10;
    const price = 10 + (fl * 5);
    const income = sellable * price;
    await updateUser(env, owner, { luna_points: (user.luna_points || 0) + income, patch_patch: patch_count - amount });
    return editMessageText(env, chat_id, message_id, `<b>${income}</b> عدد سود کردی و به لونا پوینت هات اضافه شد >⩊<.ᐟ😖💶`, { reply_markup: getBackKeyboard("menu_factory", owner) });
  }

  if (data.startsWith('factory_upgrade_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const fl = user.factory_level || 1;
    if (fl >= 10) return answerCallback(env, cb.id, "❌ کارخانه به حداکثر لول (۱۰) رسیده!", true);
    const cost = fl * 500;
    const next_time = 15 - fl;
    const next_price = 10 + ((fl + 1) * 5);
    const text = `|-لول فعلی کارخونه فمبویا 🎀 <b>${fl}</b> .✦ ݁˖\n|--لول بعد ارتقاع کارخونت🍪 <b>${fl+1}</b>\n|---سرعت بعد ارتفاع💶 : هر ۱۰ پچ‌پچ در <b>${next_time}</b> دقیقه\n|---قیمت فروش بعدی💶 : <b>${next_price}</b> لونا پوینت\n\n💰 <b>هزینه ارتقا:</b> ${cost} لونا پوینت`;
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [[{ text: "✅ ارتقا بده", callback_data: `confirm_factory_upgrade_${owner}`, style: "success" }], [{ text: "🔙 بازگشت", callback_data: `menu_factory_${owner}`, style: "success" }]] } });
  }

  if (data.startsWith('confirm_factory_upgrade_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const fl = user.factory_level || 1;
    const cost = fl * 500;
    if ((user.luna_points || 0) >= cost) {
      await updateUser(env, owner, { luna_points: (user.luna_points || 0) - cost, factory_level: fl + 1 });
      await answerCallback(env, cb.id, "✅ کارخانه ارتقا یافت!", true);
      return handleCallback(env, { ...cb, data: `menu_factory_${owner}` });
    }
    return answerCallback(env, cb.id, `❌ پوینت کمه! (نیاز: ${cost})`, true);
  }

  if (data.startsWith('factory_sell_factory_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const fl = user.factory_level || 1;
    const refund = Math.floor((fl * 500) / 2);
    await updateUser(env, owner, { luna_points: (user.luna_points || 0) + refund, factory_level: 0 });
    await answerCallback(env, cb.id, `✅ کارخانه فروخته شد و ${refund} پوینت گرفتی.`, true);
    return handleCallback(env, { ...cb, data: `menu_factory_${owner}` });
  }

  // ===== شهر =====
  if (data.startsWith('menu_city_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if ((user.luna_age || 2) < 10) return answerCallback(env, cb.id, "🔒 شهر فقط در ۱۰ سالگی!", true);
    const text = `🏙️ شهر\nجمعیت: ${user.city_population || 0} | خونه: ${user.city_houses || 0}`;
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [[{ text: "🏠 ساخت خونه (۸۰۰)", callback_data: `city_build_house_${owner}`, style: "success" }], [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]] } });
  }

  if (data.startsWith('city_build_house_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if ((user.luna_points || 0) >= 800) {
      await updateUser(env, owner, { luna_points: (user.luna_points || 0) - 800, city_houses: (user.city_houses || 0) + 1 });
      await answerCallback(env, cb.id, "✅ خونه ساخته شد!", true);
      return handleCallback(env, { ...cb, data: `menu_city_${owner}` });
    }
    return answerCallback(env, cb.id, "❌ پوینت کمه!", true);
  }

  // ===== شکار موش =====
  if (data.startsWith('menu_mouse_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if (nowSec() - (user.last_mouse_time || 0) < 300) return answerCallback(env, cb.id, "۵ دقیقه صبر کن!", true);
    const holes = [];
    while (holes.length < 2) {
      const h = Math.floor(Math.random() * 6) + 1;
      if (!holes.includes(h)) holes.push(h);
    }
    await updateUser(env, owner, { mouse_correct: JSON.stringify(holes), last_mouse_time: nowSec() });
    const kb = { inline_keyboard: [
      [{ text: "🐁", callback_data: `mouse_1_${owner}`, style: "primary" }, { text: "🐁", callback_data: `mouse_2_${owner}`, style: "primary" }, { text: "🐁", callback_data: `mouse_3_${owner}`, style: "primary" }],
      [{ text: "🐁", callback_data: `mouse_4_${owner}`, style: "primary" }, { text: "🐁", callback_data: `mouse_5_${owner}`, style: "primary" }, { text: "🐁", callback_data: `mouse_6_${owner}`, style: "primary" }],
      [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]
    ] };
    return editMessageText(env, chat_id, message_id, "🐭 موش کجاست؟ روی یکی از موش‌ها بزن.", { reply_markup: kb });
  }

  if (data.startsWith('mouse_')) {
    const parts = data.split('_');
    const hole = parseInt(parts[1]);
    const owner = parseInt(parts.pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    let correct = [];
    try { correct = JSON.parse(user.mouse_correct || '[]'); } catch {}
    if (correct.length === 0) return answerCallback(env, cb.id, "بازی تمومه!", true);
    await updateUser(env, owner, { mouse_correct: '[]' });
    if (correct.includes(hole)) {
      const earned = Math.floor(Math.random() * 10) + 1;
      await updateUser(env, owner, { luna_points: (user.luna_points || 0) + earned });
      return editMessageText(env, chat_id, message_id, `🎯 بردی! ${earned} پوینت.`, { reply_markup: getBackKeyboard("menu_main", owner) });
    }
    return editMessageText(env, chat_id, message_id, `❌ باختی! موش تو ${correct[0]} و ${correct[1]} بود.`, { reply_markup: getBackKeyboard("menu_main", owner) });
  }

  // ===== لونا فرند =====
  if (data.startsWith('menu_luna_friend_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const friends = await env.DB.prepare('SELECT COUNT(*) as c FROM friends WHERE user_id = ?').bind(owner).first();
    const text = `🎀 <b>لونا فرند</b>\n\nتعداد دوستام: <b>${friends.c}</b> نفر\n\nبا دوستات هدیه رد و بدل کن و کلکسیونت رو کامل کن!`;
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [
      [{ text: "👥 لیست دوستان", callback_data: `friend_list_${owner}`, style: "primary" }, { text: "✨ کلکسیون من", callback_data: `friend_collection_${owner}`, style: "primary" }],
      [{ text: "🎁 راهنمای لونا فرند", callback_data: `friend_help_${owner}`, style: "success" }],
      [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]
    ] } });
  }

  if (data.startsWith('friend_help_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const text = "🎈 <b>راهنمای لونا فرند</b>\n\n<b>چطور دوست بشم؟</b>\nروی پیام طرف توی گروه ریپلای کن و بنویس: `دوست شو`\n\n<b>چطور هدیه بدم؟</b>\nبرو «مای لونا» → «هدیه غذا به دوستات» و روی اسم دوستت بزن.\n\n<b>هدیه‌های کلکسیونی:</b>\n`هدیه تدی` / `هدیه گیفت` / `هدیه ستاره` (با ریپلای)";
    return editMessageText(env, chat_id, message_id, text, { reply_markup: getBackKeyboard("menu_luna_friend", owner) });
  }

  if (data.startsWith('friend_list_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const res = await env.DB.prepare('SELECT friend_name FROM friends WHERE user_id = ? LIMIT 10').bind(owner).all();
    let text = "👥 <b>لیست دوستان</b>\n\n";
    if (!res.results || res.results.length === 0) text += "شما هنوز هیچ دوستی ندارید!\nبرای دوست شدن، روی پیام طرف توی گروه ریپلای کن و بنویس `دوست شو`";
    else res.results.forEach((f, i) => { text += `${i+1}. ${f.friend_name}\n`; });
    return editMessageText(env, chat_id, message_id, text, { reply_markup: getBackKeyboard("menu_luna_friend", owner) });
  }

  if (data.startsWith('friend_collection_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const res = await env.DB.prepare('SELECT name, sender_name FROM collection WHERE user_id = ? ORDER BY id DESC LIMIT 3').bind(owner).all();
    let text = "✨️ <b>کلکسیون من</b>\n\n";
    if (!res.results || res.results.length === 0) text += "هنوز هیچ هدیه‌ای نگرفتی!";
    else res.results.forEach((item, i) => { text += `${i+1}. از ${item.sender_name} یه ${item.name} گرفتی ݁ ˖Ი𐑼ֶָ֢\n`; });
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [
      [{ text: "آمار هدایا", callback_data: `friend_stats_${owner}`, style: "primary" }],
      [{ text: "بازگشت🔚", callback_data: `menu_luna_friend_${owner}`, style: "success" }]
    ] } });
  }

  if (data.startsWith('friend_stats_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const res = await env.DB.prepare('SELECT name FROM collection WHERE user_id = ?').bind(owner).all();
    const gift_counts = { "🧸": 0, "🎁": 0, "⭐️": 0 };
    if (res.results) for (const item of res.results) { if (gift_counts[item.name] !== undefined) gift_counts[item.name]++; }
    const text = `تعداد هدایای شما:\n\n🧸: ${gift_counts["🧸"]}\n🎁: ${gift_counts["🎁"]}\n⭐️: ${gift_counts["⭐️"]}`;
    return editMessageText(env, chat_id, message_id, text, { reply_markup: getBackKeyboard("friend_collection", owner) });
  }

  // ===== لونا ارز =====
  if (data.startsWith('menu_exchange_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if (!user) return answerCallback(env, cb.id, "اول /start بزن.", true);
    const price = LUNA_COIN_PRICE;
    const text = `💶 <b>لونا ارز (بیزینس)</b>\n\n📈 قیمت لحظه‌ای هر لونا کوین: <b>${price.toFixed(2)}</b> لونا پوینت\n🪙 موجودی لونا کوین شما: <b>${user.luna_coin || 0}</b>\n💰 موجودی لونا پوینت شما: <b>${user.luna_points || 0}</b>\n\n💡 <b>راهنما:</b>\n🔹 با خرید لونا کوین، می‌تونی بعداً با قیمت بالاتر بفروشی و سود کنی.\n🔹 قیمت هر چند لحظه تغییر می‌کنه!\n🔹 هر ۱ لونا کوین = ${price.toFixed(2)} لونا پوینت`;
    const kb = { inline_keyboard: [
      [{ text: "🛒 خرید ۱ لونا کوین", callback_data: `exchange_buy_1_${owner}`, style: "success" }, { text: "🛒 خرید ۱۰ لونا کوین", callback_data: `exchange_buy_10_${owner}`, style: "success" }],
      [{ text: "💸 فروش ۱ لونا کوین", callback_data: `exchange_sell_1_${owner}`, style: "danger" }, { text: "💸 فروش همه لونا کوین", callback_data: `exchange_sell_all_${owner}`, style: "danger" }],
      [{ text: "🔄 بروزرسانی قیمت", callback_data: `exchange_refresh_${owner}`, style: "primary" }],
      [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]
    ] };
    try { return editMessageText(env, chat_id, message_id, text, { reply_markup: kb }); }
    catch (e) { return answerCallback(env, cb.id, "قیمت هنوز تغییر نکرده! چند لحظه دیگه امتحان کن."); }
  }

  if (data.startsWith('exchange_refresh_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    LUNA_COIN_PRICE = Math.max(0.1, parseFloat((LUNA_COIN_PRICE + (Math.random() - 0.5) * 0.1).toFixed(2)));
    await answerCallback(env, cb.id, "🔄 قیمت بروزرسانی شد!");
    return handleCallback(env, { ...cb, data: `menu_exchange_${owner}` });
  }

  if (data.startsWith('exchange_buy_')) {
    const parts = data.split('_');
    const amount = parseInt(parts[2]);
    const owner = parseInt(parts[3]);
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if (!user) return answerCallback(env, cb.id, "اول /start بزن.", true);
    const total_cost = Math.floor(LUNA_COIN_PRICE * amount);
    if ((user.luna_points || 0) < total_cost) return answerCallback(env, cb.id, `❌ پوینت کافی نداری! نیاز: ${total_cost} لونا پوینت`, true);
    await updateUser(env, owner, { luna_points: (user.luna_points || 0) - total_cost, luna_coin: (user.luna_coin || 0) + amount });
    await answerCallback(env, cb.id, `✅ ${amount} لونا کوین خریدی! (${total_cost} پوینت)`, true);
    return handleCallback(env, { ...cb, data: `menu_exchange_${owner}` });
  }

  if (data.startsWith('exchange_sell_')) {
    const parts = data.split('_');
    const owner = parseInt(parts[parts.length - 1]);
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if (!user) return answerCallback(env, cb.id, "اول /start بزن.", true);
    const user_coins = user.luna_coin || 0;
    let sell_amount;
    if (data.startsWith('exchange_sell_all')) {
      if (user_coins <= 0) return answerCallback(env, cb.id, "❌ لونا کوین نداری!", true);
      sell_amount = user_coins;
    } else {
      sell_amount = parseInt(parts[2]);
      if (user_coins < sell_amount) return answerCallback(env, cb.id, `❌ لونا کوین کافی نداری! موجودی: ${user_coins}`, true);
    }
    const earned = Math.floor(LUNA_COIN_PRICE * sell_amount);
    await updateUser(env, owner, { luna_points: (user.luna_points || 0) + earned, luna_coin: user_coins - sell_amount });
    await answerCallback(env, cb.id, `✅ ${sell_amount} لونا کوین فروختی! (${earned} پوینت گرفتی)`, true);
    return handleCallback(env, { ...cb, data: `menu_exchange_${owner}` });
  }

  // ===== لیدربرد =====
  if (data.startsWith('menu_leaderboard_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const text = "🏆 <b>لیدربرد</b>\n\nکدوم لیدربرد رو می‌خوای ببینی؟";
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [
      [{ text: "لیدربرد همین گروه🐮", callback_data: `leaderboard_group_${owner}`, style: "primary" }, { text: "کامیونیتی لونا🌙", callback_data: `leaderboard_community_${owner}`, style: "primary" }],
      [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]
    ] } });
  }

  if (data.startsWith('leaderboard_community_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const top_users = await env.DB.prepare('SELECT name, luna_points, luna_level, luna_age FROM users ORDER BY luna_points DESC LIMIT 10').all();
    let text = "🌙 <b>کامیونیتی لونا - ۱۰ برتر</b>\n\n👑 <b>کاربران برتر (بر اساس لونا پوینت):</b>\n";
    if (!top_users.results || top_users.results.length === 0) text += "هنوز کاربری نیست.\n";
    else top_users.results.forEach((u, i) => {
      const medal = i === 0 ? "🥇" : i === 1 ? "🥈" : i === 2 ? "🥉" : `${i+1}.`;
      text += `${medal} ${u.name || 'بی‌نام'} - <b>${(u.luna_points || 0).toLocaleString()}</b> پوینت | سطح ${u.luna_level} | سن ${u.luna_age}\n`;
    });
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [[{ text: "🔙 بازگشت", callback_data: `menu_leaderboard_${owner}`, style: "success" }]] } });
  }

  if (data.startsWith('leaderboard_group_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    if (!chat_id.toString().startsWith('-')) return answerCallback(env, cb.id, "❌ این لیدربرد فقط توی گروه‌ها قابل مشاهده است!", true);
    const top_users = await env.DB.prepare('SELECT name, luna_points, luna_level, luna_age FROM users WHERE last_chat_id = ? ORDER BY luna_points DESC LIMIT 10').bind(chat_id).all();
    let text = "🐮 <b>لیدربرد این گروه</b>\n\n";
    if (!top_users.results || top_users.results.length === 0) text += "❌ <b>هنوز هیچ کاربری توی این گروه ثبت‌نام نکرده!</b>\n\n💡 <b>راهنما:</b> کاربرایی که توی این گروه بازی می‌کنن یا پیام می‌دن، توی این لیست قرار می‌گیرن.\nاگه جدیداً عضو شدی، یه بار /start بزن یا یه پیام توی گروه بفرست تا توی لیست بیای.";
    else {
      text += "👑 <b>۱۰ برتر این گروه (بر اساس لونا پوینت):</b>\n\n";
      top_users.results.forEach((u, i) => {
        const medal = i === 0 ? "🥇" : i === 1 ? "🥈" : i === 2 ? "🥉" : `${i+1}.`;
        text += `${medal} ${u.name || 'بی‌نام'} - <b>${(u.luna_points || 0).toLocaleString()}</b> پوینت | سطح ${u.luna_level} | سن ${u.luna_age}\n`;
      });
    }
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [[{ text: "🔙 بازگشت", callback_data: `menu_leaderboard_${owner}`, style: "success" }]] } });
  }

  // ===== بانک =====
  if (data.startsWith('menu_bank_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if (!user) return answerCallback(env, cb.id, "اول /start بزن.", true);
    const level = user.bank_level || 1;
    const balance = user.bank_balance || 0;
    const cap = getBankCap(level);
    const text = `🏦 <b>بانک لونا</b>\n\n📊 سطح بانک: <b>${level}</b>\n💳 موجودی: <b>${balance}</b> / <b>${cap}</b> لونا پوینت\n💰 مالیات: <b>${Math.round(BANK_TAX * 100)}٪</b>\n\n`;
    const kb = [];
    if (balance > 0) kb.push([{ text: "💸 برداشت", callback_data: `bank_withdraw_${owner}`, style: "danger" }]);
    kb.push([{ text: "💰 واریز", callback_data: `bank_deposit_${owner}`, style: "success" }]);
    if (level < 5) {
      const next_cost = BANK_LEVELS[level + 1].upgrade_cost;
      kb.push([{ text: `⬆️ ارتقا به سطح ${level+1} (${next_cost} پوینت)`, callback_data: `bank_upgrade_${owner}`, style: "primary" }]);
    }
    kb.push([{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]);
    return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: kb } });
  }

  if (data.startsWith('bank_upgrade_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const level = user.bank_level || 1;
    if (level >= 5) return answerCallback(env, cb.id, "❌ بانک شما به حداکثر سطح رسیده!", true);
    const next_cost = BANK_LEVELS[level + 1].upgrade_cost;
    if ((user.luna_points || 0) < next_cost) return answerCallback(env, cb.id, `❌ پوینت کافی نداری! نیاز: ${next_cost}`, true);
    await updateUser(env, owner, { luna_points: (user.luna_points || 0) - next_cost, bank_level: level + 1 });
    await answerCallback(env, cb.id, `✅ بانک به سطح ${level + 1} ارتقا یافت!`, true);
    return handleCallback(env, { ...cb, data: `menu_bank_${owner}` });
  }

  if (data.startsWith('bank_deposit_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    return editMessageText(env, chat_id, message_id, `💰 <b>واریز به بانک</b>\n\nدستور زیر رو بفرست:\n\`واریز بانک [مبلغ]\`\nمثال: \`واریز بانک 100\`\n\n⚠️ توجه: <b>${Math.round(BANK_TAX * 100)}٪ مالیات</b> از مبلغ واریزی کم میشه.`, { reply_markup: getBackKeyboard("menu_bank", owner) });
  }

  if (data.startsWith('bank_withdraw_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    return editMessageText(env, chat_id, message_id, `💸 <b>برداشت از بانک</b>\n\nدستور زیر رو بفرست:\n\`برداشت بانک [مبلغ]\`\nمثال: \`برداشت بانک 100\`\n\n⚠️ توجه: <b>${Math.round(BANK_TAX * 100)}٪ مالیات</b> از مبلغ برداشتی کم میشه.`, { reply_markup: getBackKeyboard("menu_bank", owner) });
  }

  // ===== ادمین =====
  if (data === 'admin_stats' && ADMINS.includes(user_id)) {
    const total_users = await env.DB.prepare('SELECT COUNT(*) as c FROM users').first();
    const blocked = await env.DB.prepare('SELECT COUNT(*) as c FROM users WHERE is_blocked = 1').first();
    const total_points = await env.DB.prepare('SELECT SUM(luna_points) as s FROM users').first();
    const total_cats = await env.DB.prepare('SELECT SUM(cats) as s FROM users').first();
    const text = `📊 <b>آمار کلی ربات</b>\n\n👥 کل کاربران: <b>${total_users.c}</b>\n🚫 بلاک شده‌ها: <b>${blocked.c}</b>\n💰 مجموع پوینت‌ها: <b>${(total_points.s || 0).toLocaleString()}</b>\n🐱 مجموع گربه‌ها: <b>${(total_cats.s || 0).toLocaleString()}</b>\n`;
    return editMessageText(env, chat_id, message_id, text, { reply_markup: getAdminKeyboard() });
  }

  if (data === 'admin_broadcast_help' && ADMINS.includes(user_id)) {
    return editMessageText(env, chat_id, message_id, "📢 <b>ارسال پیام همگانی:</b>\nبرای ارسال متن: `/send متن شما`\nبرای فوروارد پست: روی پست ریپلای کن و بنویس `/send`");
  }

  if (data === 'admin_charge_help' && ADMINS.includes(user_id)) {
    return editMessageText(env, chat_id, message_id, "💰 <b>راهنمای شارژ/کسر:</b>\nبا آیدی: `شارژ پوینت 123456789 9999`\nبا ریپلای: `+ شارژ پوینت 9999`");
  }

  // ===== فایت join =====
  if (data.startsWith('fight_join_')) {
    const fight_id = data.split('_')[2];
    const fight = await env.DB.prepare('SELECT * FROM fights WHERE fight_id = ?').bind(fight_id).first();
    if (!fight) return answerCallback(env, cb.id, "❌ این فایت وجود نداره یا حذف شده.", true);
    if (fight.status !== 'waiting') return answerCallback(env, cb.id, "❌ این فایت پر شده یا منقضی شده است.", true);
    if (nowSec() - parseInt(fight_id) > 300) {
      await env.DB.prepare('UPDATE fights SET status = ? WHERE fight_id = ?').bind('expired', fight_id).run();
      return answerCallback(env, cb.id, "⏰ زمان این فایت تموم شده! یه فایت جدید بساز.", true);
    }
    if (user_id === fight.starter_id) return answerCallback(env, cb.id, "❌ نمیتونی با خودت بجنگی!", true);
    const user = await getUser(env, user_id);
    if (!user) return answerCallback(env, cb.id, "❌ اول /start بزن.", true);
    if ((user.luna_points || 0) < fight.amount) return answerCallback(env, cb.id, `❌ پوینت کافی نداری! نیاز: ${fight.amount}`, true);
    const updated = await env.DB.prepare('UPDATE fights SET status = ?, opponent_id = ?, opponent_name = ? WHERE fight_id = ? AND status = ?')
      .bind('processing', user_id, user.name, fight_id, 'waiting').run();
    if (updated.meta.changes === 0) return answerCallback(env, cb.id, "❌ این فایت پر شده یا یکی دیگه زودتر زده!", true);
    const winner_id = Math.random() < 0.5 ? fight.starter_id : user_id;
    const loser_id = winner_id === user_id ? fight.starter_id : user_id;
    const winner_user = await getUser(env, winner_id);
    const loser_user = await getUser(env, loser_id);
    if (loser_user && (loser_user.luna_points || 0) >= fight.amount) {
      await updateUser(env, loser_id, { luna_points: (loser_user.luna_points || 0) - fight.amount });
      await updateUser(env, winner_id, { luna_points: (winner_user.luna_points || 0) + fight.amount });
      await env.DB.prepare('UPDATE fights SET status = ?, winner_id = ? WHERE fight_id = ?').bind('finished', winner_id, fight_id).run();
      try { await deleteMessage(env, chat_id, message_id); } catch {}
      return sendMessage(env, chat_id, `|-نتیجه لونا فایت 🎀\n|--وینر 🎉 : ${getMentionHtml(winner_user.name, winner_id)} .✦ ݁˖\n|---لوزر 😖 : ${getMentionHtml(loser_user.name, loser_id)}\n-> انتقال <b>${fight.amount} لونا پوینت</b> به ${getMentionHtml(winner_user.name, winner_id)} انجام شد . >⩊<.ᐟ`);
    }
    await env.DB.prepare('UPDATE fights SET status = ? WHERE fight_id = ?').bind('finished', fight_id).run();
    try { await deleteMessage(env, chat_id, message_id); } catch {}
    return sendMessage(env, chat_id, "❌ فایت به دلیل خطای سیستمی لغو شد.");
  }

  // ===== کوکی به لونا =====
  if (data.startsWith('give_patch_to_luna_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if ((user.patch_patch || 0) > 0) {
      const new_hunger = Math.min(100, (user.luna_hunger || 0) + 50);
      await updateUser(env, owner, { patch_patch: (user.patch_patch || 0) - 1, luna_hunger: new_hunger });
      try { await editMessageCaption(env, chat_id, message_id, "مرسی سیرم کردییی:))", { reply_markup: { inline_keyboard: [] } }); } catch {}
      return answerCallback(env, cb.id, "مرسی سیرم کردییی:))", true);
    }
    return answerCallback(env, cb.id, "❌ پچ‌پچ نداری!", true);
  }

  return answerCallback(env, cb.id, "این بخش هنوز پیاده‌سازی نشده!", true);
}

async function runBackgroundTasks(env) {
  const now = nowSec();
  try {
    const usersWithCats = await env.DB.prepare('SELECT * FROM users WHERE male_cats >= 1 AND female_cats >= 1 AND milk > 0').all();
    for (const u of usersWithCats.results) {
      if (now - (u.last_cat_birth || 0) >= 86400) {
        const kittens = Math.floor(Math.random() * 3) + 1;
        await updateUser(env, u.user_id, { last_cat_birth: now, kittens: (u.kittens || 0) + kittens, milk: (u.milk || 0) - 1 });
        try { await sendMessage(env, u.user_id, `🐱 <b>خبر خوش!</b>\nگربه‌هات ${kittens} تا بچه گربه به دنیا آوردن! (۱ شیر مصرف شد)`); } catch {}
      }
    }
    const usersWithKittens = await env.DB.prepare('SELECT * FROM users WHERE kittens > 0 AND sick_kitten = 0').all();
    for (const u of usersWithKittens.results) {
      if (Math.random() < 0.05) {
        await updateUser(env, u.user_id, { sick_kitten: 1 });
        const kb = { inline_keyboard: [[{ text: "پرداخت ۱۰ سکه D:", callback_data: `heal_kitten_${u.user_id}`, style: "success" }], [{ text: "بزار بمیره:)", callback_data: `kill_kitten_${u.user_id}`, style: "danger" }]] };
        try { await sendMessage(env, u.user_id, "🦠 <b>بچه گربه‌ت مریض شده!</b>\nهزینه دوای اون ۱۰ لونا پوینت هست.", { reply_markup: kb }); } catch {}
      }
    }
    const usersWithCity = await env.DB.prepare('SELECT * FROM users WHERE city_population > 0').all();
    for (const u of usersWithCity.results) {
      if (now - (u.last_city_rent || 0) >= 86400) {
        const pop = u.city_population || 0;
        const houses = u.city_houses || 0;
        if (pop > houses) {
          const deaths = pop - houses;
          await updateUser(env, u.user_id, { city_population: houses, last_city_rent: now });
          try { await sendMessage(env, u.user_id, `❄️🔥 <b>فاجعه در شهر!</b>\n<b>${deaths} عدد نفر بخاطر نداشتن خونه مردن:)</b>`); } catch {}
        } else {
          const rent_cost = pop * 20;
          if ((u.luna_points || 0) >= rent_cost) {
            await updateUser(env, u.user_id, { luna_points: (u.luna_points || 0) - rent_cost, last_city_rent: now });
            try { await sendMessage(env, u.user_id, `🏙️ <b>اجاره پرداخت شد!</b>\n${rent_cost} پوینت بابت ${pop} نفر.`); } catch {}
          } else {
            await updateUser(env, u.user_id, { city_population: 0, last_city_rent: now });
            try { await sendMessage(env, u.user_id, "💸 <b>ورشکستگی!</b>\nپوینت کافی نداشتی و فمبوی‌ها رفتن!"); } catch {}
          }
        }
      }
    }
    const usersWithFactory = await env.DB.prepare('SELECT * FROM users WHERE factory_level >= 1').all();
    for (const u of usersWithFactory.results) {
      const fl = u.factory_level || 1;
      const produce_time = (15 - (fl - 1)) * 60;
      if (now - (u.last_factory_produce || 0) >= produce_time) {
        await updateUser(env, u.user_id, { last_factory_produce: now, patch_patch: (u.patch_patch || 0) + 10 });
        try { await sendMessage(env, u.user_id, "🍪 <b>کارخانه ۱۰ بیسکوئیت تولید کرد!</b>"); } catch {}
      }
    }
  } catch (e) { console.error('Cron error:', e); }
}
