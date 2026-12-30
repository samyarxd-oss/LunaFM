import { tg, sendMessage, editMessageText, answerCallback, getChatMember, sendPhoto, deleteMessage } from './telegram.js';
import { getUser, createUser, updateUser, getUserState, setUserState, clearUserState } from './db.js';

const BAD_WORDS = ["فحش", "مادر", "کوس", "کیر", "جنده", "خارکسه", "حرومزاده", "بی ناموس", "سگ", "حرومی", "کونی", "کس"];
const ADMINS = [8222258608, 8871307379, 8819768041];
let LUNA_COIN_PRICE = 5.0;

// لیست emoji_id های پرمیوم (فمبوی)
const PREMIUM_EMOJI_IDS = [
  "5364350054612119829","5366305669186101194","5366409044753945794","5366479795750214143",
  "5366536682592052022","5366194665756333993","5364099666608694656","5366149753283319746",
  "5364153761721785175","5366373233316632741","5366543764993123365","5366176300476179758",
  "5366090169202027983","5364007844502871711","5363861244384155230","5366040480725375888",
  "5366400918675824529","5364019711497510530","5364135774398751067","5366094923730822122",
  "5366522874272194606","5366344409791110251","5366498169620304445","5366241781547572960",
  "5366222299575917597","5363986279472076470","5366391005891308047","5364300284531093328",
  "5363833374341372320","5366382050884490959","5366444263485773894","5368827012557346954",
  "5368616353001413461","5368768871585061178","5368297490334388590","5368547526150495382",
  "5368327782738727962","5371023871149378000","5371080556127752893"
];

function randomEmojiId() {
  return PREMIUM_EMOJI_IDS[Math.floor(Math.random() * PREMIUM_EMOJI_IDS.length)];
}

// تبدیل ایموجی معمولی به ایموجی پرمیوم رندوم (بدون نمایش آیدی)
function pe(emoji) {
  return `<tg-emoji emoji-id="${randomEmojiId()}">${emoji}</tg-emoji>`;
}

function nowSec() { return Math.floor(Date.now() / 1000); }

// دکمه‌های رنگی
function btn(text, data, style) {
  const b = { text, callback_data: data };
  if (style) b.style = style;
  return b;
}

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
      await sendMessage(env, user_id, `🎉 <b>شهر فمبوی‌ها برات باز شد✅️</b>\nلونا به ۱۰ سالگی رسید و ۱۰۰۰ لونا پوینت هدیه گرفت!`);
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
  if (update.message) return handleMessage(env, update.message);
  if (update.callback_query) return handleCallback(env, update.callback_query);
}

async function handleMessage(env, msg) {
  const user_id = msg.from.id;
  const chat_id = msg.chat.id;
  const text = (msg.text || '').trim();
  const lower = text.toLowerCase();
  const isPrivate = msg.chat.type === 'private';

  if (msg.chat.type === 'group' || msg.chat.type === 'supergroup') {
    const u = await getUser(env, user_id);
    if (u) await updateUser(env, user_id, { last_chat_id: chat_id });
  }

  if (text === '/start' || lower.startsWith('/start@')) {
    if (!(await isMember(env, user_id))) {
      return sendMessage(env, chat_id, 'لطفاً اول در کانال ما عضو شوید:', { reply_markup: getJoinKeyboard() });
    }
    if (isPrivate) {
      const welcome = `${pe("😶")} درود ! من لونام\n${pe("👈👉")} من یه فمبویم\nاگه میخوای منو بشناسی منو باید بیاری تو گروهتون !\nآیدی من یعنی @LunaFMbot رو بده بهش و بگو منو عضو کنه^^\nاگه خودت مالکی کافیه بزنی رو دکمه زیر 👇`;
      await sendMessage(env, chat_id, welcome, {
        reply_markup: { inline_keyboard: [[{ text: "➕ افزودن به گروه", url: "https://t.me/LunaFMbot?startgroup=true", style: "success" }]] }
      });
    } else {
      await sendMessage(env, chat_id, `${pe("👈👉")} من لونام :) یه فمبوی بازیگوش !\nاگه میخوای باهام ارتباط بگیری باید بلد باشی چطوری باهام رفتار کنی^^ و اگر نه باهات دوست نمیشم${pe("😶")}\nکافیه از /help استفاده کنی !`);
      const user = await getUser(env, user_id);
      if (!user) {
        await sendMessage(env, chat_id, `س-سلام :) فکر کنم تو قراره صاحاب من باشی^^ اسم منو چی میزاری؟${pe("😶")}`);
        await setUserState(env, user_id, 'waiting_for_name');
      } else {
        await sendMessage(env, chat_id, `خوش برگشتی ${user.name}! ${pe("🐱")}`, { reply_markup: getMainKeyboard(user_id) });
      }
    }
    return;
  }

  if (text === '/admin' && ADMINS.includes(user_id)) {
    return sendMessage(env, chat_id, `👑 <b>پنل مدیریت مخفی</b>\nاز دکمه‌های زیر استفاده کنید:`, { reply_markup: getAdminKeyboard() });
  }

  if (text === '/help' || lower === 'راهنما' || lower === 'help') {
    const helpText =
      `${pe("🌙")} <b>راهنمای کامل لونا</b>\n\n` +
      `<b>دستورات متنی:</b>\n` +
      `\`لونا\` / \`لونا پوینت\`: گرفتن پوینت\n` +
      `\`ناز\`: نوازش لونا\n` +
      `\`پنل\` / \`مای لونا\`: دیدن وضعیت\n` +
      `\`لونا فایت [عدد]\`: شرط‌بندی\n` +
      `\`دوست شو\`: دوست شدن (با ریپلای)\n` +
      `\`هدیه تدی/گیفت/ستاره\`: هدیه دادن (با ریپلای)\n` +
      `\`دزدی\`: دزدی از کاربر (با ریپلای)\n` +
      `\`انتقال [عدد]\`: انتقال پوینت (با ریپلای)\n` +
      `\`واریز بانک [مبلغ]\` / \`برداشت بانک [مبلغ]\`\n\n` +
      `از منوی زیر هم می‌تونی استفاده کنی:`;
    return sendMessage(env, chat_id, helpText, { reply_markup: getMainKeyboard(user_id) });
  }

  if (text === 'پنل' || text === 'مای لونا') {
    const user = await getUser(env, user_id);
    if (!user) return sendMessage(env, chat_id, "اول /start رو بزن.");
    await processUserStats(env, user_id);
    const u = await getUser(env, user_id);
    const xpBar = getXpBar(u.luna_xp || 0);
    const totalCats = (u.male_cats || 0) + (u.female_cats || 0) + (u.kittens || 0);
    const panelText =
      `${pe("👤")} <b>پنل شما</b>\n` +
      `${pe("📛")} اسم لونا: <b>${u.name}</b>\n` +
      `${pe("👈👉")} <b>سطح : ${u.luna_level}</b>  XP: ${xpBar}\n` +
      `${pe("🎂")} سن لونا: ${u.luna_age} سال\n` +
      `${pe("💰")} پوینت: <b>${u.luna_points}</b>\n` +
      `${pe("🪙")} ارز: <b>${u.luna_coin}</b>\n` +
      `${pe("🍼")} گشنگی: <b>${u.luna_hunger}٪</b>\n` +
      `${pe("🏙️")} جمعیت: ${u.city_population} | خونه: ${u.city_houses}\n` +
      `${pe("🍪")} پچ‌پچ: ${u.patch_patch} | کارخانه: لول ${u.factory_level}\n` +
      `${pe("🐱")} تعداد کل گربه‌ها: ${totalCats} عدد`;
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
      return sendMessage(env, chat_id, `${pe("😖")} هنوز خستم! ${60 - (nowSec() - last_pet)} ثانیه دیگه دوباره نازم کن...`);
    }
    const earned = Math.floor(Math.random() * 20) + 1;
    await updateUser(env, user_id, { luna_points: (user.luna_points || 0) + earned, last_luna_pet: nowSec() });
    await addXpAndCheckLevel(env, user_id, 1);
    return sendMessage(env, chat_id, `م-مرسی نازم کردی${pe("😖")}:) بیا این <b>${earned}</b> لونا پوینت مال تو ${pe("🐈‍⬛️")}`);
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
    const fight_id = String(nowSec());
    await env.DB.prepare(`INSERT INTO fights (fight_id, starter_id, starter_name, amount, status, chat_id, created_at) VALUES (?, ?, ?, ?, 'waiting', ?, ?)`)
      .bind(fight_id, user_id, user.name, amount, chat_id, nowSec()).run();
    const mention = getMentionHtml(user.name, user_id);
    return sendMessage(env, chat_id, `${pe("⚔️")} <b>لونا فایت شروع شد!</b>\nشرط: <b>${amount} لونا پوینت</b>\nچه کسی جرات داره با ${mention} بجنگه؟! 👇`, {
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
    return sendMessage(env, chat_id, `دزدی با موفقیت انجام شد${pe("😼")} <b>${steal_amount}</b> لونا پوینت از ${mention} دزدیدیم${pe("🥷")}`);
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
    return sendMessage(env, chat_id, `${pe("💸")} <b>انتقال انجام شد!</b>\n${getMentionHtml(sender.name, user_id)} <b>${amount}</b> لونا پوینت به ${getMentionHtml(receiver.name, receiver_id)} داد! ${pe("🎀")}`);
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
    return sendMessage(env, chat_id, `${pe("🎀")} <b>دوستی جدید!</b>\n${getMentionHtml(sender.name, user_id)} و ${getMentionHtml(target.name, target_id)} حالا با هم دوست شدن! .✦ ݁˖`);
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
    return sendMessage(env, chat_id, `${pe("🎁")} <b>هدیه ارسال شد!</b>\n${getMentionHtml(sender.name, user_id)} یک ${gift_emojis[gift_name]} برای ${getMentionHtml(target.name, target_id)} فرستاد! .✦ ݁˖`);
  }

  if (lower.startsWith('واریز بانک ')) {
    const m = text.match(/\d+/);
    if (!m) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `واریز بانک 100`");
    const amount = parseInt(m[0]);
    if (amount <= 0) return sendMessage(env, chat_id, "❌ مقدار باید بیشتر از صفر باشه!");
    const user = await getUser(env, user_id);
    if (!user) return sendMessage(env, chat_id, "❌ اول /start بزن.");
    const cap = getBankCap(user.bank_level || 1);
    const tax = Math.floor(amount * 0.05);
    const net = amount - tax;
    if ((user.bank_balance || 0) + net > cap) return sendMessage(env, chat_id, `❌ سقف بانک شما ${cap} پوینته!`);
    if ((user.luna_points || 0) < amount) return sendMessage(env, chat_id, `❌ پوینت کافی نداری! موجودی: ${user.luna_points || 0}`);
    await updateUser(env, user_id, { luna_points: (user.luna_points || 0) - amount, bank_balance: (user.bank_balance || 0) + net });
    return sendMessage(env, chat_id, `${pe("✅")} <b>واریز موفق!</b>\n${pe("💰")} مبلغ: ${amount}\n${pe("💸")} مالیات: ${tax}\n${pe("💳")} واریز شده: <b>${net}</b>\n${pe("🏦")} موجودی بانک: <b>${(user.bank_balance || 0) + net}</b> / ${cap}`);
  }

  if (lower.startsWith('برداشت بانک ')) {
    const m = text.match(/\d+/);
    if (!m) return sendMessage(env, chat_id, "❌ فرمت اشتباه. مثال: `برداشت بانک 100`");
    const amount = parseInt(m[0]);
    if (amount <= 0) return sendMessage(env, chat_id, "❌ مقدار باید بیشتر از صفر باشه!");
    const user = await getUser(env, user_id);
    if (!user) return sendMessage(env, chat_id, "❌ اول /start بزن.");
    if ((user.bank_balance || 0) < amount) return sendMessage(env, chat_id, `❌ موجودی بانک کافی نیست! موجودی: ${user.bank_balance || 0}`);
    const tax = Math.floor(amount * 0.05);
    const net = amount - tax;
    await updateUser(env, user_id, { luna_points: (user.luna_points || 0) + net, bank_balance: (user.bank_balance || 0) - amount });
    return sendMessage(env, chat_id, `${pe("✅")} <b>برداشت موفق!</b>\n${pe("💰")} مبلغ: ${amount}\n${pe("💸")} مالیات: ${tax}\n${pe("💳")} به موجودی اضافه شد: <b>${net}</b>\n${pe("🏦")} موجودی بانک: <b>${(user.bank_balance || 0) - amount}</b>`);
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
    return sendMessage(env, chat_id, `${pe("✅")} <b>ارسال تمام شد!</b>\nموفق: ${success}\nناموفق: ${failed}`);
  }

  if ((lower.startsWith('شارژ پوینت ') || lower.startsWith('+ شارژ پوینت ')) && ADMINS.includes(user_id)) {
    const m = text.match(/\d+/);
    if (!m) return sendMessage(env, chat_id, "❌ مثال: `+ شارژ پوینت 500`");
    const amount = parseInt(m[0]);
    let target_uid;
    if (msg.reply_to_message) target_uid = msg.reply_to_message.from.id;
    else {
      const nums = text.match(/\d+/g);
      target_uid = nums && nums.length > 1 ? parseInt(nums[nums.length - 1]) : parseInt(nums[0]);
    }
    const target_user = await getUser(env, target_uid);
    if (!target_user) return sendMessage(env, chat_id, "❌ کاربر پیدا نشد!");
    await updateUser(env, target_uid, { luna_points: (target_user.luna_points || 0) + amount });
    return sendMessage(env, chat_id, `✅ ${amount} لونا پوینت به ${target_user.name} اضافه شد.`);
  }

  if ((lower.startsWith('کسر پوینت ') || lower.startsWith('- کسر پوینت ')) && ADMINS.includes(user_id)) {
    const m = text.match(/\d+/);
    if (!m) return sendMessage(env, chat_id, "❌ مثال: `- کسر پوینت 500`");
    const amount = parseInt(m[0]);
    let target_uid;
    if (msg.reply_to_message) target_uid = msg.reply_to_message.from.id;
    else {
      const nums = text.match(/\d+/g);
      target_uid = nums && nums.length > 1 ? parseInt(nums[nums.length - 1]) : parseInt(nums[0]);
    }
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

  const state = await getUserState(env, user_id);
  if (state === 'waiting_for_name' && text && !text.startsWith('/')) {
    if (!isPrivate) return;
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
    return sendMessage(env, chat_id, `وقتی گفت بگو یعنی الان اسمم <b>${text}</b> شده؟؟؟ چه باحاله${pe("🤗")}`, {
      reply_markup: getMainKeyboard(user_id)
    });
  }
}

function getBankCap(level) {
  const caps = {1: 50, 2: 100, 3: 200, 4: 400, 5: 5000};
  return caps[level] || 50;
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
  const hunger_warning = (user.luna_hunger || 100) < 50 ? `\n\nکم کم داره گشنم میشه${pe("😖")}${pe("🍔")} بریم برام غذا بکیر با از دکمه پایین واسم کوکی بگیر بخورم 👈👉:)` : "";
  const gallery = [
    { photo: "https://i.postimg.cc/jd6CJ7XP/In-Shot-20261212-034926121.jpg", caption: `H-Hey Hi ! چطوری${pe("🥺")}\nبفرما <b>${earned} لونا پوینت</b> :)${hunger_warning}` },
    { photo: "https://i.postimg.cc/sXwR55X7/In-Shot-20261212-042157285.jpg", caption: `𝖣𝗈ᑲɑ𝗋౿ <b>${earned} لونا پوینت</b> ִ ࣪𖤐.ᐟ${hunger_warning}` },
    { photo: "https://i.postimg.cc/7L14YFyf/In-Shot-20261212-042237185.jpg", caption: `Hꪱׁׅ <b>${earned} لونا پوینت</b> ⋆˚꩜｡${hunger_warning}` },
    { photo: "https://i.postimg.cc/QMZsDXwW/In-Shot-20261212-042301689.jpg", caption: `انقدر صدام نکن بیترادب${pe("😿")} <b>${earned} لونا پوینت</b>${hunger_warning}` }
  ];
  const chosen = gallery[Math.floor(Math.random() * gallery.length)];
  const luna_kb = { inline_keyboard: [[{ text: "🍪 کوکی", callback_data: `give_patch_to_luna_${user_id}`, style: "success" }, { text: "➕ افزودن به گروه", url: "https://t.me/LunaFMbot?startgroup=true", style: "success" }]] };
  try {
    await sendPhoto(env, chat_id, chosen.photo, chosen.caption, { reply_markup: luna_kb });
  } catch {
    await sendMessage(env, chat_id, chosen.caption, { reply_markup: luna_kb });
  }
}

async function handleCallback(env, cb) {
  const data = cb.data || '';
  const user_id = cb.from.id;
  const chat_id = cb.message.chat.id;
  const message_id = cb.message.message_id;

  if (data === 'check_join') {
    if (await isMember(env, user_id)) return editMessageText(env, chat_id, message_id, "✅ عضو شدی! حالا /start رو بزن.");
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
    const xpBar = getXpBar(user.luna_xp || 0);
    const totalCats = (user.male_cats || 0) + (user.female_cats || 0) + (user.kittens || 0);
    const text =
      `${pe("😖")} <b>مای لونا</b>\n\n` +
      `${pe("📛")} <b>اسم لونا:</b> ${user.name}\n` +
      `${pe("👈👉")} <b>سطح : ${user.luna_level}</b>  XP: ${xpBar}\n` +
      `${pe("🎂")} <b>سن:</b> ${user.luna_age} سال\n` +
      `${pe("💰")} <b>لونا پوینت:</b> ${user.luna_points}\n` +
      `${pe("🍼")} <b>گشنگی:</b> ${user.luna_hunger}٪\n` +
      `${pe("🐱")} <b>تعداد کل گربه‌ها:</b> ${totalCats} عدد\n`;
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
    return editMessageText(env, chat_id, message_id, `📝 <b>تغییر اسم لونا</b>\n\nاسم جدید لونا رو به صورت متن و <b>حداکثر ۱۰ کلمه</b> بفرست:\n(هزینه: ۵۰ لونا پوینت)`, { reply_markup: getBackKeyboard("menu_my_luna", owner) });
  }

  if (data.startsWith('my_luna_fridge_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const text = `${pe("🧊")} <b>یخچال لونا</b>\n\n${pe("🥛")} شیر: ${user.milk || 0}\n${pe("🍓")} توت‌فرنگی: ${user.strawberry || 0}\n${pe("🍰")} کیک: ${user.cake || 0}\n${pe("🍪")} پچ‌پچ: ${user.patch_patch || 0}\n`;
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
      return editMessageText(env, chat_id, message_id, `🍽️ <b>غذا دادن به لونا</b>\n\nشما هیچ غذایی توی یخچال ندارید!\nاز سوپرمارکت خرید کنید.`, { reply_markup: getBackKeyboard("menu_my_luna", owner) });
    }
    kb.push([{ text: "🔙 بازگشت", callback_data: `menu_my_luna_${owner}`, style: "success" }]);
    return editMessageText(env, chat_id, message_id, `🍽️ <b>غذا دادن به لونا</b>\n\nچه غذایی بهش میدی؟`, { reply_markup: { inline_keyboard: kb } });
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
      return editMessageText(env, chat_id, message_id, `😋 لونا ${food_info[food_type].emoji} ${food_info[food_type].name} رو خورد!\n${pe("🍼")} گشنگی‌اش به ${new_hunger}٪ رسید.`, { reply_markup: getBackKeyboard("menu_my_luna", owner) });
    }
    return answerCallback(env, cb.id, "❌ این غذا رو نداری!", true);
  }

  if (data.startsWith('menu_miner_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    if (!user) return answerCallback(env, cb.id, "اول /start بزن.", true);
    const m_lvl = user.miner_level || 0;
    if (m_lvl === 0) {
      const text = `${pe("⛏️")} <b>ماینر لونا</b>\n\nشما هنوز هیچ ماینری ندارید!\nبا خرید ماینر می‌تونید هر ۲ ساعت لونا پوینت دربیارید.\n\n${pe("💰")} <b>قیمت خرید:</b> ۱۰۰ لونا پوینت`;
      return editMessageText(env, chat_id, message_id, text, { reply_markup: { inline_keyboard: [[{ text: "🛒 خرید ماینر", callback_data: `miner_buy_${owner}`, style: "success" }], [{ text: "🔙 بازگشت", callback_data: `menu_main_${owner}`, style: "success" }]] } });
    }
    const income_per_2h = m_lvl;
    const now = nowSec();
    const last = user.last_miner_collect || now;
    const hours = (now - last) / 3600;
    const ready_coins = Math.floor(hours / 2) * income_per_2h;
    const text = `${pe("⛏️")} <b>ماینر لونا</b>\n\n${pe("📈")} <b>لول ماینر شما:</b> ${m_lvl}\n${pe("💶")} <b>درآمد هر ۲ ساعت:</b> ${income_per_2h} لونا پوینت\n${pe("📦")} <b>سکه‌های آماده دریافت:</b> ${ready_coins} لونا پوینت\n\n⚠️ هر ۲ ساعت یک بار می‌تونید جمع‌آوری کنید.`;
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
    return editMessageText(env, chat_id, message_id, `${pe("✅")} <b>${ready_coins} لونا پوینت جمع‌آوری شد!</b>\n\n${pe("💰")} به موجودی شما اضافه شد.`, { reply_markup: getBackKeyboard("menu_miner", owner) });
  }

  if (data.startsWith('miner_upgrade_menu_')) {
    const owner = parseInt(data.split('_').pop());
    if (user_id !== owner) return answerCallback(env, cb.id);
    const user = await getUser(env, owner);
    const m_lvl = user.miner_level || 1;
    if (m_lvl >= 5) return answerCallback(env, cb.id, "❌ ماینر شما به حداکثر لول (۵) رسیده است!", true);
    const upgrade_cost = 100 * Math.pow(2, m_lvl - 1);
    const text = `⬆️ <b>ارتقا ماینر</b>\n\n${pe("📈")} لول فعلی: <b>${m_lvl}</b>\n${pe("📈")} لول بعدی: <b>${m_lvl + 1}</b>\n${pe("💶")} درآمد بعدی: <b>${m_lvl + 1}</b> لونا پوینت\n\n${pe("💰")} <b>هزینه ارتقا:</b> ${upgrade_cost} لونا پوینت`;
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

  // === بقیه بخش‌ها در مرحله بعد ===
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
        try { await sendMessage(env, u.user_id, `${pe("🐱")} <b>خبر خوش!</b>\nگربه‌هات ${kittens} تا بچه گربه به دنیا آوردن! (۱ شیر مصرف شد)`); } catch {}
      }
    }
    const usersWithKittens = await env.DB.prepare('SELECT * FROM users WHERE kittens > 0 AND sick_kitten = 0').all();
    for (const u of usersWithKittens.results) {
      if (Math.random() < 0.05) {
        await updateUser(env, u.user_id, { sick_kitten: 1 });
        const kb = { inline_keyboard: [[{ text: "پرداخت ۱۰ سکه D:", callback_data: `heal_kitten_${u.user_id}`, style: "success" }], [{ text: "بزار بمیره:)", callback_data: `kill_kitten_${u.user_id}`, style: "danger" }]] };
        try { await sendMessage(env, u.user_id, `${pe("🦠")} <b>بچه گربه‌ت مریض شده!</b>\nهزینه دوای اون ۱۰ لونا پوینت هست.`, { reply_markup: kb }); } catch {}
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
            try { await sendMessage(env, u.user_id, `${pe("🏙️")} <b>اجاره پرداخت شد!</b>\n${rent_cost} پوینت بابت ${pop} نفر.`); } catch {}
          } else {
            await updateUser(env, u.user_id, { city_population: 0, last_city_rent: now });
            try { await sendMessage(env, u.user_id, `${pe("💸")} <b>ورشکستگی!</b>\nپوینت کافی نداشتی و فمبوی‌ها رفتن!`); } catch {}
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
        try { await sendMessage(env, u.user_id, `${pe("🍪")} <b>کارخانه ۱۰ بیسکوئیت تولید کرد!</b>`); } catch {}
      }
    }
  } catch (e) { console.error('Cron error:', e); }
}
