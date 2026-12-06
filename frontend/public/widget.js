/*! HaqPlus AI shopping assistant widget. Dependency-free; UI lives in a Shadow DOM. Replies are rendered as text only (never HTML). */
(function () {
  "use strict";

  /* ======================================================================
   * 1. Bootstrap and guards
   * ==================================================================== */
  var script = document.currentScript || document.querySelector("script[data-public-key][src*='widget.js']");
  if (!script) return;
  var PUBLIC_KEY = script.getAttribute("data-public-key") || "";
  var API_URL = (script.getAttribute("data-api-url") || "http://localhost:8001").replace(/\/+$/, "");
  if (!/^pk_[A-Za-z0-9_-]+$/.test(PUBLIC_KEY)) return;
  // Only talk to the API over HTTPS (plain HTTP is allowed for local development).
  if (!/^https:\/\//.test(API_URL) && !/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/.test(API_URL)) return;
  // Guard against the snippet being included twice on one page.
  window.__haqplusLoaded = window.__haqplusLoaded || {};
  if (window.__haqplusLoaded[PUBLIC_KEY]) return;
  window.__haqplusLoaded[PUBLIC_KEY] = true;

  var MAX_UPLOAD_BYTES = 5 * 1024 * 1024; // backend limit
  var TARGET_BYTES = 4.5 * 1024 * 1024; // what we aim for after re-encoding
  var MAX_SOURCE_BYTES = 40 * 1024 * 1024; // refuse to even decode absurd files
  var MAX_SIDE = 1600;
  var JPEG_QUALITY = 0.85;
  var THUMB_SIDE = 240;
  var REQUEST_TIMEOUT_MS = 60000;
  var CONFIG_TIMEOUT_MS = 8000;
  var MAX_COOLDOWN_SECONDS = 120; // never lock the send button longer than this, whatever Retry-After says
  var POLL_OPEN_MS = 45000;
  var POLL_CLOSED_MS = 120000;
  var POLL_MIN_GAP_MS = 10000;
  var MAX_TRACKED_ORDERS = 5;
  var STORAGE_KEY = "haqplus:" + PUBLIC_KEY;
  var CONFIG_KEY = "haqplus:cfg:" + PUBLIC_KEY;
  var ORDERS_KEY = "haqplus:orders:" + PUBLIC_KEY;
  var BENGALI = /[ঀ-৿]/;
  var TERMINAL = { delivered: 1, cancelled: 1, returned: 1 };
  var STATUSES = ["unfulfilled", "processing", "shipped", "delivered", "cancelled", "returned"];

  /* ======================================================================
   * 2. Texts (English / Bangla)
   * ==================================================================== */
  var MESSAGES = {
    en: {
      title: "Shopping assistant", open: "Open chat", close: "Close chat", send: "Send", online: "Online",
      placeholder: "Type your message...", attach: "Attach a photo", remove: "Remove image",
      newChat: "New chat", newConversation: "Start new conversation", typing: "Assistant is typing",
      greeting: "Hi! Ask me about products or place an order.",
      order: "Order", orderNumber: "Order number", reference: "Reference", status: "Status", total: "Total",
      orderNow: "Select & Order", outOfStock: "Out of stock", inStock: "In stock", orderPrompt: "I'd like to select {name} to ask about or order it.",
      leadTitle: "Start chatting", leadSub: "Please enter your details to continue.", leadName: "Your name", leadNamePh: "e.g. Anwarul Karim", leadPhone: "Mobile number", leadPhonePh: "e.g. 017XXXXXXXX", leadEmail: "Gmail / Email", leadEmailPh: "e.g. name@gmail.com", leadStart: "Start chat", leadErrName: "Please enter your name.", leadErrPhone: "Please enter a valid mobile number.", leadErrEmail: "Please enter a valid email address.",
      orderTitle: "Order #{n}", track: "Track order", trackingNo: "Tracking no.", copy: "Copy", copied: "Copied",
      newUpdate: "new order update", dropHere: "Drop your image here", pasted: "Pasted image",
      processing: "Preparing image...", imageAttached: "Image attached",
      badType: "Please choose an image file (JPEG, PNG or WebP).",
      tooBig: "That image is too large to use. Please choose a smaller one.",
      imgUnsupported: "This photo format isn't supported. Please take a screenshot or choose a JPEG/PNG.",
      s_unfulfilled: "Order placed", s_processing: "Processing", s_shipped: "Shipped",
      s_delivered: "Delivered", s_cancelled: "Cancelled", s_returned: "Returned",
      u_processing: "Your order #{n} is being prepared.",
      u_shipped: "Your order #{n} has shipped.",
      u_delivered: "Your order #{n} has been delivered.",
      u_cancelled: "Your order #{n} was cancelled.",
      u_returned: "Your order #{n} was marked as returned.",
      u_tracking: "Tracking is now available for your order #{n}.",
      u_here: " Track it here: {url}",
      e401: "This assistant is not set up correctly. Please contact the store.",
      e404: "This conversation is no longer available.",
      e422: "That message could not be sent. Please check it and try again.",
      e422img: "That photo could not be read. Please try another image.",
      e413: "That image is too large. Please choose a smaller one.",
      e415: "That image type is not supported. Please use JPEG, PNG or WebP.",
      e429: "Too many messages. Please wait {s} seconds and try again.",
      e502: "The assistant is temporarily unavailable. Please try again soon.",
      e503: "The assistant is not available right now.",
      busy: "The assistant is busy right now, please try again in a moment.",
      busyWait: "The assistant is busy right now. You can send again in {s} seconds.",
      network: "Network problem. Check your connection and try again.",
      generic: "Something went wrong. Please try again."
    },
    bn: {
      title: "শপিং সহকারী", open: "চ্যাট খুলুন", close: "চ্যাট বন্ধ করুন", send: "পাঠান", online: "অনলাইন",
      placeholder: "আপনার বার্তা লিখুন...", attach: "ছবি যুক্ত করুন", remove: "ছবি সরান",
      newChat: "নতুন চ্যাট", newConversation: "নতুন কথোপকথন শুরু করুন", typing: "সহকারী লিখছে",
      greeting: "হ্যালো! পণ্য সম্পর্কে জিজ্ঞাসা করুন বা অর্ডার দিন।",
      order: "অর্ডার", orderNumber: "অর্ডার নম্বর", reference: "রেফারেন্স", status: "অবস্থা", total: "মোট",
      orderNow: "সিলেক্ট করুন", outOfStock: "স্টক নেই", inStock: "স্টকে আছে", orderPrompt: "আমি এটি সিলেক্ট করছি (বিস্তারিত জানতে বা অর্ডার করতে চাই): {name}",
      leadTitle: "চ্যাট শুরু করুন", leadSub: "কথা শুরু করতে আপনার তথ্য দিন।", leadName: "আপনার নাম", leadNamePh: "যেমন: আনোয়ারুল করিম", leadPhone: "মোবাইল নম্বর", leadPhonePh: "যেমন: 017XXXXXXXX", leadEmail: "জিমেইল / ইমেইল", leadEmailPh: "যেমন: name@gmail.com", leadStart: "চ্যাট শুরু করুন", leadErrName: "অনুগ্রহ করে আপনার নাম লিখুন।", leadErrPhone: "অনুগ্রহ করে সঠিক মোবাইল নম্বর দিন।", leadErrEmail: "অনুগ্রহ করে সঠিক ইমেইল দিন।",
      orderTitle: "অর্ডার #{n}", track: "অর্ডার ট্র্যাক করুন", trackingNo: "ট্র্যাকিং নম্বর", copy: "কপি", copied: "কপি হয়েছে",
      newUpdate: "অর্ডারের নতুন খবর", dropHere: "ছবিটি এখানে ছাড়ুন", pasted: "পেস্ট করা ছবি",
      processing: "ছবি তৈরি হচ্ছে...", imageAttached: "ছবি যুক্ত হয়েছে",
      badType: "অনুগ্রহ করে একটি ছবি (JPEG, PNG বা WebP) দিন।",
      tooBig: "ছবিটি ব্যবহার করার জন্য অনেক বড়। ছোট একটি ছবি দিন।",
      imgUnsupported: "এই ছবির ফরম্যাট সমর্থিত নয়। অনুগ্রহ করে স্ক্রিনশট নিন অথবা JPEG/PNG ছবি দিন।",
      s_unfulfilled: "অর্ডার হয়েছে", s_processing: "প্রক্রিয়াধীন", s_shipped: "পাঠানো হয়েছে",
      s_delivered: "পৌঁছে গেছে", s_cancelled: "বাতিল", s_returned: "ফেরত",
      u_processing: "আপনার অর্ডার #{n} প্রস্তুত করা হচ্ছে।",
      u_shipped: "আপনার অর্ডার #{n} পাঠানো হয়েছে।",
      u_delivered: "আপনার অর্ডার #{n} পৌঁছে গেছে।",
      u_cancelled: "আপনার অর্ডার #{n} বাতিল করা হয়েছে।",
      u_returned: "আপনার অর্ডার #{n} ফেরত হিসেবে চিহ্নিত হয়েছে।",
      u_tracking: "আপনার অর্ডার #{n}-এর ট্র্যাকিং এখন পাওয়া যাচ্ছে।",
      u_here: " এখানে ট্র্যাক করুন: {url}",
      e401: "সহকারীটি সঠিকভাবে সেট করা নেই। অনুগ্রহ করে দোকানের সাথে যোগাযোগ করুন।",
      e404: "এই কথোপকথনটি আর পাওয়া যাচ্ছে না।",
      e422: "বার্তাটি পাঠানো যায়নি। যাচাই করে আবার চেষ্টা করুন।",
      e422img: "ছবিটি পড়া যায়নি। অন্য একটি ছবি দিয়ে চেষ্টা করুন।",
      e413: "ছবিটি অনেক বড়। ছোট একটি ছবি দিন।",
      e415: "এই ধরনের ছবি সমর্থিত নয়। JPEG, PNG বা WebP দিন।",
      e429: "অনেক বেশি বার্তা। {s} সেকেন্ড অপেক্ষা করে আবার চেষ্টা করুন।",
      e502: "সহকারী সাময়িকভাবে পাওয়া যাচ্ছে না। একটু পরে আবার চেষ্টা করুন।",
      e503: "সহকারী এই মুহূর্তে উপলব্ধ নয়।",
      busy: "সহকারী এখন ব্যস্ত আছে, একটু পরে আবার চেষ্টা করুন।",
      busyWait: "সহকারী এখন ব্যস্ত আছে। {s} সেকেন্ড পরে আবার পাঠাতে পারবেন।",
      network: "নেটওয়ার্ক সমস্যা। সংযোগ দেখে আবার চেষ্টা করুন।",
      generic: "কিছু একটা ভুল হয়েছে। আবার চেষ্টা করুন।"
    }
  };
  var lang = "en";
  function t(key) { return MESSAGES[lang][key] || MESSAGES.en[key] || ""; }
  function fill(text, vars) {
    return text.replace(/\{(\w+)\}/g, function (m, k) { return vars[k] === undefined ? m : String(vars[k]); });
  }

  /* ======================================================================
   * 3. Colour helpers.
   *    MIRROR of frontend/src/features/widget/lib/color.ts (used by the dashboard
   *    preview). Keep isHex, readable, shiftColor, gradient, surfaceText in sync.
   * ==================================================================== */
  var HEX = /^#[0-9a-fA-F]{6}$/;
  var TEXT_LIGHT = "#ffffff";
  var TEXT_DARK = "#111827";
  function isHex(v) { return typeof v === "string" && HEX.test(v); }
  function toRgb(hex) { var n = parseInt(hex.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
  function toHex(rgb) {
    return "#" + rgb.map(function (c) {
      c = Math.round(Math.min(255, Math.max(0, c)));
      return (c < 16 ? "0" : "") + c.toString(16);
    }).join("");
  }
  function luminance(hex) {
    var c = toRgb(hex).map(function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  }
  function contrast(a, b) {
    var x = luminance(a), y = luminance(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  }
  function readable(bg) { return contrast(bg, TEXT_LIGHT) >= contrast(bg, TEXT_DARK) ? TEXT_LIGHT : TEXT_DARK; }
  function rgbToHsl(rgb) {
    var r = rgb[0] / 255, g = rgb[1] / 255, b = rgb[2] / 255;
    var max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2;
    if (max === min) return [0, 0, l];
    var d = max - min, s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    var h = max === r ? (g - b) / d + (g < b ? 6 : 0) : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return [h * 60, s, l];
  }
  function hslToRgb(h, s, l) {
    var a = s * Math.min(l, 1 - l);
    function f(n) { var k = (n + h / 30) % 12; return (l - a * Math.max(-1, Math.min(k - 3, Math.min(9 - k, 1)))) * 255; }
    return [f(0), f(8), f(4)];
  }
  function shiftColor(hex) {
    var text = readable(hex), hsl = rgbToHsl(toRgb(hex));
    var direction = text === TEXT_LIGHT ? -1 : 1, lightness = Math.min(0.92, hsl[2] + 0.05);
    function build() { return toHex(hslToRgb((hsl[0] + 24) % 360, Math.min(1, hsl[1] * 1.05), lightness)); }
    var end = build();
    for (var i = 0; i < 20 && contrast(end, text) < 4.5; i++) {
      lightness = Math.min(0.95, Math.max(0.05, lightness + direction * 0.02));
      end = build();
    }
    return end;
  }
  function gradient(primary) { return "linear-gradient(135deg," + primary + "," + shiftColor(primary) + ")"; }
  function tint(hex, amount) { // mix with white
    var c = toRgb(hex);
    return toHex([c[0] + (255 - c[0]) * amount, c[1] + (255 - c[1]) * amount, c[2] + (255 - c[2]) * amount]);
  }
  function focusColor(accent, primary) {
    var options = [accent, primary, TEXT_DARK];
    for (var i = 0; i < options.length; i++) if (contrast(options[i], "#ffffff") >= 3) return options[i];
    return TEXT_DARK;
  }

  /* ======================================================================
   * 4. Configuration: built-in defaults, strict validation, localStorage cache
   * ==================================================================== */
  var DEFAULT_CONFIG = {
    title: null, greeting: { en: null, bn: null }, launcher_label: null, position: "right", logo_url: null,
    default_language: "auto", theme: "solid", colors: { primary: "#1d4ed8", accent: "#f59e0b" },
    chat_enabled: true, image_search_enabled: true
  };
  function text(value, max) {
    if (typeof value !== "string") return null;
    var s = value.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, "").trim();
    return s ? s.slice(0, max) : null;
  }
  function httpsUrl(value) {
    if (typeof value !== "string" || value.length > 500) return null;
    try { var u = new URL(value); return u.protocol === "https:" && !u.username && !u.password ? u.href : null; } catch { return null; }
  }
  /** Turns untrusted JSON (network or cache) into a config object that is safe to apply. */
  function sanitizeConfig(raw) {
    var cfg = JSON.parse(JSON.stringify(DEFAULT_CONFIG));
    if (!raw || typeof raw !== "object") return cfg;
    cfg.title = text(raw.title, 60);
    var g = raw.greeting && typeof raw.greeting === "object" ? raw.greeting : {};
    cfg.greeting.en = text(g.en, 300);
    cfg.greeting.bn = text(g.bn, 300);
    cfg.launcher_label = text(raw.launcher_label, 40);
    cfg.position = raw.position === "left" ? "left" : "right";
    cfg.logo_url = httpsUrl(raw.logo_url);
    cfg.default_language = raw.default_language === "en" || raw.default_language === "bn" ? raw.default_language : "auto";
    cfg.theme = raw.theme === "gradient" ? "gradient" : "solid";
    var c = raw.colors && typeof raw.colors === "object" ? raw.colors : {};
    if (isHex(c.primary)) cfg.colors.primary = c.primary.toLowerCase();
    if (isHex(c.accent)) cfg.colors.accent = c.accent.toLowerCase();
    cfg.chat_enabled = raw.chat_enabled !== false;
    cfg.image_search_enabled = raw.image_search_enabled !== false;
    return cfg;
  }
  function loadCachedConfig() {
    try { return sanitizeConfig(JSON.parse(localStorage.getItem(CONFIG_KEY) || "null")); } catch { return sanitizeConfig(null); }
  }
  function detectLanguage(setting) {
    if (setting === "en" || setting === "bn") return setting;
    var page = (document.documentElement.getAttribute("lang") || "").toLowerCase();
    if (page.indexOf("bn") === 0) return "bn";
    if (/^bn/i.test(navigator.language || "")) return "bn";
    return "en";
  }

  /* ======================================================================
   * 5. Styles
   * ==================================================================== */
  var CSS = [
    ":host{all:initial}",
    "*{box-sizing:border-box}",
    ".w{--hq-primary:#1d4ed8;--hq-accent:#f59e0b;--hq-on-primary:#fff;--hq-on-accent:#111827;--hq-surface:#1d4ed8;--hq-tint:#f4f7ff;--hq-focus:#1d4ed8;--hq-ctl:rgba(255,255,255,.2);",
    "font-family:system-ui,-apple-system,'Segoe UI','Noto Sans Bengali','Hind Siliguri','Kalpurush',sans-serif;font-size:15px;line-height:1.45;color:#111827}",
    ".w[hidden]{display:none}",
    "button,input,textarea{font:inherit;color:inherit}",
    "button:focus-visible,textarea:focus-visible,a:focus-visible{outline:3px solid var(--hq-focus);outline-offset:2px}",
    /* launcher */
    ".launcher{position:fixed;right:20px;bottom:20px;z-index:2147483000;min-width:60px;height:60px;padding:0;border-radius:999px;border:0;background:var(--hq-surface);color:var(--hq-on-primary);cursor:pointer;box-shadow:0 10px 28px -6px rgba(15,23,42,.45),0 2px 6px rgba(15,23,42,.2);display:flex;align-items:center;justify-content:center;gap:10px;transition:transform .18s ease,box-shadow .18s ease;animation:pulse 2.4s ease-out 1.2s 2}",
    ".left .launcher{right:auto;left:20px}",
    ".launcher:hover{transform:translateY(-2px) scale(1.04)}",
    ".launcher:active{transform:scale(.97)}",
    ".launcher svg{width:28px;height:28px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round;flex:none}",
    ".launcher .ic-x{display:none}",
    ".launcher[aria-expanded='true'] .ic-chat,.launcher[aria-expanded='true'] .lbl{display:none}",
    ".launcher[aria-expanded='true'] .ic-x{display:block}",
    ".launcher.has-label{padding:0 20px 0 18px}",
    ".launcher.has-label[aria-expanded='true']{padding:0;width:60px}",
    ".lbl{font-weight:600;font-size:15px;white-space:nowrap;max-width:min(220px,50vw);overflow:hidden;text-overflow:ellipsis}",
    ".dot{position:absolute;top:2px;right:2px;width:16px;height:16px;border-radius:50%;background:#ef4444;border:3px solid #fff}",
    ".dot[hidden]{display:none}",
    "@keyframes pulse{0%{box-shadow:0 10px 28px -6px rgba(15,23,42,.45),0 0 0 0 var(--hq-accent)}70%{box-shadow:0 10px 28px -6px rgba(15,23,42,.45),0 0 0 18px rgba(0,0,0,0)}100%{box-shadow:0 10px 28px -6px rgba(15,23,42,.45),0 0 0 0 rgba(0,0,0,0)}}",
    /* panel */
    ".panel{position:fixed;right:20px;bottom:92px;z-index:2147483000;width:min(390px,calc(100vw - 24px));height:min(600px,calc(100vh - 120px));height:min(600px,calc(100dvh - 120px));background:#fff;border:1px solid rgba(15,23,42,.08);border-radius:20px;box-shadow:0 24px 64px -16px rgba(15,23,42,.45),0 4px 12px rgba(15,23,42,.12);display:flex;flex-direction:column;overflow:hidden;transform-origin:bottom right;animation:pop .22s ease-out}",
    ".left .panel{right:auto;left:20px;transform-origin:bottom left}",
    ".panel[hidden]{display:none}",
    "@keyframes pop{from{opacity:0;transform:translateY(10px) scale(.96)}to{opacity:1;transform:none}}",
    ".head{position:relative;display:flex;align-items:center;gap:10px;padding:14px;background:var(--hq-surface);color:var(--hq-on-primary);overflow:hidden}",
    ".head::after{content:'';position:absolute;right:-30px;top:-50px;width:150px;height:150px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.28),rgba(255,255,255,0) 70%);pointer-events:none}",
    ".avatar{position:relative;z-index:1;flex:none;width:40px;height:40px;border-radius:50%;background:var(--hq-ctl);display:flex;align-items:center;justify-content:center;overflow:hidden}",
    ".avatar svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}",
    ".avatar img{width:100%;height:100%;object-fit:cover;display:block;background:#fff}",
    ".htext{position:relative;z-index:1;flex:1;min-width:0}",
    ".head h2{margin:0;font-size:16px;line-height:1.25;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
    ".sub{display:flex;align-items:center;gap:5px;font-size:12px;opacity:.92}",
    ".sub i{width:8px;height:8px;border-radius:50%;background:#34d399;box-shadow:0 0 0 2px rgba(255,255,255,.35)}",
    ".head button{position:relative;z-index:1;min-width:44px;min-height:44px;background:transparent;border:0;color:inherit;border-radius:12px;padding:0 10px;cursor:pointer;font-size:13px;font-weight:600}",
    ".head button:hover{background:var(--hq-ctl)}",
    ".head button:disabled{opacity:.5;cursor:not-allowed}",
    ".log{flex:1;overflow-y:auto;padding:14px 12px;display:flex;flex-direction:column;gap:10px;background:var(--hq-tint);overscroll-behavior:contain}",
    ".msg{max-width:86%;padding:9px 13px;border-radius:18px;white-space:pre-wrap;overflow-wrap:anywhere;box-shadow:0 1px 2px rgba(15,23,42,.06)}",
    ".msg.user{align-self:flex-end;background:var(--hq-surface);color:var(--hq-on-primary);border-bottom-right-radius:6px}",
    ".msg.bot{align-self:flex-start;background:#fff;border:1px solid rgba(15,23,42,.08);border-bottom-left-radius:6px;white-space:normal}",
    ".msg.bot .md-p{margin:0 0 6px;line-height:1.5;white-space:pre-wrap}.msg.bot .md-p:last-child{margin-bottom:0}",
    ".msg.bot .md-h{margin:6px 0 4px;font-size:14.5px;font-weight:700;color:#111827;line-height:1.35}.msg.bot .md-h:first-child{margin-top:0}",
    ".msg.bot .md-ul,.msg.bot .md-ol{margin:4px 0 6px;padding-left:18px;display:flex;flex-direction:column;gap:3px}.msg.bot .md-ul:last-child,.msg.bot .md-ol:last-child{margin-bottom:0}",
    ".msg.bot .md-li{line-height:1.45}",
    ".msg.bot strong{font-weight:700;color:#111827}",
    ".msg.bot .md-code{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:12.5px;background:var(--hq-tint);color:var(--hq-ink,#1d4ed8);padding:1px 6px;border-radius:6px;font-weight:600}",
    ".msg.err{align-self:flex-start;background:#fef2f2;border:1px solid #fca5a5;color:#7f1d1d}",
    ".msg.err button{margin-top:6px;display:block;min-height:44px;background:#7f1d1d;color:#fff;border:0;border-radius:10px;padding:6px 12px;cursor:pointer}",
    ".msg a{color:inherit;font-weight:600;text-decoration:underline;text-underline-offset:2px;display:inline-block;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;vertical-align:bottom}",
    ".msg.bot a{color:var(--hq-ink,#1d4ed8)}",
    ".thumb{display:block;max-width:100%;max-height:180px;border-radius:12px;margin:0 0 6px;object-fit:cover;background:rgba(255,255,255,.4)}",
    ".card{align-self:flex-start;max-width:90%;min-width:60%;background:#fff;border:2px solid var(--hq-accent);border-radius:16px;padding:12px;box-shadow:0 6px 18px -8px rgba(15,23,42,.35)}",
    ".card.failed{border-color:#b91c1c}",
    ".ctop{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px}",
    ".ctop strong{font-size:15px;overflow-wrap:anywhere}",
    ".pill{flex:none;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:700;background:#e5e7eb;color:#374151}",
    ".pill.s-processing{background:#fef3c7;color:#78350f}.pill.s-shipped{background:#dbeafe;color:#1e3a8a}",
    ".pill.s-delivered{background:#d1fae5;color:#064e3b}.pill.s-cancelled{background:#fee2e2;color:#7f1d1d}.pill.s-returned{background:#ede9fe;color:#4c1d95}",
    ".card dl{margin:0;display:grid;grid-template-columns:auto 1fr;gap:2px 10px;font-size:14px}",
    ".card dt{color:#4b5563}.card dd{margin:0;font-weight:600;overflow-wrap:anywhere}",
    ".trk{display:flex;align-items:center;gap:8px;margin-top:8px;font-size:13px;color:#374151;flex-wrap:wrap}",
    ".trk b{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:13px;color:#111827;overflow-wrap:anywhere}",
    ".trk button{min-height:44px;padding:0 12px;border:1px solid #d1d5db;border-radius:10px;background:#f9fafb;cursor:pointer;font-size:13px}",
    ".track{display:flex;align-items:center;justify-content:center;gap:6px;margin-top:10px;min-height:44px;padding:0 14px;border-radius:12px;background:var(--hq-surface);color:var(--hq-on-primary);font-weight:700;text-decoration:none;box-shadow:0 4px 12px -4px rgba(15,23,42,.4)}",
    ".track:hover{filter:brightness(1.06)}",
    /* product search cards (compact responsive horizontal strip) */
    ".pgrid{flex:none;align-self:stretch;width:100%;box-sizing:border-box;display:flex;flex-wrap:nowrap;align-items:stretch;gap:8px;overflow-x:auto;overflow-y:hidden;padding:4px 2px 10px;scroll-snap-type:x proximity;scrollbar-width:thin}",
    ".pgrid::-webkit-scrollbar{height:6px}",
    ".pgrid::-webkit-scrollbar-thumb{background:rgba(15,23,42,.22);border-radius:999px}",
    ".pcard{flex:0 0 clamp(148px,46%,172px);min-width:148px;scroll-snap-align:start;display:flex;flex-direction:column;background:#fff;border:1px solid rgba(15,23,42,.12);border-radius:14px;overflow:hidden;box-shadow:0 4px 12px -8px rgba(15,23,42,.3)}",
    ".pcard-img{width:100%;height:88px;flex:none;object-fit:cover;background:#f3f4f6;display:block}",
    ".pcard-body{display:flex;flex-direction:column;gap:4px;padding:8px;flex:1 1 auto}",
    ".pcard-name{font-size:12.5px;font-weight:700;line-height:1.25;color:#111827;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}",
    ".pcard-price{display:flex;align-items:baseline;gap:4px;font-size:13px;font-weight:700;color:var(--hq-ink,#1d4ed8)}",
    ".pcard-old{font-size:11px;font-weight:500;color:#9ca3af;text-decoration:line-through}",
    ".pcard-stock{align-self:flex-start;font-size:10px;font-weight:600;padding:1px 6px;border-radius:999px;background:#dcfce7;color:#166534}",
    ".pcard-stock.out{background:#fee2e2;color:#991b1b}",
    ".pcard-vars{display:flex;flex-wrap:wrap;gap:3px}",
    ".pcard-var{border:1px solid #d1d5db;background:#f9fafb;color:#374151;border-radius:6px;padding:2px 6px;font-size:11px;cursor:pointer}",
    ".pcard-var[aria-pressed='true']{border-color:var(--hq-primary);background:var(--hq-tint);color:var(--hq-ink,#1d4ed8);font-weight:700}",
    ".pcard-btn{margin-top:auto;min-height:32px;padding:4px 8px;border:0;border-radius:8px;background:var(--hq-surface);color:var(--hq-on-primary);font-size:12px;font-weight:700;cursor:pointer}",
    ".pcard-btn:hover:not(:disabled){filter:brightness(1.06)}",
    ".pcard-btn:disabled{opacity:.45;cursor:not-allowed}",
    /* pre-chat customer info gate */
    ".lead{flex:1;overflow-y:auto;padding:18px 16px;display:flex;flex-direction:column;justify-content:center;gap:12px;background:#f8fafc}",
    ".lead[hidden],.log[hidden],.form[hidden]{display:none}",
    ".lead-card{background:#fff;border:1px solid rgba(15,23,42,.1);border-radius:16px;padding:16px;display:flex;flex-direction:column;gap:10px;box-shadow:0 8px 20px -12px rgba(15,23,42,.25)}",
    ".lead-card h3{margin:0;font-size:16px;font-weight:700;color:#111827}",
    ".lead-card p{margin:0;font-size:13px;color:#4b5563}",
    ".lead-field{display:flex;flex-direction:column;gap:4px}",
    ".lead-field label{font-size:12.5px;font-weight:600;color:#374151}",
    ".lead-field input{height:40px;padding:0 12px;border:1px solid #cbd5e1;border-radius:10px;font-size:14px;background:#fff;color:#111827}",
    ".lead-field input:focus{border-color:var(--hq-focus);outline:none}",
    ".lead-err{margin:0;font-size:12.5px;color:#b91c1c;font-weight:600}",
    ".lead-err[hidden]{display:none}",
    ".lead-submit{height:42px;border:0;border-radius:12px;background:var(--hq-surface);color:var(--hq-on-primary);font-size:14px;font-weight:700;cursor:pointer;margin-top:4px}",
    ".lead-submit:hover{filter:brightness(1.06)}",
    ".typing{align-self:flex-start;display:flex;gap:4px;padding:11px 15px;background:#fff;border:1px solid rgba(15,23,42,.08);border-radius:18px}",
    ".typing[hidden]{display:none}",
    ".typing i{width:7px;height:7px;border-radius:50%;background:var(--hq-primary);animation:blink 1.2s infinite}",
    ".typing i:nth-child(2){animation-delay:.2s}.typing i:nth-child(3){animation-delay:.4s}",
    "@keyframes blink{0%,80%,100%{opacity:.25}40%{opacity:1}}",
    /* image chip and drop overlay */
    ".chip{display:flex;align-items:center;gap:10px;margin:0 12px 2px;padding:6px 6px 6px 8px;border:1px solid #d1d5db;border-radius:14px;background:#fff;font-size:13px}",
    ".chip[hidden]{display:none}",
    ".chip img{width:44px;height:44px;object-fit:cover;border-radius:10px;background:#e5e7eb;flex:none}",
    ".chip .meta{flex:1;min-width:0;display:flex;flex-direction:column}",
    ".chip .meta b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:600}",
    ".chip .meta span{color:#6b7280;font-size:12px}",
    ".chip button{flex:none;border:0;background:#f3f4f6;border-radius:50%;width:44px;height:44px;cursor:pointer;font-size:16px}",
    ".drop{position:absolute;inset:0;z-index:5;display:flex;align-items:center;justify-content:center;text-align:center;padding:24px;background:rgba(255,255,255,.92);border:3px dashed var(--hq-ink,#1d4ed8);border-radius:20px;color:var(--hq-ink,#1d4ed8);font-weight:700;font-size:17px;pointer-events:none}",
    ".drop[hidden]{display:none}",
    ".form{display:flex;align-items:flex-end;gap:8px;padding:10px 12px 12px;border-top:1px solid rgba(15,23,42,.08);background:#fff}",
    ".form textarea{flex:1;resize:none;max-height:110px;min-height:44px;padding:10px 12px;border:1px solid #cbd5e1;border-radius:14px;font-size:16px;background:#fff}",
    ".form textarea:focus{border-color:var(--hq-focus)}",
    ".form button{height:44px;border-radius:14px;border:0;cursor:pointer}",
    ".attach{width:44px;background:var(--hq-tint);color:var(--hq-ink,#1d4ed8);display:flex;align-items:center;justify-content:center;flex:none}",
    ".attach[hidden]{display:none}",
    ".attach svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}",
    ".submit{padding:0 18px;background:var(--hq-accent);color:var(--hq-on-accent);font-weight:700;box-shadow:0 4px 12px -4px rgba(15,23,42,.4)}",
    ".form button:disabled{opacity:.55;cursor:not-allowed}",
    ".sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}",
    "@media (max-width:480px){.launcher{bottom:14px;right:14px}.left .launcher{left:14px}",
    ".panel{right:12px;left:12px;width:auto;bottom:84px;height:calc(100vh - 100px);height:calc(100dvh - 100px);max-height:640px}",
    ".left .panel{left:12px}}",
    "@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}"
  ].join("\n");

  function h(tag, attrs, children) {
    var el = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === "text") el.textContent = attrs[k];
      else if (k === "class") el.className = attrs[k];
      else el.setAttribute(k, attrs[k]);
    });
    (children || []).forEach(function (c) { el.appendChild(c); });
    return el;
  }
  // Static icon markup only (never server data).
  function icon(paths, cls) {
    var span = document.createElement("span");
    span.innerHTML = "<svg viewBox='0 0 24 24' aria-hidden='true' class='" + cls + "'>" + paths + "</svg>";
    return span.firstChild;
  }
  var PATH_CHAT = "<path d='M21 12a8 8 0 0 1-11.6 7.1L4 20.5l1.1-4.4A8 8 0 1 1 21 12z'/><circle cx='9' cy='12' r='.6'/><circle cx='13' cy='12' r='.6'/><circle cx='17' cy='12' r='.6'/>";
  var PATH_X = "<path d='M6 6l12 12M18 6L6 18'/>";
  var PATH_CLIP = "<rect x='3' y='5' width='18' height='14' rx='3'/><circle cx='9' cy='11' r='2'/><path d='M21 16l-5-5-9 8'/>";

  /* ======================================================================
   * 6. Persistent state (customer id, tracked orders)
   * ==================================================================== */
  function randomId() {
    var bytes = new Uint8Array(12);
    crypto.getRandomValues(bytes);
    return Array.prototype.map.call(bytes, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
  }
  function loadState() {
    var fallback = { customer_ref: "c_" + randomId(), conversation_id: null };
    try {
      var saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (saved && /^[A-Za-z0-9_-]{16,100}$/.test(saved.customer_ref || "")) {
        var prof = saved.profile && typeof saved.profile === "object" ? saved.profile : null;
        return {
          customer_ref: saved.customer_ref,
          conversation_id: saved.conversation_id || null,
          profile: prof ? {
            name: typeof prof.name === "string" ? prof.name : "",
            phone: typeof prof.phone === "string" ? prof.phone : "",
            email: typeof prof.email === "string" ? prof.email : ""
          } : null
        };
      }
    } catch { /* corrupt or unavailable storage: start fresh */ }
    saveState(fallback);
    return fallback;
  }
  function saveState(s) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(s)); } catch { /* storage unavailable */ }
  }
  // Tracked orders: [{ref, ann}] where ann is the state key the customer has already been told about.
  function loadOrders() {
    try {
      var list = JSON.parse(localStorage.getItem(ORDERS_KEY) || "[]");
      if (!Array.isArray(list)) return [];
      return list.filter(function (o) { return o && typeof o.ref === "string" && typeof o.ann === "string"; })
        .slice(0, MAX_TRACKED_ORDERS).map(function (o) { return { ref: o.ref.slice(0, 80), ann: o.ann.slice(0, 40) }; });
    } catch { return []; }
  }
  function saveOrders() {
    try { localStorage.setItem(ORDERS_KEY, JSON.stringify(tracked)); } catch { /* storage unavailable */ }
  }

  var state = loadState();
  var tracked = loadOrders();
  var config = loadCachedConfig();
  var pendingImage = null; // {blob, thumb, label, bytes}
  var imgProcessing = 0; // token of the in-flight processing job (0 = none)
  var jobCounter = 0;
  var busy = false;
  var epoch = 0;
  var activeController = null;
  var pendingCooldown = 0;
  var greetingEl = null;
  var typedBangla = false; // the customer wrote Bangla: keep Bangla UI even if the config says otherwise
  var unseen = {}; // reference -> order seen by the poller while the panel was closed

  /* ======================================================================
   * 7. DOM
   * ==================================================================== */
  lang = detectLanguage(config.default_language);

  var host = h("div", { "data-haqplus-widget": "" });
  var root = host.attachShadow({ mode: "open" });
  var wrap = h("div", { "class": "w" });
  var style = h("style");
  style.textContent = CSS;

  var dot = h("span", { "class": "dot", hidden: "" });
  var launcherLabel = h("span", { "class": "lbl", hidden: "" });
  var launcher = h("button", { "class": "launcher", type: "button", "aria-expanded": "false", "aria-controls": "panel" },
    [icon(PATH_CHAT, "ic-chat"), icon(PATH_X, "ic-x"), launcherLabel, dot]);

  var avatar = h("span", { "class": "avatar" });
  var title = h("h2", { id: "title" });
  var online = h("span", { "class": "sub" }, [h("i"), h("span")]);
  var newChatBtn = h("button", { type: "button" });
  var closeBtn = h("button", { type: "button", text: "✕" });
  var log = h("div", { "class": "log", role: "log", "aria-live": "polite", "aria-relevant": "additions", tabindex: "0" });
  var typing = h("div", { "class": "typing", hidden: "" }, [h("i"), h("i"), h("i"), h("span", { "class": "sr" })]);
  var chipThumb = h("img", { alt: "" });
  var chipName = h("b");
  var chipInfo = h("span");
  var chipRemove = h("button", { type: "button", text: "✕" });
  var chip = h("div", { "class": "chip", role: "group", hidden: "" }, [chipThumb, h("div", { "class": "meta" }, [chipName, chipInfo]), chipRemove]);
  var fileInput = h("input", { type: "file", accept: "image/*", hidden: "", tabindex: "-1" });
  var attachBtn = h("button", { "class": "attach", type: "button" }, [icon(PATH_CLIP, "")]);
  var input = h("textarea", { rows: "1", maxlength: "2000" });
  var sendBtn = h("button", { "class": "submit", type: "submit" });
  var form = h("form", { "class": "form" }, [fileInput, attachBtn, input, sendBtn]);
  var leadTitleEl = h("h3");
  var leadSubEl = h("p");
  var leadNameLbl = h("label", { "for": "hq-lead-name" });
  var leadNameIn = h("input", { id: "hq-lead-name", type: "text", maxlength: "120", autocomplete: "name" });
  var leadNameWrap = h("div", { "class": "lead-field" }, [leadNameLbl, leadNameIn]);
  var leadPhoneLbl = h("label", { "for": "hq-lead-phone" });
  var leadPhoneIn = h("input", { id: "hq-lead-phone", type: "tel", maxlength: "40", autocomplete: "tel" });
  var leadPhoneWrap = h("div", { "class": "lead-field" }, [leadPhoneLbl, leadPhoneIn]);
  var leadEmailLbl = h("label", { "for": "hq-lead-email" });
  var leadEmailIn = h("input", { id: "hq-lead-email", type: "email", maxlength: "160", autocomplete: "email" });
  var leadEmailWrap = h("div", { "class": "lead-field" }, [leadEmailLbl, leadEmailIn]);
  var leadErr = h("p", { "class": "lead-err", hidden: "" });
  var leadSubmitBtn = h("button", { type: "submit", "class": "lead-submit" });
  var leadForm = h("form", { "class": "lead-card", novalidate: "" }, [leadTitleEl, leadSubEl, leadNameWrap, leadPhoneWrap, leadEmailWrap, leadErr, leadSubmitBtn]);
  var leadGate = h("div", { "class": "lead", hidden: "" }, [leadForm]);
  var head = h("div", { "class": "head" }, [avatar, h("div", { "class": "htext" }, [title, online]), newChatBtn, closeBtn]);
  var dropOverlay = h("div", { "class": "drop", hidden: "", "aria-hidden": "true" });
  var panel = h("div", { "class": "panel", id: "panel", role: "dialog", "aria-labelledby": "title", hidden: "" }, [head, leadGate, log, chip, form, dropOverlay]);

  wrap.appendChild(style); wrap.appendChild(launcher); wrap.appendChild(panel);
  root.appendChild(wrap);

  function panelOpen() { return !panel.hidden; }

  /* ----------------------------------------------------------------------
   * Applying configuration and language (everything via textContent / validated values)
   * -------------------------------------------------------------------- */
  function displayTitle() { return config.title || t("title"); }
  function defaultAvatar() {
    avatar.textContent = "";
    avatar.appendChild(icon(PATH_CHAT, ""));
  }
  function applyLogo() {
    if (!config.logo_url) { defaultAvatar(); return; }
    var img = h("img", { alt: displayTitle(), referrerpolicy: "no-referrer", loading: "lazy" });
    img.addEventListener("error", defaultAvatar);
    img.setAttribute("src", config.logo_url);
    avatar.textContent = "";
    avatar.appendChild(img);
  }
  function refreshLauncherLabel() {
    var open = panelOpen();
    var label = config.launcher_label;
    launcherLabel.textContent = label || "";
    launcherLabel.hidden = !label;
    launcher.classList.toggle("has-label", !!label);
    var name = open ? t("close") : (label || t("open"));
    if (!open && !dot.hidden) name += " (" + t("newUpdate") + ")";
    launcher.setAttribute("aria-label", name);
  }
  function applyLanguage() {
    wrap.setAttribute("lang", lang);
    title.textContent = displayTitle();
    log.setAttribute("aria-label", displayTitle());
    online.lastChild.textContent = t("online");
    newChatBtn.textContent = t("newChat");
    closeBtn.setAttribute("aria-label", t("close"));
    typing.lastChild.textContent = t("typing");
    chipRemove.setAttribute("aria-label", t("remove"));
    chip.setAttribute("aria-label", t("imageAttached"));
    attachBtn.setAttribute("aria-label", t("attach"));
    attachBtn.setAttribute("title", t("attach"));
    input.setAttribute("placeholder", t("placeholder"));
    input.setAttribute("aria-label", t("placeholder"));
    dropOverlay.textContent = t("dropHere");
    if (cooldownLeft > 0) renderCooldown(); else sendBtn.textContent = t("send");
    leadTitleEl.textContent = t("leadTitle");
    leadSubEl.textContent = t("leadSub");
    leadNameLbl.textContent = t("leadName");
    leadNameIn.setAttribute("placeholder", t("leadNamePh"));
    leadPhoneLbl.textContent = t("leadPhone");
    leadPhoneIn.setAttribute("placeholder", t("leadPhonePh"));
    leadEmailLbl.textContent = t("leadEmail");
    leadEmailIn.setAttribute("placeholder", t("leadEmailPh"));
    leadSubmitBtn.textContent = t("leadStart");
    refreshGreeting();
    refreshLauncherLabel();
    syncLeadGate();
    if (config.logo_url && avatar.firstChild && avatar.firstChild.tagName === "IMG") avatar.firstChild.setAttribute("alt", displayTitle());
    if (pendingImage) renderChip();
  }
  function greetingText() { return config.greeting[lang] || t("greeting"); }
  function refreshGreeting() {
    if (greetingEl && greetingEl.parentNode === log) greetingEl.textContent = greetingText();
  }
  function leadFieldsConfig() {
    var lf = config && config.lead_fields;
    if (lf && typeof lf === "object") {
      return {
        require_name: lf.require_name !== false,
        require_phone: lf.require_phone !== false,
        require_email: lf.require_email === true
      };
    }
    return { require_name: true, require_phone: true, require_email: false };
  }
  function needsLeadGate() {
    var lf = leadFieldsConfig();
    var p = state.profile || {};
    if (lf.require_name && !String(p.name || "").trim()) return true;
    if (lf.require_phone && !String(p.phone || "").trim()) return true;
    if (lf.require_email && !String(p.email || "").trim()) return true;
    return false;
  }
  function syncLeadGate() {
    var lf = leadFieldsConfig();
    leadNameWrap.hidden = !lf.require_name;
    leadPhoneWrap.hidden = !lf.require_phone;
    leadEmailWrap.hidden = !lf.require_email;
    var p = state.profile || {};
    if (!leadNameIn.value && p.name) leadNameIn.value = p.name;
    if (!leadPhoneIn.value && p.phone) leadPhoneIn.value = p.phone;
    if (!leadEmailIn.value && p.email) leadEmailIn.value = p.email;
    var gated = needsLeadGate();
    leadGate.hidden = !gated;
    log.hidden = gated;
    form.hidden = gated;
    if (gated) chip.hidden = true;
    else if (pendingImage) chip.hidden = false;
  }
  leadForm.addEventListener("submit", function (e) {
    e.preventDefault();
    var lf = leadFieldsConfig();
    var name = leadNameIn.value.trim();
    var phone = leadPhoneIn.value.trim();
    var email = leadEmailIn.value.trim();
    if (lf.require_name && !name) { leadErr.textContent = t("leadErrName"); leadErr.hidden = false; leadNameIn.focus(); return; }
    if (lf.require_phone && !/^[+\d][\d\s-]{6,20}$/.test(phone)) { leadErr.textContent = t("leadErrPhone"); leadErr.hidden = false; leadPhoneIn.focus(); return; }
    if (lf.require_email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { leadErr.textContent = t("leadErrEmail"); leadErr.hidden = false; leadEmailIn.focus(); return; }
    leadErr.hidden = true;
    state.profile = {
      name: name || (state.profile && state.profile.name) || "",
      phone: phone || (state.profile && state.profile.phone) || "",
      email: email || (state.profile && state.profile.email) || ""
    };
    saveState(state);
    syncLeadGate();
    if (!log.querySelector(".msg, .card")) greet();
    input.focus();
  });

  function applyConfig() {
    var primary = config.colors.primary, accent = config.colors.accent;
    var isGradient = config.theme === "gradient";
    var onPrimary = readable(primary);
    var vars = {
      "--hq-primary": primary, "--hq-accent": accent,
      "--hq-surface": isGradient ? gradient(primary) : primary,
      "--hq-on-primary": onPrimary, "--hq-on-accent": readable(accent),
      "--hq-tint": tint(primary, 0.94), "--hq-focus": focusColor(accent, primary),
      "--hq-ctl": onPrimary === TEXT_LIGHT ? "rgba(255,255,255,.2)" : "rgba(17,24,39,.1)",
      "--hq-ink": contrast(primary, "#ffffff") >= 4.5 ? primary : TEXT_DARK
    };
    Object.keys(vars).forEach(function (k) { wrap.style.setProperty(k, vars[k]); });
    wrap.classList.toggle("left", config.position === "left");
    wrap.hidden = config.chat_enabled === false;
    attachBtn.hidden = !config.image_search_enabled;
    if (!config.image_search_enabled && pendingImage) clearImage();
    lang = typedBangla ? "bn" : detectLanguage(config.default_language);
    applyLogo();
    applyLanguage();
  }

  /* ======================================================================
   * 8. Message rendering: text only, links built as DOM nodes
   * ==================================================================== */
  var URL_RE = /https?:\/\/[^\s<>"'`]+/gi;
  var TRAILING = /[.,;:!?।॥'"’”\]}>]$/;
  function trimUrl(raw) {
    var url = raw;
    for (;;) {
      if (TRAILING.test(url)) { url = url.slice(0, -1); continue; }
      if (url.charAt(url.length - 1) === ")") {
        var open = (url.match(/\(/g) || []).length, close = (url.match(/\)/g) || []).length;
        if (close > open) { url = url.slice(0, -1); continue; }
      }
      return url;
    }
  }
  /** Returns a normalised href only for absolute http(s) URLs, otherwise null. */
  function safeHref(value) {
    if (typeof value !== "string" || !/^https?:\/\//i.test(value)) return null;
    try {
      var u = new URL(value);
      return (u.protocol === "http:" || u.protocol === "https:") && u.hostname ? u.href : null;
    } catch { return null; }
  }
  function makeLink(href, label) {
    var a = h("a", { target: "_blank", rel: "noopener noreferrer nofollow", text: label });
    a.setAttribute("href", href);
    return a;
  }
  /** Fills `el` with text nodes and <a> elements; the reply is never parsed as HTML. */
  var INLINE_RE = /(\*\*[^*\n]+?\*\*|\*[^*\n]+?\*|`[^`\n]+?`|https?:\/\/[^\s<>"'`]+)/gi;
  function appendInline(parent, text) {
    var last = 0, m;
    INLINE_RE.lastIndex = 0;
    while ((m = INLINE_RE.exec(text)) !== null) {
      var tok = m[0];
      if (m.index > last) parent.appendChild(document.createTextNode(text.slice(last, m.index)));
      if (tok.slice(0, 2) === "**" && tok.slice(-2) === "**") {
        parent.appendChild(h("strong", { text: tok.slice(2, -2) }));
        last = m.index + tok.length;
      } else if (tok.charAt(0) === "*" && tok.charAt(tok.length - 1) === "*" && tok.length > 2) {
        parent.appendChild(h("em", { text: tok.slice(1, -1) }));
        last = m.index + tok.length;
      } else if (tok.charAt(0) === "`" && tok.charAt(tok.length - 1) === "`" && tok.length > 2) {
        parent.appendChild(h("code", { "class": "md-code", text: tok.slice(1, -1) }));
        last = m.index + tok.length;
      } else {
        var raw = trimUrl(tok);
        var href = safeHref(raw);
        if (href) {
          parent.appendChild(makeLink(href, raw));
          last = m.index + raw.length;
          INLINE_RE.lastIndex = last;
        } else {
          parent.appendChild(document.createTextNode(tok));
          last = m.index + tok.length;
        }
      }
    }
    if (last < text.length) parent.appendChild(document.createTextNode(text.slice(last)));
  }
  function renderText(el, value) {
    var lines = String(value || "").replace(/\r\n?/g, "\n").split("\n");
    var listEl = null, listType = null;
    function flushList() {
      if (listEl) { el.appendChild(listEl); listEl = null; listType = null; }
    }
    lines.forEach(function (line) {
      var trimmed = line.trim();
      if (!trimmed) { flushList(); return; }
      var hMatch = /^#{1,4}\s+(.+)$/.exec(trimmed);
      if (hMatch) {
        flushList();
        var hd = h("div", { "class": "md-h" });
        appendInline(hd, hMatch[1]);
        el.appendChild(hd);
        return;
      }
      var ulMatch = /^[-*•]\s+(.+)$/.exec(trimmed);
      if (ulMatch) {
        if (listType !== "ul") { flushList(); listType = "ul"; listEl = h("ul", { "class": "md-ul" }); }
        var uli = h("li", { "class": "md-li" });
        appendInline(uli, ulMatch[1]);
        listEl.appendChild(uli);
        return;
      }
      var olMatch = /^\d+[.)]\s+(.+)$/.exec(trimmed);
      if (olMatch) {
        if (listType !== "ol") { flushList(); listType = "ol"; listEl = h("ol", { "class": "md-ol" }); }
        var oli = h("li", { "class": "md-li" });
        appendInline(oli, olMatch[1]);
        listEl.appendChild(oli);
        return;
      }
      flushList();
      var p = h("p", { "class": "md-p" });
      appendInline(p, line);
      el.appendChild(p);
    });
    flushList();
  }
  function beforeTyping() { return typing.parentNode === log ? typing : null; }
  function scrollDown() { log.scrollTop = log.scrollHeight; }
  function addBubble(kind, value, extra) {
    var el = h("div", { "class": "msg " + kind });
    if (extra && extra.thumb) el.appendChild(h("img", { "class": "thumb", alt: extra.alt || "", src: extra.thumb }));
    if (kind === "bot") renderText(el, value); else if (value) el.appendChild(document.createTextNode(value));
    log.insertBefore(el, beforeTyping());
    scrollDown();
    return el;
  }

  /* ----------------------------------------------------------------------
   * Order card
   * -------------------------------------------------------------------- */
  var cards = {}; // reference -> card element
  function fulfillmentOf(order) {
    var s = String(order.fulfillment_status || "").toLowerCase();
    return STATUSES.indexOf(s) === -1 ? "unfulfilled" : s;
  }
  function stateKey(order) {
    return fulfillmentOf(order) + "|" + (safeHref(order.tracking_url) ? "u" : "-") + (order.tracking_number ? "n" : "-");
  }
  function orderLabel(order) { return order.order_number ? String(order.order_number) : String(order.reference); }

  function copyText(value, button) {
    function done() {
      button.textContent = t("copied");
      setTimeout(function () { button.textContent = t("copy"); }, 1500);
    }
    function fallback() {
      var ta = h("textarea", { "aria-hidden": "true", tabindex: "-1" });
      ta.value = value; ta.style.position = "fixed"; ta.style.opacity = "0";
      wrap.appendChild(ta); ta.select();
      try { if (document.execCommand("copy")) done(); } catch { /* copy unavailable */ }
      wrap.removeChild(ta);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(value).then(done, fallback);
    else fallback();
  }

  function renderCard(card, order) {
    var failed = !!order.status && order.status !== "confirmed";
    var number = order.order_number ? String(order.order_number) : "";
    var fs = fulfillmentOf(order);
    card.className = "card" + (failed ? " failed" : "");
    card.textContent = "";
    var top = h("div", { "class": "ctop" }, [
      h("strong", { text: fill(t("orderTitle"), { n: orderLabel(order) }) }),
      h("span", { "class": "pill s-" + fs, text: t("s_" + fs) })
    ]);
    var rows = [];
    if (number && order.reference) rows.push([t("reference"), String(order.reference)]);
    if (failed) rows.push([t("status"), String(order.status)]);
    if (order.total !== undefined && order.total !== null) rows.push([t("total"), String(order.total) + " " + String(order.currency || "")]);
    var dl = h("dl");
    rows.forEach(function (r) { dl.appendChild(h("dt", { text: r[0] })); dl.appendChild(h("dd", { text: r[1] })); });
    card.appendChild(top);
    if (rows.length) card.appendChild(dl);
    if (order.tracking_number) {
      var copyBtn = h("button", { type: "button", text: t("copy") });
      var number_ = String(order.tracking_number);
      copyBtn.addEventListener("click", function () { copyText(number_, copyBtn); });
      card.appendChild(h("div", { "class": "trk" }, [h("span", { text: t("trackingNo") }), h("b", { text: number_ }), copyBtn]));
    }
    var href = safeHref(order.tracking_url);
    if (href) {
      var a = makeLink(href, t("track") + " ↗");
      a.className = "track";
      card.appendChild(a);
    }
    card.setAttribute("role", "group");
    card.setAttribute("aria-label", fill(t("orderTitle"), { n: orderLabel(order) }));
  }
  function addOrderCard(order) {
    var card = h("div");
    card.dataset.ref = String(order.reference);
    renderCard(card, order);
    cards[String(order.reference)] = card;
    log.insertBefore(card, beforeTyping());
    scrollDown();
    return card;
  }
  function addProductCards(products) {
    if (!Array.isArray(products) || !products.length) return null;
    var grid = h("div", { "class": "pgrid", role: "list" });
    products.forEach(function (p) {
      if (!p || !p.name) return;
      var variants = Array.isArray(p.variants) ? p.variants : [];
      var selected = null;
      for (var i = 0; i < variants.length; i++) {
        if (variants[i].availability !== "out_of_stock") { selected = variants[i]; break; }
      }
      if (!selected && variants.length) selected = variants[0];

      var card = h("div", { "class": "pcard", role: "listitem" });
      var imgUrl = safeHref((selected && selected.image_url) || p.image_url);
      if (imgUrl) {
        var img = h("img", { "class": "pcard-img", src: imgUrl, alt: String(p.name), loading: "lazy" });
        img.addEventListener("error", function () { img.style.display = "none"; });
        card.appendChild(img);
      }
      var body = h("div", { "class": "pcard-body" });
      body.appendChild(h("div", { "class": "pcard-name", text: String(p.name) }));

      var priceText = h("span");
      var priceRow = h("div", { "class": "pcard-price" }, [priceText]);
      if (p.compare_at_price) priceRow.appendChild(h("span", { "class": "pcard-old", text: String(p.compare_at_price) + " " + String(p.currency || "") }));
      body.appendChild(priceRow);

      var stockBadge = h("span", { "class": "pcard-stock" });
      body.appendChild(stockBadge);

      var varBtns = [];
      if (variants.length) {
        var varsWrap = h("div", { "class": "pcard-vars" });
        variants.slice(0, 6).forEach(function (v) {
          var vb = h("button", { type: "button", "class": "pcard-var", text: String(v.label || "") });
          vb.addEventListener("click", function () { selected = v; syncCard(); });
          varBtns.push({ btn: vb, v: v });
          varsWrap.appendChild(vb);
        });
        body.appendChild(varsWrap);
      }

      var orderBtn = h("button", { type: "button", "class": "pcard-btn", text: t("orderNow") });
      orderBtn.addEventListener("click", function () {
        var label = String(p.name) + (selected && selected.label ? " (" + selected.label + ")" : "");
        send(fill(t("orderPrompt"), { name: label }));
      });
      body.appendChild(orderBtn);

      function syncCard() {
        var activePrice = (selected && selected.price) ? selected.price : p.price;
        priceText.textContent = String(activePrice || "") + " " + String(p.currency || "");
        var avail = (selected && selected.availability && selected.availability !== "unknown") ? selected.availability : p.availability;
        if (avail === "out_of_stock") {
          stockBadge.hidden = false; stockBadge.className = "pcard-stock out"; stockBadge.textContent = t("outOfStock");
          orderBtn.disabled = true;
        } else if (avail === "in_stock") {
          stockBadge.hidden = false; stockBadge.className = "pcard-stock"; stockBadge.textContent = t("inStock");
          orderBtn.disabled = false;
        } else {
          stockBadge.hidden = true;
          orderBtn.disabled = false;
        }
        varBtns.forEach(function (item) {
          item.btn.setAttribute("aria-pressed", item.v === selected ? "true" : "false");
        });
      }
      syncCard();
      card.appendChild(body);
      grid.appendChild(card);
    });
    if (!grid.childNodes.length) return null;
    log.insertBefore(grid, beforeTyping());
    scrollDown();
    return grid;
  }
  function updateCard(order) {
    var card = cards[String(order.reference)];
    if (card && card.parentNode === log) renderCard(card, order);
  }

  /* ======================================================================
   * 9. Cooldown, busy and errors
   * ==================================================================== */
  var cooldownTimer = null;
  var cooldownLeft = 0;
  // Disables sending for `seconds` after a "busy" reply, counting down on the send button.
  function startCooldown(seconds) {
    stopCooldown(); pendingCooldown = 0;
    cooldownLeft = Math.min(MAX_COOLDOWN_SECONDS, Math.max(1, seconds));
    renderCooldown();
    cooldownTimer = setInterval(function () {
      cooldownLeft -= 1;
      if (cooldownLeft <= 0) stopCooldown(); else renderCooldown();
    }, 1000);
  }
  function stopCooldown() {
    if (cooldownTimer) clearInterval(cooldownTimer);
    cooldownTimer = null; cooldownLeft = 0;
    sendBtn.textContent = t("send");
    sendBtn.disabled = busy;
  }
  function renderCooldown() {
    sendBtn.disabled = true;
    sendBtn.textContent = t("send") + " (" + cooldownLeft + ")";
  }
  function setBusy(value) {
    busy = value;
    sendBtn.disabled = value || cooldownLeft > 0; attachBtn.disabled = value; input.disabled = value; newChatBtn.disabled = value;
    typing.hidden = !value;
    if (value) { log.appendChild(typing); scrollDown(); }
    else input.focus();
  }
  function showError(message, offerReset) {
    var bubble = addBubble("err", message);
    bubble.setAttribute("role", "alert");
    if (offerReset) {
      var btn = h("button", { type: "button", text: t("newConversation") });
      btn.addEventListener("click", resetConversation);
      bubble.appendChild(btn);
    }
  }
  function describeFailure(status, retryAfter, hadImage) {
    if (status === 429) return t("e429").replace("{s}", String(Math.max(1, parseInt(retryAfter, 10) || 30)));
    if (status === 422 && hadImage) return t("e422img");
    var key = { 401: "e401", 404: "e404", 413: "e413", 415: "e415", 422: "e422", 502: "e502", 503: "e503" }[status];
    return t(key || "generic");
  }
  // 503 can mean "busy, try again shortly" (code assistant_busy) or "not available"; only the body tells.
  function handleUnavailable(res, retryAfter, fail) {
    return res.json().then(function (data) { return data && data.code === "assistant_busy"; }, function () { return false; })
      .then(function (isBusy) {
        if (!isBusy) { fail(t("e503"), false); return; }
        var seconds = parseInt(retryAfter, 10);
        if (seconds > 0) {
          fail(t("busyWait").replace("{s}", String(Math.min(MAX_COOLDOWN_SECONDS, seconds))), false);
          pendingCooldown = seconds;
        } else {
          fail(t("busy"), false);
        }
      });
  }

  /* ======================================================================
   * 10. Images: paste, drop, pick, process (decode, downscale, JPEG), preview chip
   * ==================================================================== */
  function imagesEnabled() { return config.image_search_enabled !== false; }
  function formatBytes(n) { return n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB"; }

  function decodeImage(file) {
    function viaElement() {
      return new Promise(function (resolve, reject) {
        var url = URL.createObjectURL(file);
        var img = new Image();
        img.onload = function () { URL.revokeObjectURL(url); resolve({ source: img, width: img.naturalWidth, height: img.naturalHeight, close: function () {} }); };
        img.onerror = function () { URL.revokeObjectURL(url); reject(new Error("decode")); };
        img.src = url;
      });
    }
    if (typeof window.createImageBitmap === "function") {
      return window.createImageBitmap(file).then(
        function (bmp) { return { source: bmp, width: bmp.width, height: bmp.height, close: function () { if (bmp.close) bmp.close(); } }; },
        viaElement
      );
    }
    return viaElement();
  }
  function encodeJpeg(decoded, side, quality) {
    var scale = Math.min(1, side / Math.max(decoded.width, decoded.height));
    var w = Math.max(1, Math.round(decoded.width * scale)), hgt = Math.max(1, Math.round(decoded.height * scale));
    var canvas = document.createElement("canvas");
    canvas.width = w; canvas.height = hgt;
    var ctx = canvas.getContext && canvas.getContext("2d");
    if (!ctx) return Promise.reject(new Error("canvas"));
    ctx.fillStyle = "#ffffff"; // transparent PNG/WebP must not turn black in JPEG
    ctx.fillRect(0, 0, w, hgt);
    ctx.drawImage(decoded.source, 0, 0, w, hgt);
    return new Promise(function (resolve, reject) {
      canvas.toBlob(function (blob) {
        if (blob) resolve({ blob: blob, width: w, height: hgt }); else reject(new Error("encode"));
      }, "image/jpeg", quality);
    });
  }
  function makeThumb(decoded) {
    try {
      var scale = Math.min(1, THUMB_SIDE / Math.max(decoded.width, decoded.height));
      var canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(decoded.width * scale)); canvas.height = Math.max(1, Math.round(decoded.height * scale));
      var ctx = canvas.getContext("2d");
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(decoded.source, 0, 0, canvas.width, canvas.height);
      var url = canvas.toDataURL("image/jpeg", 0.7);
      return /^data:image\/jpeg/.test(url) ? url : "";
    } catch { return ""; }
  }
  /** Re-encodes until the JPEG is below TARGET_BYTES: first lower quality, then shrink the longest side. */
  function shrinkToTarget(decoded) {
    var side = MAX_SIDE, quality = JPEG_QUALITY, attempts = 0;
    function attempt() {
      return encodeJpeg(decoded, side, quality).then(function (out) {
        if (out.blob.size <= TARGET_BYTES || attempts >= 8) return out;
        attempts += 1;
        if (quality > 0.55) quality = Math.max(0.5, quality - 0.1); else side = Math.round(side * 0.8);
        return attempt();
      });
    }
    return attempt();
  }
  /** Resolves {blob, thumb, bytes}; rejects with Error("unsupported" | "toobig"). */
  function processImage(file) {
    if (!file || file.size > MAX_SOURCE_BYTES) return Promise.reject(new Error("toobig"));
    return decodeImage(file).then(function (decoded) {
      return shrinkToTarget(decoded).then(function (out) {
        var thumb = makeThumb(decoded);
        decoded.close();
        if (out.blob.size > MAX_UPLOAD_BYTES) throw new Error("toobig");
        return { blob: out.blob, thumb: thumb, bytes: out.blob.size, width: out.width, height: out.height };
      }, function (err) { decoded.close(); throw err; });
    }, function () { throw new Error("unsupported"); }).catch(function (err) {
      throw err && err.message === "toobig" ? err : new Error("unsupported");
    });
  }

  function renderChip() {
    if (!pendingImage) { chip.hidden = true; return; }
    chip.hidden = false;
    chipName.textContent = pendingImage.label;
    chipInfo.textContent = pendingImage.processing ? t("processing") : formatBytes(pendingImage.bytes);
    if (pendingImage.thumb) chipThumb.setAttribute("src", pendingImage.thumb); else chipThumb.removeAttribute("src");
  }
  function clearImage() {
    jobCounter += 1; imgProcessing = 0; // abandon any job still running
    pendingImage = null;
    chipThumb.removeAttribute("src"); chipName.textContent = ""; chipInfo.textContent = "";
    chip.hidden = true; fileInput.value = "";
  }
  function isGenericName(name) { return !name || /^(image|screenshot|clipboard|pasted)[\w\s-]*\.(png|jpe?g|webp|gif|bmp)$/i.test(name); }
  /** Accepts one image from any source (picker, paste, drop); a second one replaces the first. */
  function acceptImage(file, fromPaste) {
    if (!imagesEnabled() || !file) return;
    var label = fromPaste || isGenericName(file.name) ? t("pasted") : file.name;
    var token = ++jobCounter;
    imgProcessing = token;
    pendingImage = { blob: null, thumb: "", label: label, bytes: file.size, processing: true };
    renderChip();
    processImage(file).then(function (result) {
      if (imgProcessing !== token) return; // replaced or removed meanwhile
      imgProcessing = 0;
      pendingImage = { blob: result.blob, thumb: result.thumb, label: label, bytes: result.bytes, processing: false };
      renderChip();
    }, function (err) {
      if (imgProcessing !== token) return;
      clearImage();
      showError(err && err.message === "toobig" ? t("tooBig") : t("imgUnsupported"), false);
    });
  }
  function imageFromList(list) {
    if (!list) return null;
    for (var i = 0; i < list.length; i++) if (list[i] && /^image\//i.test(list[i].type || "")) return list[i];
    return null;
  }
  function pastedImage(e) {
    var data = e.clipboardData;
    if (!data) return null;
    var file = imageFromList(data.files);
    if (file) return file;
    var items = data.items || [];
    for (var i = 0; i < items.length; i++) {
      if (items[i].kind === "file" && /^image\//i.test(items[i].type || "")) { var f = items[i].getAsFile(); if (f) return f; }
    }
    return null;
  }
  // A drag counts only when it carries files and none of the visible items is a non-image.
  function dragHasImage(e) {
    var dt = e.dataTransfer;
    if (!dt || !dt.types) return false;
    var hasFiles = Array.prototype.indexOf.call(dt.types, "Files") !== -1;
    if (!hasFiles) return false;
    var items = dt.items;
    if (items && items.length) {
      for (var i = 0; i < items.length; i++) if (items[i].kind === "file" && (!items[i].type || /^image\//i.test(items[i].type))) return true;
      return false;
    }
    return true;
  }
  var dragDepth = 0;
  function hideDrop() { dragDepth = 0; dropOverlay.hidden = true; }

  /* ======================================================================
   * 11. Conversation: request, reply, send
   * ==================================================================== */
  function resetConversation() {
    epoch += 1; // late replies from the abandoned conversation are ignored
    stopCooldown();
    if (activeController) activeController.abort();
    setBusy(false);
    state = { customer_ref: state.customer_ref, conversation_id: null, profile: state.profile || null };
    saveState(state);
    cards = {};
    while (log.firstChild) log.removeChild(log.firstChild);
    greet();
    input.focus();
  }
  function greet() { greetingEl = addBubble("bot", greetingText()); }

  function buildRequest(value, image) {
    if (image) {
      var body = new FormData();
      body.append("image", image.blob, "photo.jpg");
      if (value) body.append("message", value);
      body.append("customer_ref", state.customer_ref);
      if (state.conversation_id) body.append("conversation_id", state.conversation_id);
      return { url: API_URL + "/api/v1/chat/image", init: { method: "POST", body: body, headers: { "X-Public-Key": PUBLIC_KEY } } };
    }
    var payload = { message: value, customer_ref: state.customer_ref };
    if (state.conversation_id) payload.conversation_id = state.conversation_id;
    if (state.profile && (state.profile.name || state.profile.phone || state.profile.email)) {
      payload.customer_profile = {
        name: state.profile.name || null,
        phone: state.profile.phone || null,
        email: state.profile.email || null
      };
    }
    return {
      url: API_URL + "/api/v1/chat",
      init: { method: "POST", body: JSON.stringify(payload), headers: { "X-Public-Key": PUBLIC_KEY, "Content-Type": "application/json" } }
    };
  }
  function handleReply(data) {
    if (data && data.conversation_id) { state.conversation_id = String(data.conversation_id); saveState(state); }
    if (data && typeof data.reply === "string") addBubble("bot", data.reply);
    if (data && Array.isArray(data.products) && data.products.length) addProductCards(data.products);
    if (data && data.order && typeof data.order === "object" && data.order.reference) {
      addOrderCard(data.order);
      rememberOrder(data.order);
    }
  }

  function send(overrideText) {
    if (busy || cooldownLeft > 0 || imgProcessing) return;
    var isCustom = typeof overrideText === "string";
    var value = isCustom ? overrideText.trim() : input.value.trim();
    var image = (!isCustom && pendingImage && pendingImage.blob) ? pendingImage : null;
    if (!value && !image) return;
    if (BENGALI.test(value)) { typedBangla = true; if (lang !== "bn") { lang = "bn"; applyLanguage(); } }
    addBubble("user", value, image ? { thumb: image.thumb, alt: image.label } : null);
    if (!isCustom) input.value = "";
    if (image) clearImage();
    setBusy(true);

    var req = buildRequest(value, image);
    var controller = new AbortController();
    var myEpoch = epoch;
    var timer = setTimeout(function () { controller.abort(); }, REQUEST_TIMEOUT_MS);
    req.init.signal = controller.signal;
    activeController = controller;

    // On failure the customer's draft comes back so nothing has to be retyped or re-attached.
    function restoreDraft() {
      if (!isCustom && !input.value) input.value = value;
      if (image && !pendingImage) { pendingImage = image; renderChip(); }
    }
    function fail(message, offerReset) {
      if (myEpoch !== epoch) return;
      showError(message, offerReset);
      restoreDraft();
    }

    fetch(req.url, req.init).then(function (res) {
      if (myEpoch !== epoch) return;
      if (!res.ok) {
        var retryAfter = res.headers.get("Retry-After");
        if (res.status === 503) return handleUnavailable(res, retryAfter, fail);
        fail(describeFailure(res.status, retryAfter, !!image), res.status === 404);
        return;
      }
      return res.json().then(function (data) { if (myEpoch === epoch) handleReply(data); }, function () { fail(t("generic"), false); });
    }).catch(function () {
      fail(t("network"), false);
    }).then(function () {
      clearTimeout(timer);
      if (myEpoch === epoch) {
        activeController = null; setBusy(false); input.focus();
        if (pendingCooldown > 0) { startCooldown(pendingCooldown); pendingCooldown = 0; }
      }
    });
  }

  /* ======================================================================
   * 12. Order tracking: remember orders, poll status gently, announce changes once
   * ==================================================================== */
  var pollTimer = null;
  var pollBackoff = 1;
  var pollStopped = false;
  var lastPoll = 0;
  var polling = false;

  function entryFor(ref) {
    for (var i = 0; i < tracked.length; i++) if (tracked[i].ref === ref) return tracked[i];
    return null;
  }
  function rememberOrder(order) {
    var ref = String(order.reference);
    var entry = entryFor(ref);
    var key = stateKey(order);
    if (entry) entry.ann = key;
    else tracked.unshift({ ref: ref, ann: key });
    tracked = tracked.slice(0, MAX_TRACKED_ORDERS);
    saveOrders();
    pollStopped = false; pollBackoff = 1;
    scheduleNextPoll();
  }
  function hasActiveOrders() {
    for (var i = 0; i < tracked.length; i++) {
      if (!TERMINAL[tracked[i].ann.split("|")[0]] || unseen[tracked[i].ref]) return true;
    }
    return false;
  }
  function announcement(order, previousKey) {
    var fs = fulfillmentOf(order);
    var n = orderLabel(order);
    var href = safeHref(order.tracking_url);
    var statusChanged = previousKey.split("|")[0] !== fs;
    var message = statusChanged && fs !== "unfulfilled" ? fill(t("u_" + fs), { n: n }) : fill(t("u_tracking"), { n: n });
    if (href) message += fill(t("u_here"), { url: href });
    return message;
  }
  function announce(order, entry) {
    addBubble("bot", announcement(order, entry.ann));
    entry.ann = stateKey(order);
    delete unseen[entry.ref];
  }
  function flushUnseen() {
    var refs = Object.keys(unseen);
    refs.forEach(function (ref) { var entry = entryFor(ref); if (entry) announce(unseen[ref], entry); });
    if (refs.length) saveOrders();
    setUnread(false);
  }
  function setUnread(value) {
    dot.hidden = !value;
    refreshLauncherLabel();
  }
  function consumeOrders(list) {
    if (!Array.isArray(list)) return;
    list.forEach(function (order) {
      if (!order || typeof order !== "object" || !order.reference) return;
      var ref = String(order.reference);
      var entry = entryFor(ref);
      if (!entry) { // placed elsewhere (another tab): track silently
        if (tracked.length < MAX_TRACKED_ORDERS) tracked.push({ ref: ref, ann: stateKey(order) });
        return;
      }
      updateCard(order);
      if (stateKey(order) === entry.ann) { delete unseen[ref]; return; }
      if (panelOpen()) announce(order, entry);
      else { unseen[ref] = order; setUnread(true); }
    });
    saveOrders();
  }
  function pollOrders(force) {
    if (polling || document.hidden || pollStopped || !hasActiveOrders()) return Promise.resolve();
    if (!force && Date.now() - lastPoll < POLL_MIN_GAP_MS) return Promise.resolve();
    polling = true; lastPoll = Date.now();
    var url = API_URL + "/api/v1/chat/orders?customer_ref=" + encodeURIComponent(state.customer_ref) + "&limit=" + MAX_TRACKED_ORDERS;
    return fetch(url, { headers: { "X-Public-Key": PUBLIC_KEY } }).then(function (res) {
      if (res.status === 429) {
        pollBackoff = Math.min(pollBackoff * 2, 8);
        var wait = parseInt(res.headers.get("Retry-After"), 10);
        if (wait > 0) lastPoll = Date.now() + Math.min(wait, 300) * 1000 - POLL_MIN_GAP_MS;
        return;
      }
      if (!res.ok) { pollStopped = true; return; }
      pollBackoff = 1;
      return res.json().then(consumeOrders, function () { pollStopped = true; });
    }).catch(function () { pollStopped = true; }).then(function () { polling = false; scheduleNextPoll(); });
  }
  function scheduleNextPoll() {
    if (pollTimer) clearTimeout(pollTimer);
    pollTimer = null;
    if (document.hidden || pollStopped || !hasActiveOrders()) return;
    var delay = (panelOpen() ? POLL_OPEN_MS : POLL_CLOSED_MS) * pollBackoff;
    pollTimer = setTimeout(function () { pollOrders(false); }, delay);
  }
  function wakePolling() { pollStopped = false; pollOrders(false); scheduleNextPoll(); }

  /* ======================================================================
   * 13. Open/close and events
   * ==================================================================== */
  function openPanel() {
    panel.hidden = false;
    launcher.setAttribute("aria-expanded", "true");
    syncLeadGate();
    if (!needsLeadGate()) {
      if (!log.querySelector(".msg, .card")) greet();
      input.focus();
    }
    flushUnseen();
    refreshLauncherLabel();
    wakePolling();
  }
  function closePanel() {
    panel.hidden = true;
    hideDrop();
    launcher.setAttribute("aria-expanded", "false");
    refreshLauncherLabel();
    launcher.focus();
    scheduleNextPoll();
  }

  launcher.addEventListener("click", function () { if (panel.hidden) openPanel(); else closePanel(); });
  closeBtn.addEventListener("click", closePanel);
  newChatBtn.addEventListener("click", resetConversation);
  panel.addEventListener("keydown", function (e) { if (e.key === "Escape") { e.stopPropagation(); closePanel(); } });
  attachBtn.addEventListener("click", function () { fileInput.click(); });
  chipRemove.addEventListener("click", function () { clearImage(); input.focus(); });
  fileInput.addEventListener("change", function () {
    var file = fileInput.files && fileInput.files[0];
    fileInput.value = "";
    if (!file) return;
    if (file.type && !/^image\//i.test(file.type)) { showError(t("badType"), false); return; }
    acceptImage(file, false);
  });
  panel.addEventListener("paste", function (e) {
    if (!imagesEnabled()) return;
    var file = pastedImage(e);
    if (!file) return; // plain text paste keeps its default behaviour
    e.preventDefault();
    acceptImage(file, true);
  });
  panel.addEventListener("dragenter", function (e) {
    if (!imagesEnabled() || !dragHasImage(e)) return;
    e.preventDefault(); dragDepth += 1; dropOverlay.hidden = false;
  });
  panel.addEventListener("dragover", function (e) {
    if (!imagesEnabled() || !dragHasImage(e)) return;
    e.preventDefault();
    if (e.dataTransfer) e.dataTransfer.dropEffect = "copy";
  });
  panel.addEventListener("dragleave", function () {
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) dropOverlay.hidden = true;
  });
  panel.addEventListener("drop", function (e) {
    var wasShown = !dropOverlay.hidden;
    hideDrop();
    if (!imagesEnabled()) return;
    var file = e.dataTransfer && imageFromList(e.dataTransfer.files);
    if (!file) { if (wasShown) e.preventDefault(); return; }
    e.preventDefault();
    acceptImage(file, false);
  });
  form.addEventListener("submit", function (e) { e.preventDefault(); send(); });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); }
  });
  document.addEventListener("visibilitychange", function () { if (!document.hidden) wakePolling(); else scheduleNextPoll(); });
  window.addEventListener("focus", wakePolling);

  /* ======================================================================
   * 14. Start: paint immediately with the cached/default look, then refresh from the API
   * ==================================================================== */
  applyConfig();
  document.body.appendChild(host);

  function fetchConfig() {
    var controller = typeof AbortController === "function" ? new AbortController() : null;
    var timer = setTimeout(function () { if (controller) controller.abort(); }, CONFIG_TIMEOUT_MS);
    var init = { headers: { "X-Public-Key": PUBLIC_KEY } };
    if (controller) init.signal = controller.signal;
    fetch(API_URL + "/api/v1/widget/config", init).then(function (res) {
      if (!res.ok) return null;
      return res.json();
    }).then(function (raw) {
      if (!raw || typeof raw !== "object") return;
      config = sanitizeConfig(raw);
      try { localStorage.setItem(CONFIG_KEY, JSON.stringify(config)); } catch { /* storage unavailable */ }
      applyConfig();
    }).catch(function () { /* keep the built-in/cached look */ }).then(function () { clearTimeout(timer); });
  }
  fetchConfig();
  if (tracked.length) setTimeout(function () { pollOrders(true); scheduleNextPoll(); }, 1500);
})();
