// Records the Zelt-Licht Live demo (game start and end) as a 1280x720 WebM with Playwright.
// Usage: node record-demo.js <output dir>   (prints the page timestamps used to align the Pi audio)
const { chromium } = require('playwright');

(async () => {
  const dir = process.argv[2];
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1280, height: 720 }, recordVideo: { dir, size: { width: 1280, height: 720 } } });
  const page = await context.newPage();
  page.on('dialog', d => d.accept('0:13'));
  const t0 = Date.now();                                  // video starts with the page
  await page.goto('http://192.168.2.208:8080/');
  await page.evaluate(() => {
    localStorage.zeltLog = '0'; document.getElementById('log').classList.add('hidden');
    window.__marks = {};
    new MutationObserver(() => { const t = document.getElementById('tbignum').textContent;
      if (t && !(t in window.__marks)) window.__marks[t] = Date.now(); })
      .observe(document.getElementById('tbignum'), { childList: true, characterData: true, subtree: true });
  });
  await page.locator('#tstate', { hasText: 'Bereit' }).waitFor({ timeout: 10000 });
  let err = null;
  try {
    await page.waitForTimeout(2500);
    await page.getByRole('button', { name: 'GO' }).click();
    await page.waitForTimeout(8000);
    const st = await page.locator('#tstate').innerText();
    if (!st.startsWith('Läuft')) throw new Error('Timer läuft nicht: ' + st);
    await page.getByRole('button', { name: 'Restzeit…' }).click();     // prompt answered with 0:13
    await page.waitForTimeout(13500);
    const big = await page.locator('#tbignum').innerText();
    if (big !== 'ZEIT!') throw new Error('Ende nicht angezeigt: ' + big);
    await page.waitForTimeout(8500);
  } catch (e) { err = e.message; }
  const marks = await page.evaluate(() => window.__marks);
  const video = await page.video().path();
  await context.close();
  await browser.close();
  console.log(JSON.stringify({ t0, marks, err, video }));
})();
