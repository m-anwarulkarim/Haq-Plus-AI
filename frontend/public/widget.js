/*! HaqPlus AI shopping assistant widget. Dependency-free; UI lives in a Shadow DOM. */
(function () {
  "use strict";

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

  var MAX_IMAGE_BYTES = 5 * 1024 * 1024;
  var IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];
  var REQUEST_TIMEOUT_MS = 60000;
  var MAX_COOLDOWN_SECONDS = 120; // never lock the send button longer than this, whatever Retry-After says
  var STORAGE_KEY = "haqplus:" + PUBLIC_KEY;
  var BENGALI = /[\u0980-\u09FF]/;

  var MESSAGES = {
    en: {
      title: "Shopping assistant", open: "Open chat", close: "Close chat", send: "Send",
      placeholder: "Type your message...", attach: "Attach an image", remove: "Remove image",
      newChat: "New chat", newConversation: "Start new conversation", typing: "Assistant is typing",
      greeting: "Hi! Ask me about products or place an order.",
      order: "Order", orderNumber: "Order number", reference: "Reference", status: "Status", total: "Total",
      badType: "Please choose a JPEG, PNG or WebP image.",
      tooBig: "That image is larger than 5 MB.",
      e401: "This assistant is not set up correctly. Please contact the store.",
      e404: "This conversation is no longer available.",
      e422: "That message could not be sent. Please check it and try again.",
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
      title: "শপিং সহকারী", open: "চ্যাট খুলুন", close: "চ্যাট বন্ধ করুন", send: "পাঠান",
      placeholder: "আপনার বার্তা লিখুন...", attach: "ছবি যুক্ত করুন", remove: "ছবি সরান",
      newChat: "নতুন চ্যাট", newConversation: "নতুন কথোপকথন শুরু করুন", typing: "সহকারী লিখছে",
      greeting: "হ্যালো! পণ্য সম্পর্কে জিজ্ঞাসা করুন বা অর্ডার দিন।",
      order: "অর্ডার", orderNumber: "অর্ডার নম্বর", reference: "রেফারেন্স", status: "অবস্থা", total: "মোট",
      badType: "অনুগ্রহ করে JPEG, PNG বা WebP ছবি দিন।",
      tooBig: "ছবিটি ৫ এমবির বেশি বড়।",
      e401: "সহকারীটি সঠিকভাবে সেট করা নেই। অনুগ্রহ করে দোকানের সাথে যোগাযোগ করুন।",
      e404: "এই কথোপকথনটি আর পাওয়া যাচ্ছে না।",
      e422: "বার্তাটি পাঠানো যায়নি। যাচাই করে আবার চেষ্টা করুন।",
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
  var lang = /^bn/i.test(navigator.language || "") ? "bn" : "en";
  function t(key) { return MESSAGES[lang][key]; }

  var CSS = [
    ":host{all:initial}",
    "*{box-sizing:border-box}",
    ".w{font-family:system-ui,-apple-system,'Segoe UI','Noto Sans Bengali','Hind Siliguri','Kalpurush',sans-serif;font-size:15px;line-height:1.45;color:#111827}",
    "button,input,textarea{font:inherit;color:inherit}",
    "button:focus-visible,textarea:focus-visible{outline:3px solid #f59e0b;outline-offset:2px}",
    ".launcher{position:fixed;right:20px;bottom:20px;z-index:2147483000;width:56px;height:56px;border-radius:50%;border:0;background:#1d4ed8;color:#fff;cursor:pointer;box-shadow:0 6px 20px rgba(0,0,0,.25);display:flex;align-items:center;justify-content:center;transition:transform .15s}",
    ".launcher:hover{transform:scale(1.06)}",
    ".launcher svg{width:26px;height:26px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}",
    ".panel{position:fixed;right:20px;bottom:88px;z-index:2147483000;width:min(380px,calc(100vw - 24px));height:min(560px,calc(100vh - 110px));background:#fff;border:1px solid #d1d5db;border-radius:14px;box-shadow:0 12px 40px rgba(0,0,0,.28);display:flex;flex-direction:column;overflow:hidden}",
    ".panel[hidden]{display:none}",
    ".head{display:flex;align-items:center;gap:8px;padding:10px 12px;background:#1d4ed8;color:#fff}",
    ".head h2{margin:0;font-size:16px;font-weight:600;flex:1}",
    ".head button{background:transparent;border:1px solid rgba(255,255,255,.6);color:#fff;border-radius:8px;padding:4px 8px;cursor:pointer;font-size:13px}",
    ".head button:hover{background:rgba(255,255,255,.15)}",
    ".log{flex:1;overflow-y:auto;padding:12px;display:flex;flex-direction:column;gap:8px;background:#f9fafb}",
    ".msg{max-width:85%;padding:8px 12px;border-radius:14px;white-space:pre-wrap;overflow-wrap:anywhere}",
    ".msg.user{align-self:flex-end;background:#1d4ed8;color:#fff;border-bottom-right-radius:4px}",
    ".msg.bot{align-self:flex-start;background:#fff;border:1px solid #e5e7eb;border-bottom-left-radius:4px}",
    ".msg.err{align-self:flex-start;background:#fef2f2;border:1px solid #fca5a5;color:#7f1d1d}",
    ".msg.err button{margin-top:6px;display:block;background:#7f1d1d;color:#fff;border:0;border-radius:8px;padding:6px 10px;cursor:pointer}",
    ".card{align-self:flex-start;max-width:85%;background:#fff;border:2px solid #047857;border-radius:12px;padding:10px 12px}",
    ".card.failed{border-color:#b91c1c}",
    ".card dl{margin:0;display:grid;grid-template-columns:auto 1fr;gap:2px 10px;font-size:14px}",
    ".card dt{color:#4b5563}.card dd{margin:0;font-weight:600;overflow-wrap:anywhere}",
    ".typing{align-self:flex-start;display:flex;gap:4px;padding:10px 14px;background:#fff;border:1px solid #e5e7eb;border-radius:14px}",
    ".typing[hidden]{display:none}",
    ".typing i{width:7px;height:7px;border-radius:50%;background:#6b7280;animation:blink 1.2s infinite}",
    ".typing i:nth-child(2){animation-delay:.2s}.typing i:nth-child(3){animation-delay:.4s}",
    "@keyframes blink{0%,80%,100%{opacity:.25}40%{opacity:1}}",
    ".chip{display:flex;align-items:center;gap:8px;margin:0 12px;padding:6px 8px;border:1px solid #d1d5db;border-radius:10px;background:#f3f4f6;font-size:13px}",
    ".chip[hidden]{display:none}",
    ".chip img{width:32px;height:32px;object-fit:cover;border-radius:6px}",
    ".chip span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
    ".chip button{border:0;background:#e5e7eb;border-radius:50%;width:24px;height:24px;cursor:pointer}",
    ".form{display:flex;align-items:flex-end;gap:6px;padding:10px 12px;border-top:1px solid #e5e7eb}",
    ".form textarea{flex:1;resize:none;max-height:96px;min-height:40px;padding:8px 10px;border:1px solid #9ca3af;border-radius:10px}",
    ".form button{height:40px;border-radius:10px;border:0;cursor:pointer}",
    ".attach{width:40px;background:#e5e7eb}",
    ".submit{padding:0 14px;background:#1d4ed8;color:#fff;font-weight:600}",
    ".form button:disabled{opacity:.55;cursor:not-allowed}",
    ".sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}",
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

  function loadState() {
    var fallback = { customer_ref: "c_" + randomId(), conversation_id: null };
    try {
      var saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (saved && /^[A-Za-z0-9_-]{16,100}$/.test(saved.customer_ref || "")) {
        return { customer_ref: saved.customer_ref, conversation_id: saved.conversation_id || null };
      }
    } catch { /* corrupt or unavailable storage: start fresh */ }
    saveState(fallback);
    return fallback;
  }
  function saveState(s) {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(s)); } catch { /* storage unavailable */ }
  }
  function randomId() {
    var bytes = new Uint8Array(12);
    crypto.getRandomValues(bytes);
    return Array.prototype.map.call(bytes, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
  }

  var state = loadState();
  var pendingImage = null;
  var busy = false;
  var epoch = 0;
  var activeController = null;
  var pendingCooldown = 0;

  var host = h("div", { "data-haqplus-widget": "" });
  var root = host.attachShadow({ mode: "open" });
  var wrap = h("div", { "class": "w" });
  var style = h("style");
  style.textContent = CSS;

  var launcher = h("button", { "class": "launcher", type: "button", "aria-expanded": "false", "aria-controls": "panel", "aria-label": t("open") });
  launcher.innerHTML = "<svg viewBox='0 0 24 24' aria-hidden='true'><path d='M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z'/></svg>"; // static markup, no server data

  var title = h("h2", { id: "title", text: t("title") });
  var newChatBtn = h("button", { type: "button", text: t("newChat") });
  var closeBtn = h("button", { type: "button", "aria-label": t("close"), text: "\u2715" });
  var log = h("div", { "class": "log", role: "log", "aria-live": "polite", "aria-relevant": "additions", tabindex: "0", "aria-label": t("title") });
  var typing = h("div", { "class": "typing", hidden: "" }, [h("i"), h("i"), h("i"), h("span", { "class": "sr", text: t("typing") })]);
  var chipThumb = h("img", { alt: "" });
  var chipName = h("span");
  var chipRemove = h("button", { type: "button", "aria-label": t("remove"), text: "\u2715" });
  var chip = h("div", { "class": "chip", hidden: "" }, [chipThumb, chipName, chipRemove]);
  var fileInput = h("input", { type: "file", accept: IMAGE_TYPES.join(","), hidden: "" });
  var attachBtn = h("button", { "class": "attach", type: "button", "aria-label": t("attach"), title: t("attach"), text: "\uD83D\uDCCE" });
  var input = h("textarea", { rows: "1", placeholder: t("placeholder"), "aria-label": t("placeholder"), maxlength: "2000" });
  var sendBtn = h("button", { "class": "submit", type: "submit", text: t("send") });
  var form = h("form", { "class": "form" }, [fileInput, attachBtn, input, sendBtn]);
  var head = h("div", { "class": "head" }, [title, newChatBtn, closeBtn]);
  var panel = h("div", { "class": "panel", id: "panel", role: "dialog", "aria-labelledby": "title", hidden: "" }, [head, log, chip, form]);

  wrap.appendChild(style); wrap.appendChild(launcher); wrap.appendChild(panel);
  root.appendChild(wrap);
  document.body.appendChild(host);

  function addBubble(kind, text) {
    var el = h("div", { "class": "msg " + kind, text: text });
    log.insertBefore(el, typing.parentNode === log ? typing : null);
    scrollDown();
    return el;
  }
  function scrollDown() { log.scrollTop = log.scrollHeight; }

  function addOrderCard(order) {
    var failed = order.status !== "confirmed";
    // The store's own order number is what the customer (and the shop) recognises; keep our reference secondary.
    var number = order.order_number ? String(order.order_number) : "";
    var rows = [[number ? t("orderNumber") : t("order"), number || String(order.reference)]];
    if (number && order.reference) rows.push([t("reference"), String(order.reference)]);
    rows.push([t("status"), String(order.status)], [t("total"), String(order.total) + " " + String(order.currency || "")]);
    var dl = h("dl");
    rows.forEach(function (r) { dl.appendChild(h("dt", { text: r[0] })); dl.appendChild(h("dd", { text: r[1] })); });
    var card = h("div", { "class": "card" + (failed ? " failed" : ""), role: "group", "aria-label": t("order") }, [dl]);
    log.insertBefore(card, typing.parentNode === log ? typing : null);
    scrollDown();
  }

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

  function setImage(file) {
    if (pendingImage) URL.revokeObjectURL(chipThumb.src);
    pendingImage = file;
    chip.hidden = !file;
    if (file) { chipThumb.src = URL.createObjectURL(file); chipName.textContent = file.name; }
    else { chipThumb.removeAttribute("src"); chipName.textContent = ""; fileInput.value = ""; }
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

  function describeFailure(status, retryAfter) {
    if (status === 429) return t("e429").replace("{s}", String(Math.max(1, parseInt(retryAfter, 10) || 30)));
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

  function resetConversation() {
    epoch += 1; // late replies from the abandoned conversation are ignored
    stopCooldown();
    if (activeController) activeController.abort();
    setBusy(false);
    state = { customer_ref: state.customer_ref, conversation_id: null };
    saveState(state);
    while (log.firstChild) log.removeChild(log.firstChild);
    addBubble("bot", t("greeting"));
    input.focus();
  }

  function buildRequest(text, image) {
    if (image) {
      var body = new FormData();
      body.append("image", image);
      body.append("message", text);
      body.append("customer_ref", state.customer_ref);
      if (state.conversation_id) body.append("conversation_id", state.conversation_id);
      return { url: API_URL + "/api/v1/chat/image", init: { method: "POST", body: body, headers: { "X-Public-Key": PUBLIC_KEY } } };
    }
    var payload = { message: text, customer_ref: state.customer_ref };
    if (state.conversation_id) payload.conversation_id = state.conversation_id;
    return {
      url: API_URL + "/api/v1/chat",
      init: { method: "POST", body: JSON.stringify(payload), headers: { "X-Public-Key": PUBLIC_KEY, "Content-Type": "application/json" } }
    };
  }

  function handleReply(data) {
    if (data && data.conversation_id) { state.conversation_id = String(data.conversation_id); saveState(state); }
    if (data && typeof data.reply === "string") addBubble("bot", data.reply);
    if (data && data.order) addOrderCard(data.order);
  }

  function send() {
    if (busy || cooldownLeft > 0) return;
    var text = input.value.trim();
    var image = pendingImage;
    if (!text && !image) return;
    if (BENGALI.test(text)) lang = "bn";
    addBubble("user", image ? (text ? text + "\n" : "") + "\uD83D\uDDBC " + image.name : text);
    input.value = ""; setImage(null); setBusy(true);

    var req = buildRequest(text, image);
    var controller = new AbortController();
    var myEpoch = epoch;
    var timer = setTimeout(function () { controller.abort(); }, REQUEST_TIMEOUT_MS);
    req.init.signal = controller.signal;
    activeController = controller;

    // On failure the customer's draft comes back so nothing has to be retyped or re-attached.
    function restoreDraft() {
      if (!input.value) input.value = text;
      if (!pendingImage) setImage(image);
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
        fail(describeFailure(res.status, retryAfter), res.status === 404);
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

  function openPanel() {
    panel.hidden = false;
    launcher.setAttribute("aria-expanded", "true");
    launcher.setAttribute("aria-label", t("close"));
    if (!log.querySelector(".msg, .card")) addBubble("bot", t("greeting"));
    input.focus();
  }
  function closePanel() {
    panel.hidden = true;
    launcher.setAttribute("aria-expanded", "false");
    launcher.setAttribute("aria-label", t("open"));
    launcher.focus();
  }

  launcher.addEventListener("click", function () { if (panel.hidden) openPanel(); else closePanel(); });
  closeBtn.addEventListener("click", closePanel);
  newChatBtn.addEventListener("click", resetConversation);
  panel.addEventListener("keydown", function (e) { if (e.key === "Escape") { e.stopPropagation(); closePanel(); } });
  attachBtn.addEventListener("click", function () { fileInput.click(); });
  chipRemove.addEventListener("click", function () { setImage(null); input.focus(); });
  fileInput.addEventListener("change", function () {
    var file = fileInput.files && fileInput.files[0];
    if (!file) return;
    if (IMAGE_TYPES.indexOf(file.type) === -1) { fileInput.value = ""; showError(t("badType"), false); return; }
    if (file.size > MAX_IMAGE_BYTES) { fileInput.value = ""; showError(t("tooBig"), false); return; }
    setImage(file);
  });
  form.addEventListener("submit", function (e) { e.preventDefault(); send(); });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); }
  });
})();
