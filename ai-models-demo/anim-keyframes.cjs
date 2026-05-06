const { chromium } = require('/Users/sylvan/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
(async () => {
  const moments = [1.0, 4.0, 7.0, 9.5];  // meta / hero / logos / bottom CTA
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  const url = 'file://' + process.cwd() + '/demos/anim-B-apple.html';
  await page.goto(url, { waitUntil: 'load' });
  // 等动画启动信号
  await page.waitForFunction(() => window.__ready === true, { timeout: 8000 });
  await page.evaluate(() => document.fonts.ready);

  for (const t of moments) {
    // 暂停式 seek：直接调 __seek 注入时间
    await page.evaluate((target) => { window.__seek(target); }, t);
    // 等 React 渲染 + raf
    await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
    await page.waitForTimeout(120);
    const out = `screenshots/anim-t${t.toFixed(1).replace('.','_')}.png`;
    await page.screenshot({ path: out, fullPage: false });
    console.log('OK t=' + t.toFixed(1) + 's -> ' + out);
  }
  await browser.close();
})();
