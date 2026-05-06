import { chromium } from 'playwright';
const demos = [
  ['demo-A-bloomberg.html', 'A-bloomberg.png'],
  ['demo-B-apple.html',     'B-apple.png'],
  ['demo-C-kurzgesagt.html','C-kurzgesagt.png'],
];
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
for (const [src, out] of demos) {
  const page = await ctx.newPage();
  const url = 'file://' + process.cwd() + '/demos/' + src;
  await page.goto(url, { waitUntil: 'networkidle' });
  // 等 webfont 加载完
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(500);
  // 截 .stage 元素本身（避开 20px margin）
  const stage = await page.locator('.stage').first();
  await stage.screenshot({ path: 'screenshots/' + out });
  console.log('OK', out);
  await page.close();
}
await browser.close();
