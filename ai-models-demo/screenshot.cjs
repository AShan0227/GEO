const path = require('path');
const playwrightPath = '/Users/sylvan/.npm/_npx/e41f203b7505f1fb/node_modules/playwright';
const { chromium } = require(playwrightPath);
(async () => {
  const demos = [
    ['demo-A-bloomberg.html', 'A-bloomberg.png'],
    ['demo-B-apple.html',     'B-apple.png'],
    ['demo-C-kurzgesagt.html','C-kurzgesagt.png'],
  ];
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1960 }, deviceScaleFactor: 1 });
  for (const [src, out] of demos) {
    const page = await ctx.newPage();
    const url = 'file://' + process.cwd() + '/demos/' + src;
    await page.goto(url, { waitUntil: 'networkidle' });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(800);
    const stage = page.locator('.stage').first();
    await stage.screenshot({ path: 'screenshots/' + out });
    console.log('OK', out);
    await page.close();
  }
  await browser.close();
})();
