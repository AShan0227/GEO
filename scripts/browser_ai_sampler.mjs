#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const request = JSON.parse(fs.readFileSync(0, "utf8"));
const nodeModulesDir = request.nodeModulesDir || process.env.GEO_NODE_MODULES || "";
const requireFrom = nodeModulesDir ? path.join(nodeModulesDir, "geo-browser-sampler.js") : import.meta.url;
const require = createRequire(requireFrom);
const { chromium } = require("playwright");

const inputSelectors = [
  "textarea:not([disabled])",
  "[contenteditable='true']:not([disabled])",
  "div[contenteditable='true']:not([disabled])",
];

const submitSelectors = [
  "button[type='submit']",
  "button:has-text('发送')",
  "button:has-text('Send')",
  "button:has-text('提交')",
  "button:has-text('搜索')",
  "[aria-label*='Send']",
  "[aria-label*='发送']",
];

function slug(value) {
  return String(value || "capture").replace(/[^a-zA-Z0-9_-]+/g, "_").slice(0, 120);
}

function cleanText(value) {
  return String(value || "").replace(/\s+/g, " ").trim();
}

function compactText(value) {
  return String(value || "").replace(/\s+/g, "").trim();
}

async function closeContextWithTimeout(context, timeoutMs = 5000) {
  if (!context) return;
  await Promise.race([
    context.close().catch(() => {}),
    new Promise((resolve) => setTimeout(resolve, timeoutMs)),
  ]).catch(() => {});
}

function diffText(before, after) {
  const b = cleanText(before);
  const a = cleanText(after);
  if (!a) return "";
  if (b && a.startsWith(b)) return a.slice(b.length).trim();
  const beforeLines = new Set(String(before || "").split(/\n+/).map((line) => line.trim()).filter(Boolean));
  const lines = String(after || "").split(/\n+/).map((line) => line.trim()).filter(Boolean);
  const novel = lines.filter((line) => !beforeLines.has(line));
  return novel.join("\n").trim() || a;
}

async function extractAnswerText(page, platform, beforeText, afterText) {
  const platformText = await page.evaluate((platformName) => {
    function visible(el) {
      const style = window.getComputedStyle(el);
      if (style.visibility === "hidden" || style.display === "none") return false;
      const box = el.getBoundingClientRect();
      return box.width > 20 && box.height > 20;
    }
    const selectorMap = {
      deepseek: [
        ".ds-assistant-message-main-content",
        ".ds-markdown.ds-assistant-message-main-content",
        ".ds-markdown",
      ],
    };
    const selectors = selectorMap[platformName] || [];
    for (const selector of selectors) {
      const texts = Array.from(document.querySelectorAll(selector))
        .filter(visible)
        .map((el) => (el.innerText || el.textContent || "").trim())
        .filter(Boolean);
      if (texts.length) return texts[texts.length - 1];
    }
    return "";
  }, platform).catch(() => "");
  const cleanedPlatformText = cleanText(platformText);
  if (cleanedPlatformText.length >= 20) return platformText.trim();
  return diffText(beforeText, afterText);
}

const loginGatePatterns = [
  "请登录",
  "登录后",
  "扫码登录",
  "微信扫码",
  "手机号快捷登录",
  "发送验证码",
  "请输入验证码",
  "请输入手机号",
  "会话过期",
  "重新登录",
  "登录以同步历史会话",
  "sign in",
  "log in",
];

function detectLoginGateFromText(text) {
  const normalized = cleanText(text).toLowerCase();
  const hits = loginGatePatterns.filter((pattern) => normalized.includes(pattern.toLowerCase()));
  const strongHints = [
    "请登录后输入内容",
    "会话过期，请重新登录",
    "登录后 有问题，免费聊",
    "微信扫码登录 手机号快捷登录",
    "登录以同步历史会话",
  ];
  const hasStrongHint = strongHints.some((hint) => normalized.includes(hint.toLowerCase()));
  return {
    gated: hasStrongHint || hits.length >= 2,
    hits,
  };
}

function detectVerificationGateFromText(text) {
  const normalized = cleanText(text);
  const patterns = [
    "请选择所有符合",
    "拖拽到这里",
    "图形验证码",
    "安全验证",
    "验证失败",
    "请完成验证",
    "captcha",
    "verify you are human",
  ];
  const hits = patterns.filter((pattern) => normalized.toLowerCase().includes(pattern.toLowerCase()));
  return {
    gated: hits.length > 0,
    reason: hits.length ? `human_verification_required:${[...new Set(hits)].slice(0, 6).join(",")}` : "",
    hits,
  };
}

async function detectVerificationGate(page) {
  const bodyText = await page.locator("body").innerText({ timeout: 3000 }).catch(() => "");
  const textGate = detectVerificationGateFromText(bodyText);
  const structuralHits = await page.evaluate(() => {
    const hits = [];
    const suspiciousTokens = ["captcha", "verify", "verification", "geetest", "tcaptcha", "challenge"];
    const cnTokens = ["验证码", "安全验证", "图形验证", "滑块", "拖拽", "人机验证"];
    const tokenHit = (value) => {
      const text = String(value || "").toLowerCase();
      return suspiciousTokens.some((token) => text.includes(token)) || cnTokens.some((token) => text.includes(token));
    };
    for (const element of Array.from(document.querySelectorAll("iframe, img, canvas, div, section, aside"))) {
      const attrs = [
        element.id,
        element.className,
        element.getAttribute("aria-label"),
        element.getAttribute("title"),
        element.getAttribute("src"),
        element.getAttribute("data-testid"),
      ].join(" ");
      if (tokenHit(attrs)) {
        hits.push(`${element.tagName.toLowerCase()}:${String(attrs).slice(0, 80)}`);
        continue;
      }
      if (element.tagName.toLowerCase() === "canvas") {
        const nearby = [
          element.parentElement?.innerText,
          element.closest("div")?.innerText,
          document.body?.innerText,
        ].join(" ");
        if (tokenHit(nearby)) hits.push("canvas:verification_nearby_text");
      }
    }
    return hits.slice(0, 6);
  }).catch(() => []);
  const hits = [...new Set([...(textGate.hits || []), ...structuralHits])];
  return {
    gated: textGate.gated || structuralHits.length > 0,
    reason: hits.length ? `human_verification_required:${hits.slice(0, 6).join(",")}` : "",
    hits,
    bodyText,
  };
}

function detectAccountRestrictionFromText(text) {
  const normalized = cleanText(text);
  const patterns = [
    "账号已被禁言",
    "你的账号已被禁言",
    "账号被禁言",
    "被禁言至",
    "违反用户使用规范",
    "违反用户使用规定",
    "账号存在异常",
    "账号已冻结",
    "账号有违规行为",
    "账号已被限制",
    "账号受限",
    "账户受限",
    "account suspended",
    "account restricted",
    "account disabled",
  ];
  const hits = patterns.filter((pattern) => normalized.toLowerCase().includes(pattern.toLowerCase()));
  return {
    blocked: hits.length > 0,
    reason: hits.length ? `account_suspended_or_restricted:${[...new Set(hits)].slice(0, 6).join(",")}` : "",
    hits,
  };
}

function detectLoginGateFromHtml(html) {
  const normalized = String(html || "").toLowerCase();
  const htmlHints = [
    '"is_login":false',
    "\"is_login\":false",
    "account_info_error",
    "会话过期，请重新登录",
    "data-placeholder=\"请登录后输入内容\"",
    "data-placeholder='请登录后输入内容'",
  ];
  const hits = htmlHints.filter((hint) => normalized.includes(hint.toLowerCase()));
  return {
    gated: hits.length > 0,
    hits,
  };
}

async function detectLoginGate(page) {
  const bodyText = await page.locator("body").innerText({ timeout: 5000 }).catch(() => "");
  const html = await page.content().catch(() => "");
  const textGate = detectLoginGateFromText(bodyText);
  const htmlGate = detectLoginGateFromHtml(html);
  const gatedInputCount = await page
    .locator("[placeholder*='请登录'], [data-placeholder*='请登录']")
    .count()
    .catch(() => 0);
  const gated = textGate.gated || htmlGate.gated || gatedInputCount > 0;
  const hits = [...textGate.hits, ...htmlGate.hits, ...(gatedInputCount > 0 ? ["请登录输入框"] : [])];
  return {
    gated,
    reason: gated ? `login_required_or_session_expired:${[...new Set(hits)].slice(0, 6).join(",")}` : "",
    bodyText,
  };
}

async function waitForManualInterventionClear(page, request) {
  const waitMs = Number(request.manualInterventionWaitMs || 0);
  if (!waitMs) return { cleared: false, reason: "manual_intervention_wait_disabled", bodyText: "" };

  const deadline = Date.now() + waitMs;
  let lastReason = "";
  let bodyText = "";
  while (Date.now() < deadline) {
    await page.bringToFront().catch(() => {});
    await dismissKnownPopups(page).catch(() => {});
    bodyText = await page.locator("body").innerText({ timeout: 3000 }).catch(() => "");
    const accountRestriction = detectAccountRestrictionFromText(bodyText);
    if (accountRestriction.blocked) {
      return { cleared: false, reason: accountRestriction.reason, bodyText };
    }
    const verificationGate = await detectVerificationGate(page).catch(() => detectVerificationGateFromText(bodyText));
    const loginGate = await detectLoginGate(page).catch(() => ({ gated: false, reason: "", hits: [] }));
    const input = await findChatInput(page, 1000);
    const loginButtonVisible = await hasVisibleLoginButton(page).catch(() => false);
    const loggedInShell = await hasLoggedInShell(page).catch(() => false);
    lastReason = verificationGate.reason || loginGate.reason || (loginButtonVisible ? "login_button_visible" : "");
    const loginReady = isLoginReadyForPlatform(request.platform, {
      input,
      loggedInShell,
      loginButtonVisible,
      loginGate,
      verificationGate,
    });
    if (loginReady) {
      return { cleared: true, reason: "", bodyText };
    }
    await page.waitForTimeout(2000);
  }
  return { cleared: false, reason: lastReason || "manual_intervention_wait_timeout", bodyText };
}

function isLoginReadyForPlatform(platform, { input, loggedInShell, loginButtonVisible, loginGate, verificationGate }) {
  if (verificationGate?.gated || loginGate?.gated || loginButtonVisible) return false;
  if (platform === "doubao") return Boolean(loggedInShell);
  return Boolean(input || loggedInShell);
}

async function hasVisibleLoginButton(page) {
  return Boolean(await findVisibleExactLoginButton(page));
}

async function findVisibleExactLoginButton(page) {
  const candidates = await page.locator("button, a, [role='button'], div, span").all().catch(() => []);
  const matches = [];
  for (const candidate of candidates) {
    try {
      if (!(await candidate.isVisible({ timeout: 200 }))) continue;
      const text = cleanText(await candidate.innerText({ timeout: 200 }).catch(() => ""));
      if (!["登录", "Sign in", "Log in"].includes(text)) continue;
      const box = await candidate.boundingBox().catch(() => null);
      if (!box || box.width < 20 || box.height < 12) continue;
      matches.push({ locator: candidate, y: box.y, area: box.width * box.height });
    } catch {
      continue;
    }
  }
  matches.sort((a, b) => b.y - a.y || a.area - b.area);
  return matches[0]?.locator || null;
}

async function fillLoginPhoneIfPresent(page, phone) {
  const cleanPhone = String(phone || "").replace(/\D+/g, "");
  if (!cleanPhone) return false;
  const phoneLocatorFactories = [
    () => page.getByPlaceholder("请输入手机号"),
    () => page.getByPlaceholder(/手机号/),
    () => page.locator("input[placeholder*='请输入手机号']"),
    () => page.locator("input[placeholder*='手机号']"),
    () => page.locator("input[autocomplete='tel']"),
    () => page.locator("input[inputmode='tel']"),
    () => page.locator("input[type='tel']"),
    () => page.locator("input[type='text']"),
    () => page.locator("input:not([type])"),
  ];
  let filled = false;
  for (const makeLocator of phoneLocatorFactories) {
    const locators = await makeLocator().all().catch(() => []);
    const visibleLocators = [];
    for (const locator of locators) {
      const box = await locator.boundingBox().catch(() => null);
      if (!box || box.width < 80 || box.height < 16) continue;
      if (!(await locator.isVisible({ timeout: 300 }).catch(() => false))) continue;
      visibleLocators.push({ locator, x: box.x, y: box.y });
    }
    visibleLocators.sort((a, b) => b.y - a.y || b.x - a.x);
    const locator = visibleLocators[0]?.locator;
    if (!locator) continue;
    try {
      await locator.click({ force: true }).catch(() => {});
      await locator.fill(cleanPhone).catch(async () => {
        await locator.press(process.platform === "darwin" ? "Meta+A" : "Control+A").catch(() => {});
        await locator.type(cleanPhone, { delay: 20 });
      });
      await locator.evaluate((node) => {
        node.dispatchEvent(new Event("input", { bubbles: true }));
        node.dispatchEvent(new Event("change", { bubbles: true }));
      }).catch(() => {});
      filled = true;
      break;
    } catch {
      continue;
    }
  }
  if (!filled) return false;
  const checkboxes = await page.locator("input[type='checkbox'], [role='checkbox']").all().catch(() => []);
  for (const checkbox of checkboxes) {
    if (await checkbox.isVisible({ timeout: 500 }).catch(() => false)) {
      const checked = await checkbox.isChecked().catch(() => false);
      if (!checked) await checkbox.click({ force: true }).catch(() => {});
      break;
    }
  }
  const verificationInputs = [
    page.getByPlaceholder(/验证码/),
    page.locator("input[placeholder*='验证码']"),
    page.locator("input[type='number']"),
    page.locator("input[inputmode='numeric']"),
  ];
  let verificationValue = "";
  for (const locatorFactory of verificationInputs) {
    const locator = locatorFactory.first();
    if (!(await locator.isVisible({ timeout: 300 }).catch(() => false))) continue;
    verificationValue = String(await locator.inputValue({ timeout: 300 }).catch(() => "")).trim();
    break;
  }
  const bodyText = await page.locator("body").innerText({ timeout: 1000 }).catch(() => "");
  if (/^\d{6}$/.test(verificationValue)) {
    const submit = page.locator("button:has-text('登录'), [role='button']:has-text('登录')").last();
    if (await submit.isVisible({ timeout: 500 }).catch(() => false)) {
      await submit.click({ force: true }).catch(() => {});
      await page.waitForTimeout(1500);
    }
    return true;
  }
  if (bodyText.includes("后重发") || bodyText.includes("验证码发送")) {
    return true;
  }
  const nextSelectors = [
    "button:has-text('下一步')",
    "button:has-text('Next')",
    "button:has-text('发送验证码')",
    "button:has-text('获取验证码')",
    "[role='button']:has-text('发送验证码')",
    "[role='button']:has-text('获取验证码')",
    "text=发送验证码",
    "text=获取验证码",
    "text=重新发送",
  ];
  for (const selector of nextSelectors) {
    const nextButton = page.locator(selector).first();
    if (await nextButton.isVisible({ timeout: 500 }).catch(() => false)) {
      await nextButton.click({ force: true }).catch(() => {});
      await page.waitForTimeout(1500);
      break;
    }
  }
  return true;
}

async function dismissRestoreBubble(page) {
  const bodyText = await page.locator("body").innerText({ timeout: 1000 }).catch(() => "");
  if (!bodyText.includes("要恢复页面吗") && !bodyText.includes("未正确关闭")) return;
  const closeButton = page.locator("button:has-text('关闭'), [aria-label='关闭'], [aria-label='Close']").last();
  if (await closeButton.isVisible({ timeout: 500 }).catch(() => false)) {
    await closeButton.click().catch(() => {});
    await page.waitForTimeout(500);
  }
}

async function dismissKnownPopups(page) {
  const popupButtons = [
    "button:has-text('稍后再说')",
    "button:has-text('以后再说')",
    "button:has-text('我知道了')",
    "button:has-text('知道了')",
    "button:has-text('跳过')",
    "[role='button']:has-text('稍后再说')",
    "[role='button']:has-text('以后再说')",
  ];
  for (const selector of popupButtons) {
    const button = page.locator(selector).first();
    if (await button.isVisible({ timeout: 300 }).catch(() => false)) {
      await button.click().catch(() => {});
      await page.waitForTimeout(600);
      return true;
    }
  }
  return false;
}

async function dismissChromeIntro(page, portalUrl = "") {
  const currentUrl = page.url();
  const bodyText = await page.locator("body").innerText({ timeout: 1000 }).catch(() => "");
  const looksLikeIntro =
    currentUrl.startsWith("chrome://intro") ||
    bodyText.includes("登录 Chromium") ||
    bodyText.includes("保持未登录状态") ||
    bodyText.includes("Set up your new Chrome profile");
  if (!looksLikeIntro) return false;

  const keepBrowsingButton = page
    .locator(
      "button:has-text('保持未登录状态'), button:has-text('Start browsing'), button:has-text('Continue without an account'), text=保持未登录状态"
    )
    .first();
  if (await keepBrowsingButton.isVisible({ timeout: 700 }).catch(() => false)) {
    await keepBrowsingButton.click().catch(() => {});
    await page.waitForTimeout(800);
  }
  if (portalUrl) {
    await page.goto(portalUrl, { waitUntil: "domcontentloaded", timeout: 45000 }).catch(() => {});
    await page.waitForTimeout(1200);
  }
  return true;
}

async function prepareLoginForm(page, phone) {
  await dismissChromeIntro(page);
  await dismissRestoreBubble(page);
  await dismissKnownPopups(page);
  const loginButton = await findVisibleExactLoginButton(page);
  if (loginButton) {
    await loginButton.click().catch(() => {});
    await page.waitForTimeout(1200);
  }
  await fillLoginPhoneIfPresent(page, phone);
}

async function hasLoggedInShell(page) {
  const bodyText = await page.locator("body").innerText({ timeout: 1000 }).catch(() => "");
  if (
    bodyText.includes("登录以解锁更多功能") ||
    bodyText.includes("登录以同步历史会话") ||
    bodyText.includes("输入 6 位验证码") ||
    bodyText.includes("关于豆包")
  ) return false;
  const shellHints = ["历史对话", "新对话", "云盘", "发消息"];
  const hitCount = shellHints.filter((hint) => bodyText.includes(hint)).length;
  return hitCount >= 3;
}

async function findChatInput(page, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    for (const selector of inputSelectors) {
      const locators = await page.locator(selector).all();
      for (const locator of locators) {
        try {
          if (!(await locator.isVisible())) continue;
          const box = await locator.boundingBox();
          if (!box || box.width < 120 || box.height < 20) continue;
          return { locator, selector };
        } catch {
          continue;
        }
      }
    }
    await page.waitForTimeout(500);
  }
  return null;
}

async function fillInput(input, queryText) {
  const locator = input.locator;
  const tagName = await locator.evaluate((node) => node.tagName.toLowerCase()).catch(() => "");
  if (tagName === "textarea" || tagName === "input") {
    await locator.fill(queryText);
  } else {
    await locator.click();
    await locator.evaluate((node) => {
      node.textContent = "";
      node.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "deleteContentBackward", data: "" }));
    }).catch(() => {});
    await locator.type(queryText, { delay: 8 });
  }
}

async function clickSubmitButtonNearInput(page, input) {
  const inputBox = await input.locator.boundingBox().catch(() => null);
  if (!inputBox) return false;
  const buttons = await page.locator("button, [role='button'], [aria-label], div").all().catch(() => []);
  const candidates = [];
  for (const button of buttons) {
    const box = await button.boundingBox().catch(() => null);
    if (!box || box.width < 20 || box.height < 20 || box.width > 120 || box.height > 120) continue;
    if (!(await button.isVisible({ timeout: 200 }).catch(() => false))) continue;
    const disabled = await button.evaluate((node) => {
      const ariaDisabled = node.getAttribute("aria-disabled") === "true";
      return Boolean(node.disabled || ariaDisabled);
    }).catch(() => false);
    if (disabled) continue;
    const centerY = box.y + box.height / 2;
    const centerX = box.x + box.width / 2;
    const nearInputVertically = centerY >= inputBox.y - 90 && centerY <= inputBox.y + inputBox.height + 90;
    const rightSide = centerX >= inputBox.x + inputBox.width * 0.55;
    if (!nearInputVertically || !rightSide) continue;
    const text = cleanText(await button.innerText({ timeout: 200 }).catch(() => ""));
    const aria = cleanText(await button.getAttribute("aria-label").catch(() => ""));
    if (["更多", "下载电脑版", "语音输入"].includes(text) || ["更多", "下载电脑版"].includes(aria)) continue;
    candidates.push({ locator: button, x: centerX, y: centerY, text });
  }
  candidates.sort((a, b) => b.x - a.x || b.y - a.y);
  const target = candidates[0]?.locator;
  if (!target) return false;
  await target.click({ force: true }).catch(() => {});
  await page.waitForTimeout(1200);
  return true;
}

async function clickDoubaoSendCoordinate(page, input) {
  const viewport = page.viewportSize();
  if (!viewport) return false;
  await page.keyboard.press("Escape").catch(() => {});
  await page.waitForTimeout(200);
  const x = viewport.width - 207;
  const y = viewport.height - 45;
  await page.mouse.click(x, y).catch(() => {});
  await page.waitForTimeout(1200);
  return true;
}

async function submitQuery(page, input, platform = "") {
  if (platform === "doubao") {
    await page.keyboard.press("Escape").catch(() => {});
    await page.waitForTimeout(200);
  }
  for (const selector of submitSelectors) {
    const button = page.locator(selector).last();
    try {
      if (await button.isVisible()) {
        await button.click();
        return "button";
      }
    } catch {
      continue;
    }
  }
  if (await clickSubmitButtonNearInput(page, input)) return "nearby_button";
  if (platform === "doubao" && await clickDoubaoSendCoordinate(page, input)) return "coordinate_send";
  await input.locator.press(platform === "doubao" ? "Meta+Enter" : "Enter").catch(() => {});
  await page.waitForTimeout(1200);
  if (platform === "doubao" && await clickDoubaoSendCoordinate(page, input)) return "coordinate_send_after_hotkey";
  if (platform === "doubao" && await clickSubmitButtonNearInput(page, input)) return "nearby_button_after_hotkey";
  return "enter";
}

async function startFreshConversation(page, platform = "") {
  const selectors = [
    "button:has-text('新对话')",
    "[role='button']:has-text('新对话')",
    "a:has-text('新对话')",
    "button:has-text('开启新对话')",
    "[role='button']:has-text('开启新对话')",
    "button:has-text('New chat')",
    "[role='button']:has-text('New chat')",
    "a:has-text('New chat')",
    "button[aria-label*='新对话']",
    "[aria-label*='新对话']",
    "button[aria-label*='New chat']",
    "[aria-label*='New chat']",
  ];
  for (const selector of selectors) {
    const candidates = await page.locator(selector).all().catch(() => []);
    const visible = [];
    for (const candidate of candidates) {
      const box = await candidate.boundingBox().catch(() => null);
      if (!box || box.width < 10 || box.height < 10) continue;
      if (!(await candidate.isVisible({ timeout: 300 }).catch(() => false))) continue;
      visible.push({ locator: candidate, x: box.x, y: box.y });
    }
    visible.sort((a, b) => a.x - b.x || a.y - b.y);
    const target = visible[0]?.locator;
    if (!target) continue;
    await target.click({ force: true }).catch(() => {});
    await page.waitForTimeout(1500);
    await dismissKnownPopups(page);
    return true;
  }
  const platformHints = {
    deepseek: /新对话|new chat/i,
    kimi: /新对话|new chat/i,
    doubao: /新对话|new chat/i,
    yuanbao: /新对话|new chat/i,
  };
  const bodyText = await page.locator("body").innerText({ timeout: 1000 }).catch(() => "");
  return Boolean(platformHints[platform] && platformHints[platform].test(bodyText));
}

async function isGenerationLikelyActive(page) {
  return Boolean(await page.evaluate(() => {
    function visible(el) {
      const style = window.getComputedStyle(el);
      if (style.visibility === "hidden" || style.display === "none") return false;
      const box = el.getBoundingClientRect();
      return box.width > 4 && box.height > 4;
    }
    const busy = Array.from(document.querySelectorAll("[aria-busy='true'], [data-loading='true']")).some(visible);
    if (busy) return true;
    return Array.from(document.querySelectorAll("button, [role='button'], div, svg")).some((el) => {
      if (!visible(el)) return false;
      const haystack = [
        el.getAttribute("aria-label"),
        el.getAttribute("title"),
        el.getAttribute("name"),
        el.className && String(el.className),
        el.textContent,
      ].filter(Boolean).join(" ").toLowerCase();
      if (!haystack) return false;
      if (/(停止|中止|stop|generating|loading|responding|send-button-container[^]*stop)/i.test(haystack)) return true;
      return false;
    });
  }).catch(() => false));
}

async function waitForAnswerSettled(page, maxWaitMs) {
  const deadline = Date.now() + Math.max(1000, maxWaitMs);
  const stableWindowMs = 3500;
  let lastText = "";
  let latestText = "";
  let bestText = "";
  let stableSince = Date.now();

  while (Date.now() < deadline) {
    latestText = await page.locator("body").innerText({ timeout: 8000 }).catch(() => latestText);
    if (latestText.length > bestText.length) bestText = latestText;
    if (latestText === lastText) {
      const active = await isGenerationLikelyActive(page);
      if (!active && Date.now() - stableSince >= stableWindowMs) break;
    } else {
      lastText = latestText;
      stableSince = Date.now();
    }
    await page.waitForTimeout(1000);
  }
  return latestText || bestText;
}

async function collectLinks(page, portalUrl) {
  const portalHost = new URL(portalUrl).host.replace(/^www\./, "");
  const ignoredHostSuffixes = [
    portalHost,
    "moonshot.cn",
    "kimi.com",
    "deepseek.com",
    "doubao.com",
    "volccdn.com",
    "byteimg.com",
    "mokahr.com",
    "miit.gov.cn",
    "beian.gov.cn",
  ];
  const urls = await page.$$eval("a[href]", (anchors) =>
    anchors.map((a) => a.href).filter((href) => href && /^https?:\/\//i.test(href))
  ).catch(() => []);
  return [...new Set(urls)]
    .filter((url) => {
      try {
        const host = new URL(url).host.replace(/^www\./, "");
        return host && !ignoredHostSuffixes.some((suffix) => host === suffix || host.endsWith(`.${suffix}`));
      } catch {
        return false;
      }
    })
    .slice(0, 50);
}

function pathsForTask(outputDir, taskId) {
  return {
    screenshotPath: path.join(outputDir, `${slug(taskId)}.png`),
    snapshotPath: path.join(outputDir, `${slug(taskId)}.html`),
    networkPath: path.join(outputDir, `${slug(taskId)}.network.json`),
  };
}

async function capturePageArtifacts(page, networkEvents, outputDir, taskId) {
  const { screenshotPath, snapshotPath, networkPath } = pathsForTask(outputDir, taskId);
  await page.screenshot({ path: screenshotPath, fullPage: true }).catch(() => {});
  fs.writeFileSync(snapshotPath, await page.content().catch(() => ""), "utf8");
  fs.writeFileSync(networkPath, JSON.stringify(networkEvents, null, 2), "utf8");
  return { screenshotPath, snapshotPath, networkPath };
}

async function markAndWaitForManualIntervention(page, request, reason, taskId, outputDir, networkEvents) {
  await page.bringToFront().catch(() => {});
  const artifacts = await capturePageArtifacts(page, networkEvents, outputDir, taskId);
  const markerPath = path.join(outputDir, `${slug(taskId)}.manual_intervention.json`);
  const bodyText = await page.locator("body").innerText({ timeout: 3000 }).catch(() => "");
  fs.writeFileSync(markerPath, JSON.stringify({
    schema_version: "hedgehog.manual_intervention_marker.v1",
    status: "manual_intervention_required",
    reason,
    platform: request.platform,
    account_id: request.accountId || path.basename(String(request.userDataDir || "")),
    task_id: taskId,
    portal_url: request.portalUrl,
    profile_dir: request.userDataDir || "",
    screenshot_path: artifacts.screenshotPath,
    page_snapshot_path: artifacts.snapshotPath,
    network_log_path: artifacts.networkPath,
    detected_at: new Date().toISOString(),
    operator_instruction: "Do not open a new browser window for this account. Solve the visible login/CAPTCHA challenge on the current page; the sampler will resume if the gate clears before the wait deadline.",
    page_text_excerpt: cleanText(bodyText).slice(0, 2000),
  }, null, 2) + "\n", "utf8");
  return waitForManualInterventionClear(page, request);
}

async function runPromptTurn(page, turn, beforeText, request, outputDir, networkEvents) {
  const taskId = turn.taskId || request.taskId || "conversation_turn";
  const queryText = turn.queryText || "";
  const input = await findChatInput(page, Number(request.inputWaitMs || 12000));
  if (!input) {
    const bodyText = await page.locator("body").innerText({ timeout: 3000 }).catch(() => "");
    const accountRestriction = detectAccountRestrictionFromText(bodyText);
    const verificationGate = await detectVerificationGate(page).catch(() => ({ gated: false, reason: "", hits: [] }));
    if (!accountRestriction.blocked && verificationGate.gated) {
      const waitResult = await markAndWaitForManualIntervention(
        page,
        request,
        verificationGate.reason,
        taskId,
        outputDir,
        networkEvents
      );
      if (waitResult.cleared) {
        return runPromptTurn(page, turn, beforeText, request, outputDir, networkEvents);
      }
    }
    const artifacts = await capturePageArtifacts(page, networkEvents, outputDir, taskId);
    return {
      result: {
        status: accountRestriction.blocked ? "account_suspended" : "manual_intervention_required",
        reason: accountRestriction.reason || verificationGate.reason || "chat_input_not_found_or_login_required",
        platform: request.platform,
        task_id: taskId,
        portal_url: request.portalUrl,
        turn_index: turn.turnIndex,
        turn_kind: turn.turnKind,
        citations: await collectLinks(page, request.portalUrl),
        answer_text: "",
        screenshot_path: artifacts.screenshotPath,
        page_snapshot_path: artifacts.snapshotPath,
        network_log_path: artifacts.networkPath,
        model_version: "web-ui-live",
      },
      afterText: beforeText,
      shouldContinue: false,
    };
  }

  try {
    await fillInput(input, queryText);
  } catch (error) {
    const gate = await detectLoginGate(page);
    const bodyText = await page.locator("body").innerText({ timeout: 3000 }).catch(() => "");
    const accountRestriction = detectAccountRestrictionFromText(bodyText);
    const verificationGate = await detectVerificationGate(page).catch(() => ({ gated: false, reason: "", hits: [] }));
    const artifacts = await capturePageArtifacts(page, networkEvents, outputDir, taskId);
    if (accountRestriction.blocked) {
      return {
        result: {
          status: "account_suspended",
          reason: accountRestriction.reason,
          platform: request.platform,
          task_id: taskId,
          portal_url: request.portalUrl,
          turn_index: turn.turnIndex,
          turn_kind: turn.turnKind,
          citations: await collectLinks(page, request.portalUrl),
          answer_text: "",
          screenshot_path: artifacts.screenshotPath,
          page_snapshot_path: artifacts.snapshotPath,
          network_log_path: artifacts.networkPath,
          model_version: "web-ui-live",
        },
        afterText: beforeText,
        shouldContinue: false,
      };
    }
    if (gate.gated || verificationGate.gated) {
      const waitResult = await markAndWaitForManualIntervention(
        page,
        request,
        verificationGate.reason || gate.reason,
        taskId,
        outputDir,
        networkEvents
      );
      if (waitResult.cleared) {
        return runPromptTurn(page, turn, beforeText, request, outputDir, networkEvents);
      }
      return {
        result: {
          status: "manual_intervention_required",
          reason: verificationGate.reason || gate.reason,
          platform: request.platform,
          task_id: taskId,
          portal_url: request.portalUrl,
          turn_index: turn.turnIndex,
          turn_kind: turn.turnKind,
          citations: await collectLinks(page, request.portalUrl),
          answer_text: "",
          screenshot_path: artifacts.screenshotPath,
          page_snapshot_path: artifacts.snapshotPath,
          network_log_path: artifacts.networkPath,
          model_version: "web-ui-live",
        },
        afterText: beforeText,
        shouldContinue: false,
      };
    }
    throw error;
  }

  const submitMode = await submitQuery(page, input, request.platform);
  let afterText = await waitForAnswerSettled(page, Number(request.waitAfterSubmitMs || 15000));
  const accountRestriction = detectAccountRestrictionFromText(afterText);
  let verificationGate = await detectVerificationGate(page).catch(() => detectVerificationGateFromText(afterText));
  let afterGate = detectLoginGateFromText(afterText);
  if (!accountRestriction.blocked && (verificationGate.gated || afterGate.gated)) {
    const waitResult = await markAndWaitForManualIntervention(
      page,
      request,
      verificationGate.reason || `login_required_after_submit:${afterGate.hits.slice(0, 6).join(",")}`,
      taskId,
      outputDir,
      networkEvents
    );
    if (waitResult.cleared) {
      afterText = await waitForAnswerSettled(page, Number(request.waitAfterSubmitMs || 15000));
      verificationGate = await detectVerificationGate(page).catch(() => detectVerificationGateFromText(afterText));
      afterGate = detectLoginGateFromText(afterText);
    }
  }
  const artifacts = await capturePageArtifacts(page, networkEvents, outputDir, taskId);
  if (accountRestriction.blocked) {
    return {
      result: {
        status: "account_suspended",
        reason: accountRestriction.reason,
        platform: request.platform,
        task_id: taskId,
        portal_url: request.portalUrl,
        input_selector: input.selector,
        submit_mode: submitMode,
        turn_index: turn.turnIndex,
        turn_kind: turn.turnKind,
        answer_text: "",
        full_page_text: cleanText(afterText).slice(0, 20000),
        citations: await collectLinks(page, request.portalUrl),
        screenshot_path: artifacts.screenshotPath,
        page_snapshot_path: artifacts.snapshotPath,
        network_log_path: artifacts.networkPath,
        model_version: "web-ui-live",
      },
      afterText,
      shouldContinue: false,
    };
  }
  if (verificationGate.gated) {
    return {
      result: {
        status: "manual_intervention_required",
        reason: verificationGate.reason,
        platform: request.platform,
        task_id: taskId,
        portal_url: request.portalUrl,
        input_selector: input.selector,
        submit_mode: submitMode,
        turn_index: turn.turnIndex,
        turn_kind: turn.turnKind,
        answer_text: "",
        full_page_text: cleanText(afterText).slice(0, 20000),
        citations: await collectLinks(page, request.portalUrl),
        screenshot_path: artifacts.screenshotPath,
        page_snapshot_path: artifacts.snapshotPath,
        network_log_path: artifacts.networkPath,
        model_version: "web-ui-live",
      },
      afterText,
      shouldContinue: false,
    };
  }
  if (afterGate.gated) {
    return {
      result: {
        status: "manual_intervention_required",
        reason: `login_required_after_submit:${afterGate.hits.slice(0, 6).join(",")}`,
        platform: request.platform,
        task_id: taskId,
        portal_url: request.portalUrl,
        input_selector: input.selector,
        submit_mode: submitMode,
        turn_index: turn.turnIndex,
        turn_kind: turn.turnKind,
        answer_text: "",
        citations: await collectLinks(page, request.portalUrl),
        screenshot_path: artifacts.screenshotPath,
        page_snapshot_path: artifacts.snapshotPath,
        network_log_path: artifacts.networkPath,
        model_version: "web-ui-live",
      },
      afterText,
      shouldContinue: false,
    };
  }

  const answerText = await extractAnswerText(page, request.platform, beforeText, afterText);
  const queryAnchor = compactText(queryText).slice(0, 12);
  const promptVisible = queryAnchor ? compactText(afterText).includes(queryAnchor) : true;
  const answerDetected = Boolean(answerText && (promptVisible || cleanText(answerText).length >= 40));
  return {
    result: {
      status: answerDetected ? "completed" : "submitted_no_answer_detected",
      reason: answerDetected ? (promptVisible ? "" : "prompt_not_visible_but_answer_text_changed") : "page_text_did_not_change_enough",
      platform: request.platform,
      task_id: taskId,
      portal_url: request.portalUrl,
      input_selector: input.selector,
      submit_mode: submitMode,
      turn_index: turn.turnIndex,
      turn_kind: turn.turnKind,
      answer_text: answerText,
      full_page_text: cleanText(afterText).slice(0, 20000),
      citations: await collectLinks(page, request.portalUrl),
      screenshot_path: artifacts.screenshotPath,
      page_snapshot_path: artifacts.snapshotPath,
      network_log_path: artifacts.networkPath,
      model_version: "web-ui-live",
    },
    afterText,
    shouldContinue: answerDetected,
  };
}

async function main() {
  const outputDir = request.outputDir || process.cwd();
  const userDataDir = request.userDataDir || path.join(outputDir, "profile");
  fs.mkdirSync(outputDir, { recursive: true });
  fs.mkdirSync(userDataDir, { recursive: true });

  const screenshotPath = path.join(outputDir, `${slug(request.taskId)}.png`);
  const snapshotPath = path.join(outputDir, `${slug(request.taskId)}.html`);
  const networkPath = path.join(outputDir, `${slug(request.taskId)}.network.json`);
  const networkEvents = [];
  const timeoutMs = Number(request.timeoutMs || 45000);
  const waitAfterSubmitMs = Number(request.waitAfterSubmitMs || 15000);

  function saveNetworkLog() {
    fs.writeFileSync(networkPath, JSON.stringify(networkEvents, null, 2), "utf8");
  }

  let context;
  try {
    const launchOptions = {
      headless: Boolean(request.headless),
      slowMo: Number(request.slowMoMs || 0),
      viewport: { width: 1440, height: 1000 },
      locale: request.locale || "zh-CN",
      args: [
        "--disable-blink-features=AutomationControlled",
        "--disable-session-crashed-bubble",
        "--noerrdialogs",
      ],
    };
    if (request.browserChannel) {
      launchOptions.channel = String(request.browserChannel);
    }
    context = await chromium.launchPersistentContext(userDataDir, launchOptions);
    const page = context.pages()[0] || await context.newPage();
    page.on("response", (response) => {
      if (networkEvents.length >= 1000) return;
      const request = response.request();
      networkEvents.push({
        url: response.url(),
        status: response.status(),
        method: request.method(),
        resource_type: request.resourceType(),
        content_type: response.headers()["content-type"] || "",
        captured_at: new Date().toISOString(),
      });
    });
    page.setDefaultTimeout(timeoutMs);
    await page.goto(request.portalUrl, { waitUntil: "domcontentloaded", timeout: timeoutMs });
    await dismissChromeIntro(page, request.portalUrl);
    await page.waitForTimeout(Number(request.initialWaitMs || 5000));
    await dismissChromeIntro(page, request.portalUrl);
    await dismissKnownPopups(page);

    if (request.loginOnly) {
      await prepareLoginForm(page, request.loginPhone);
      await page.screenshot({ path: screenshotPath, fullPage: true }).catch(() => {});
      fs.writeFileSync(snapshotPath, await page.content().catch(() => ""), "utf8");
      const waitMs = Number(request.loginWaitMs || 600000);
      const deadline = Date.now() + waitMs;
      let loginReady = false;
      let lastGate = await detectLoginGate(page);
      while (Date.now() < deadline) {
        await prepareLoginForm(page, request.loginPhone);
        await dismissKnownPopups(page);
        lastGate = await detectLoginGate(page);
        const input = await findChatInput(page, 1000);
        const loginButtonVisible = await hasVisibleLoginButton(page);
        const loggedInShell = await hasLoggedInShell(page);
        const loginReadyForPlatform = isLoginReadyForPlatform(request.platform, {
          input,
          loggedInShell,
          loginButtonVisible,
          loginGate: lastGate,
          verificationGate: { gated: false },
        });
        if (loginReadyForPlatform) {
          loginReady = true;
          break;
        }
        await page.waitForTimeout(2000);
      }
      await page.screenshot({ path: screenshotPath, fullPage: true }).catch(() => {});
      fs.writeFileSync(snapshotPath, await page.content().catch(() => ""), "utf8");
      const loginBodyText = await page.locator("body").innerText({ timeout: 3000 }).catch(() => "");
      const accountRestriction = detectAccountRestrictionFromText(loginBodyText);
      const loginGate = loginReady ? { gated: false, reason: "", hits: [] } : await detectLoginGate(page);
      saveNetworkLog();
      console.log(JSON.stringify({
        status: accountRestriction.blocked ? "account_suspended" : loginGate.gated ? "manual_intervention_required" : "login_prepare_completed",
        reason: accountRestriction.reason || loginGate.reason,
        platform: request.platform,
        task_id: request.taskId,
        portal_url: request.portalUrl,
        screenshot_path: screenshotPath,
        page_snapshot_path: snapshotPath,
        network_log_path: networkPath,
        answer_text: "",
        citations: await collectLinks(page, request.portalUrl),
      }));
      return;
    }

    const initialBodyText = await page.locator("body").innerText({ timeout: 3000 }).catch(() => "");
    const initialAccountRestriction = detectAccountRestrictionFromText(initialBodyText);
    if (initialAccountRestriction.blocked) {
      await page.screenshot({ path: screenshotPath, fullPage: true }).catch(() => {});
      fs.writeFileSync(snapshotPath, await page.content().catch(() => ""), "utf8");
      saveNetworkLog();
      console.log(JSON.stringify({
        status: "account_suspended",
        reason: initialAccountRestriction.reason,
        platform: request.platform,
        task_id: request.taskId,
        portal_url: request.portalUrl,
        screenshot_path: screenshotPath,
        page_snapshot_path: snapshotPath,
        network_log_path: networkPath,
        citations: await collectLinks(page, request.portalUrl),
        answer_text: "",
      }));
      return;
    }

    let beforeGate = await detectLoginGate(page);
    let beforeVerificationGate = await detectVerificationGate(page).catch(() => ({ gated: false, reason: "", hits: [] }));
    if (beforeGate.gated || beforeVerificationGate.gated) {
      const waitResult = await markAndWaitForManualIntervention(
        page,
        request,
        beforeVerificationGate.reason || beforeGate.reason,
        request.taskId,
        outputDir,
        networkEvents
      );
      if (waitResult.cleared) {
        beforeGate = await detectLoginGate(page);
        beforeVerificationGate = await detectVerificationGate(page).catch(() => ({ gated: false, reason: "", hits: [] }));
      }
    }
    if (beforeGate.gated || beforeVerificationGate.gated) {
      await page.screenshot({ path: screenshotPath, fullPage: true }).catch(() => {});
      fs.writeFileSync(snapshotPath, await page.content().catch(() => ""), "utf8");
      saveNetworkLog();
      console.log(JSON.stringify({
        status: "manual_intervention_required",
        reason: beforeVerificationGate.reason || beforeGate.reason,
        platform: request.platform,
        task_id: request.taskId,
        portal_url: request.portalUrl,
        screenshot_path: screenshotPath,
        page_snapshot_path: snapshotPath,
        network_log_path: networkPath,
        citations: await collectLinks(page, request.portalUrl),
        answer_text: "",
      }));
      return;
    }

    if (Array.isArray(request.turns) && request.turns.length) {
      if (request.freshConversation !== false) {
        await startFreshConversation(page, request.platform);
      }
      let beforeText = await page.locator("body").innerText({ timeout: 5000 }).catch(() => beforeGate.bodyText || "");
      const turnResults = [];
      let previousTurnCompleted = true;
      for (const turn of request.turns) {
        if (!previousTurnCompleted) {
          const artifacts = await capturePageArtifacts(page, networkEvents, outputDir, turn.taskId || request.taskId || "conversation_turn");
          turnResults.push({
            status: "skipped_due_to_previous_turn_failure",
            reason: "same_session_followup_requires_previous_turn_answer",
            platform: request.platform,
            task_id: turn.taskId || request.taskId,
            portal_url: request.portalUrl,
            turn_index: turn.turnIndex,
            turn_kind: turn.turnKind,
            answer_text: "",
            citations: await collectLinks(page, request.portalUrl),
            screenshot_path: artifacts.screenshotPath,
            page_snapshot_path: artifacts.snapshotPath,
            network_log_path: artifacts.networkPath,
            model_version: "web-ui-live",
          });
          continue;
        }
        const { result, afterText, shouldContinue } = await runPromptTurn(page, turn, beforeText, request, outputDir, networkEvents);
        turnResults.push(result);
        beforeText = afterText;
        previousTurnCompleted = shouldContinue;
        await page.waitForTimeout(Number(request.interTurnWaitMs || 1000));
      }
      const completedTurns = turnResults.filter((item) => item.status === "completed").length;
      console.log(JSON.stringify({
        status: completedTurns === turnResults.length ? "completed" : completedTurns ? "partial" : "manual_intervention_required",
        reason: completedTurns === turnResults.length ? "" : "one_or_more_turns_failed",
        platform: request.platform,
        task_id: request.taskId,
        portal_url: request.portalUrl,
        turn_results: turnResults,
        citations: turnResults.flatMap((item) => item.citations || []),
        answer_text: turnResults.map((item) => item.answer_text || "").join("\n\n").trim(),
        model_version: "web-ui-live",
      }));
      return;
    }

    const beforeText = beforeGate.bodyText || await page.locator("body").innerText({ timeout: 5000 }).catch(() => "");
    let input = await findChatInput(page, Number(request.inputWaitMs || 12000));
    if (!input) {
      const bodyText = await page.locator("body").innerText({ timeout: 3000 }).catch(() => "");
      const accountRestriction = detectAccountRestrictionFromText(bodyText);
      const verificationGate = await detectVerificationGate(page).catch(() => ({ gated: false, reason: "", hits: [] }));
      if (!accountRestriction.blocked && verificationGate.gated) {
        const waitResult = await markAndWaitForManualIntervention(
          page,
          request,
          verificationGate.reason,
          request.taskId,
          outputDir,
          networkEvents
        );
        if (waitResult.cleared) {
          input = await findChatInput(page, Number(request.inputWaitMs || 12000));
        }
      }
      if (!input) {
        await page.screenshot({ path: screenshotPath, fullPage: true }).catch(() => {});
        fs.writeFileSync(snapshotPath, await page.content().catch(() => ""), "utf8");
        console.log(JSON.stringify({
          status: accountRestriction.blocked ? "account_suspended" : "manual_intervention_required",
          reason: accountRestriction.reason || verificationGate.reason || "chat_input_not_found_or_login_required",
          platform: request.platform,
          task_id: request.taskId,
          portal_url: request.portalUrl,
          screenshot_path: screenshotPath,
          page_snapshot_path: snapshotPath,
          citations: await collectLinks(page, request.portalUrl),
          answer_text: "",
        }));
        return;
      }
    }

    try {
      await fillInput(input, request.queryText);
    } catch (error) {
      const gate = await detectLoginGate(page);
      const bodyText = await page.locator("body").innerText({ timeout: 3000 }).catch(() => "");
      const accountRestriction = detectAccountRestrictionFromText(bodyText);
      const verificationGate = await detectVerificationGate(page).catch(() => ({ gated: false, reason: "", hits: [] }));
      await page.screenshot({ path: screenshotPath, fullPage: true }).catch(() => {});
      fs.writeFileSync(snapshotPath, await page.content().catch(() => ""), "utf8");
      saveNetworkLog();
      if (accountRestriction.blocked) {
        console.log(JSON.stringify({
          status: "account_suspended",
          reason: accountRestriction.reason,
          platform: request.platform,
          task_id: request.taskId,
          portal_url: request.portalUrl,
          screenshot_path: screenshotPath,
          page_snapshot_path: snapshotPath,
          network_log_path: networkPath,
          citations: await collectLinks(page, request.portalUrl),
          answer_text: "",
        }));
        return;
      }
      let recoveredFromManualGate = false;
      if (gate.gated || verificationGate.gated) {
        const waitResult = await markAndWaitForManualIntervention(
          page,
          request,
          verificationGate.reason || gate.reason,
          request.taskId,
          outputDir,
          networkEvents
        );
        if (waitResult.cleared) {
          input = await findChatInput(page, Number(request.inputWaitMs || 12000));
          if (input) {
            await fillInput(input, request.queryText);
            recoveredFromManualGate = true;
          }
        }
        if (!recoveredFromManualGate) {
          console.log(JSON.stringify({
            status: "manual_intervention_required",
            reason: verificationGate.reason || gate.reason,
            platform: request.platform,
            task_id: request.taskId,
            portal_url: request.portalUrl,
            screenshot_path: screenshotPath,
            page_snapshot_path: snapshotPath,
            network_log_path: networkPath,
            citations: await collectLinks(page, request.portalUrl),
            answer_text: "",
          }));
          return;
        }
      }
      if (!recoveredFromManualGate) throw error;
    }
    const submitMode = await submitQuery(page, input, request.platform);
    let afterText = await waitForAnswerSettled(page, waitAfterSubmitMs);
    const accountRestriction = detectAccountRestrictionFromText(afterText);
    let verificationGate = await detectVerificationGate(page).catch(() => detectVerificationGateFromText(afterText));
    let afterGate = detectLoginGateFromText(afterText);
    if (!accountRestriction.blocked && (verificationGate.gated || afterGate.gated)) {
      const waitResult = await markAndWaitForManualIntervention(
        page,
        request,
        verificationGate.reason || `login_required_after_submit:${afterGate.hits.slice(0, 6).join(",")}`,
        request.taskId,
        outputDir,
        networkEvents
      );
      if (waitResult.cleared) {
        afterText = await waitForAnswerSettled(page, waitAfterSubmitMs);
        verificationGate = await detectVerificationGate(page).catch(() => detectVerificationGateFromText(afterText));
        afterGate = detectLoginGateFromText(afterText);
      }
    }
    await page.screenshot({ path: screenshotPath, fullPage: true }).catch(() => {});
    fs.writeFileSync(snapshotPath, await page.content().catch(() => ""), "utf8");
    saveNetworkLog();
    if (accountRestriction.blocked) {
      console.log(JSON.stringify({
        status: "account_suspended",
        reason: accountRestriction.reason,
        platform: request.platform,
        task_id: request.taskId,
        portal_url: request.portalUrl,
        input_selector: input.selector,
        submit_mode: submitMode,
        answer_text: "",
        full_page_text: cleanText(afterText).slice(0, 20000),
        citations: await collectLinks(page, request.portalUrl),
        screenshot_path: screenshotPath,
        page_snapshot_path: snapshotPath,
        network_log_path: networkPath,
        model_version: "web-ui-live",
      }));
      return;
    }
    if (verificationGate.gated) {
      console.log(JSON.stringify({
        status: "manual_intervention_required",
        reason: verificationGate.reason,
        platform: request.platform,
        task_id: request.taskId,
        portal_url: request.portalUrl,
        input_selector: input.selector,
        submit_mode: submitMode,
        answer_text: "",
        full_page_text: cleanText(afterText).slice(0, 20000),
        citations: await collectLinks(page, request.portalUrl),
        screenshot_path: screenshotPath,
        page_snapshot_path: snapshotPath,
        network_log_path: networkPath,
        model_version: "web-ui-live",
      }));
      return;
    }
    if (afterGate.gated) {
      console.log(JSON.stringify({
        status: "manual_intervention_required",
        reason: `login_required_after_submit:${afterGate.hits.slice(0, 6).join(",")}`,
        platform: request.platform,
        task_id: request.taskId,
        portal_url: request.portalUrl,
        input_selector: input.selector,
        submit_mode: submitMode,
        answer_text: "",
        citations: await collectLinks(page, request.portalUrl),
        screenshot_path: screenshotPath,
        page_snapshot_path: snapshotPath,
        network_log_path: networkPath,
        model_version: "web-ui-live",
      }));
      return;
    }
    const answerText = await extractAnswerText(page, request.platform, beforeText, afterText);
    const queryAnchor = compactText(request.queryText).slice(0, 12);
    const promptVisible = queryAnchor ? compactText(afterText).includes(queryAnchor) : true;
    const answerDetected = Boolean(answerText && (promptVisible || cleanText(answerText).length >= 40));
    console.log(JSON.stringify({
      status: answerDetected ? "completed" : "submitted_no_answer_detected",
      reason: answerDetected ? (promptVisible ? "" : "prompt_not_visible_but_answer_text_changed") : "page_text_did_not_change_enough",
      platform: request.platform,
      task_id: request.taskId,
      portal_url: request.portalUrl,
      input_selector: input.selector,
      submit_mode: submitMode,
      answer_text: answerText,
      full_page_text: cleanText(afterText).slice(0, 20000),
      citations: await collectLinks(page, request.portalUrl),
      screenshot_path: screenshotPath,
      page_snapshot_path: snapshotPath,
      network_log_path: networkPath,
      model_version: "web-ui-live",
    }));
  } catch (error) {
    saveNetworkLog();
    console.log(JSON.stringify({
      status: "browser_error",
      reason: String(error && error.stack ? error.stack : error),
      platform: request.platform,
      task_id: request.taskId,
      portal_url: request.portalUrl,
      answer_text: "",
      citations: [],
      screenshot_path: screenshotPath,
      page_snapshot_path: snapshotPath,
      network_log_path: networkPath,
    }));
  } finally {
    await closeContextWithTimeout(context, Number(request.closeTimeoutMs || 5000));
  }
}

main()
  .then(() => process.exit(0))
  .catch((error) => {
    console.log(JSON.stringify({
      status: "browser_error",
      reason: String(error && error.stack ? error.stack : error),
      platform: request.platform,
      task_id: request.taskId,
      portal_url: request.portalUrl,
      answer_text: "",
      citations: [],
    }));
    process.exit(0);
  });
