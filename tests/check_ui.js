const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  let bad = 0;
  for (const [lg, file, away, home] of [
      ['CFB', '/mnt/user-data/outputs/cfb2026_engine.html', 'Miami (OH)', 'Western Michigan'],
      ['NFL', '/mnt/user-data/outputs/nfl2026_season_engine.html', 'NYJ', 'BUF']]) {
    const pg = await b.newPage(); const errs = [];
    pg.on('pageerror', e => errs.push(String(e)));
    pg.on('console', m => { if (m.type() === 'error') errs.push('console: ' + m.text()); });
    await pg.goto('file://' + file); await pg.waitForTimeout(2500);
    const has = await pg.locator('#dHome').count();
    console.log(`\n=== ${lg} ===\n  panel present: ${has > 0}`);
    console.log(`  week stamp: "${await pg.locator('#dwk').textContent()}"`);
    const opts = await pg.locator('#dTeams option').count();
    console.log(`  team datalist populated: ${opts} entries`);
    await pg.fill('#dHome', home); await pg.fill('#dAway', away); await pg.waitForTimeout(400);
    const pH = await pg.locator('#dpH').textContent(); const src = await pg.locator('#dsrc').textContent();
    console.log(`  ${away} at ${home}: P(home) ${pH}\n  provenance: ${src.slice(0,140)}`);
    await pg.fill('#dHome', 'Nonexistent Tech'); await pg.waitForTimeout(400);
    const refuseP = await pg.locator('#dpH').textContent(); const refuseM = await pg.locator('#dsrc').textContent();
    const refuses = refuseP.trim() === '—' && (/cannot price/.test(refuseM) || /REFUSED/.test(refuseM));
    console.log(`  refuses instead of printing a number: ${refuses}`);
    await pg.fill('#dHome', home); await pg.waitForTimeout(300);
    const homeP = await pg.locator('#dpH').textContent();
    await pg.selectOption('#dNeu', '1'); await pg.waitForTimeout(300);
    const neuP = await pg.locator('#dpH').textContent();
    console.log(`  neutral toggle changes the read: ${homeP} -> ${neuP}  ${homeP !== neuP}`);
    if (errs.length) { bad++; console.log(`  JS ERRORS: ${errs.slice(0,4).join(' | ')}`); } else console.log('  no JS errors');
    const refusing = /REFUSED/.test(refuseM);
    if (!(has > 0) || !refuses || opts < 10) bad++;
    if (!refusing && homeP === neuP) bad++;
    await pg.close();
  }
  await b.close();
  console.log(bad === 0 ? '\nUI CHECKS PASSED' : `\n${bad} UI PROBLEM(S)`);
  process.exit(bad === 0 ? 0 : 1);
})();
