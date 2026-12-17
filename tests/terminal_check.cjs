// Проверка локальной страницы. Требуется Playwright с Firefox.
const assert = require("node:assert/strict");
const { firefox } = require("playwright");
const { pathToFileURL } = require("node:url");
const path = require("node:path");

(async () => {
  const browser = await firefox.launch({headless: true, timeout: 20000});
  try {
    for (const width of [1366, 375]) {
      const page = await browser.newPage({viewport: {width, height: 800}});
      const errors = [];
      page.on("pageerror", e => errors.push(e.message));
      await page.goto(pathToFileURL(path.resolve(__dirname, "../site/index.html")).href);
      const records = async () => Number((await page.textContent("#records")).replace(/\D/g, ""));
      const expected = await page.evaluate(() => snapshots.map(s => ({
        total: s.files.reduce((sum, f) => sum + f.records, 0),
        crypto: s.files.find(r => r.name === "crypto.jsonl").records,
        matches: s.files.filter(f => f.matched).length
      })));
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
      assert.equal(await page.locator("#snapshot option").count(), 2);
      assert.equal(await records(), expected[0].total);
      assert.equal(await page.textContent("#hashes"), "5 / 5");
      assert.match(await page.textContent("#lead"), /не подтверждена/);
      await page.selectOption("#asset", "crypto.jsonl");
      assert.equal(await records(), expected[0].crypto);
      await page.selectOption("#snapshot", "archive");
      assert.equal(await records(), expected[1].crypto);
      assert.match(await page.textContent("#warning"), /WBTC/);
      await page.click("#reset");
      assert.equal(await records(), expected[1].total);
      assert.equal(await page.textContent("#hashes"), "0 / 5");
      await page.click("#lang");
      assert.equal(await page.locator("html").getAttribute("lang"), "en");
      assert.match(await page.textContent("#warning"), /conflict/);
      await page.selectOption("#snapshot", {index: 0});
      assert.match(await page.textContent("#lead"), /External publication/);
      assert.equal(await page.locator("#rows tr").count(), 5);
      assert.equal(await records(), expected[0].total);
      await page.click("#theme");
      assert.equal(await page.locator("html").getAttribute("data-theme"), "light");
      assert.deepEqual(errors, []);
      console.log("OK", width, expected);
      await page.close();
    }
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode=1;});
