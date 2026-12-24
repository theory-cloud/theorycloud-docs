'use strict';
/*
 * The browser journeys over the locally served build.
 *
 * These are the reader's own journeys: one cold entry to the homepage, the Framecheck
 * worksheet, the developer diagnostic and the Aspiring Ethos, each driven in a real
 * Chromium against the built site on loopback. Nothing here is a unit test of the
 * markup: a journey clicks the two actions a visitor is offered, walks the keyboard,
 * measures a 320 CSS px viewport, and compares the Ethos text the browser renders
 * against the vendored operator-authored bytes.
 *
 * Playwright is not a dependency of this repository, so it is never assumed: the
 * runner (`run_browser_journeys.py`) hands the module directory in through NODE_PATH,
 * and this script is CommonJS (`require`) because NODE_PATH is only read by `require`
 * and never by an ES import. A missing Playwright is a clear refusal (exit 3), never a
 * silent skip.
 *
 * Usage:
 *     node scripts/docs/browser_journeys.cjs --base-url URL --vendor FILE --fixture FILE
 *                                           --out results.json [--widths 1280,320]
 *                                           [--reduced-motion] [--headed]
 * Exit codes:
 *     0  every journey passed every assertion
 *     1  at least one assertion failed
 *     2  the arguments are not usable
 *     3  Playwright is not resolvable
 */

const fs = require('node:fs');

let chromium = null;
try {
  ({ chromium } = require('playwright'));
} catch (error) {
  process.stderr.write(
    'browser-journeys: REFUSED — playwright is not resolvable from this process; ' +
      'set NODE_PATH to a module directory that carries it (or pass --node-modules to ' +
      'run_browser_journeys.py). Nothing was started.\n' +
      `  ${error && error.message ? error.message : error}\n`
  );
  process.exit(3);
}

class Failure extends Error {
  constructor(name, detail) {
    super(`${name}: ${detail}`);
    this.assertion = name;
    this.detail = detail;
  }
}

class Checker {
  constructor(journey, surface) {
    this.journey = journey;
    this.surface = surface;
    this.assertions = [];
  }

  ok(name, condition, detail) {
    const shown = detail === undefined || detail === null ? '' : String(detail);
    const passed = Boolean(condition);
    this.assertions.push({ name, ok: passed, detail: shown });
    if (!passed) {
      throw new Failure(`${this.journey} @ ${this.surface}: ${name}`, shown);
    }
    return passed;
  }

  eq(name, actual, expected) {
    return this.ok(name, actual === expected, `expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
  }
}

const squash = (value) => String(value === undefined || value === null ? '' : value).replace(/\s+/g, ' ').trim();

function parseArgs(argv) {
  const options = {
    baseUrl: '',
    vendor: 'docs/ethos/THE_ASPIRING_ETHOS.md',
    fixture: 'tests/fixtures/developers/cost-fixture.csv',
    out: '',
    widths: [1280, 320],
    reducedMotion: false,
    headed: false,
  };
  const need = (index, flag) => {
    const value = argv[index + 1];
    if (value === undefined || value.startsWith('--')) {
      process.stderr.write(`browser-journeys: ${flag} needs a value\n`);
      process.exit(2);
    }
    return value;
  };
  for (let index = 0; index < argv.length; index += 1) {
    const flag = argv[index];
    if (flag === '--base-url') { options.baseUrl = need(index, flag); index += 1; }
    else if (flag === '--vendor') { options.vendor = need(index, flag); index += 1; }
    else if (flag === '--fixture') { options.fixture = need(index, flag); index += 1; }
    else if (flag === '--out') { options.out = need(index, flag); index += 1; }
    else if (flag === '--widths') {
      options.widths = need(index, flag).split(',').map((item) => Number.parseInt(item.trim(), 10));
      index += 1;
    } else if (flag === '--reduced-motion') { options.reducedMotion = true; }
    else if (flag === '--headed') { options.headed = true; }
    else {
      process.stderr.write(`browser-journeys: unknown argument ${flag}\n`);
      process.exit(2);
    }
  }
  if (!options.baseUrl) {
    process.stderr.write('browser-journeys: --base-url is required\n');
    process.exit(2);
  }
  if (!options.widths.length || options.widths.some((value) => !Number.isInteger(value) || value < 240)) {
    process.stderr.write('browser-journeys: --widths takes comma-separated pixel widths, 240 or wider\n');
    process.exit(2);
  }
  return options;
}

/* --- the shared reads ------------------------------------------------------------- */

async function textOf(page, selector) {
  return page.evaluate((sel) => {
    const node = document.querySelector(sel);
    return node ? node.textContent : null;
  }, selector);
}

async function pageText(page) {
  return page.evaluate(() => document.body.innerText);
}

/** No horizontal page overflow: the page reflows into the viewport it is given. */
async function assertNoHorizontalOverflow(check, page, label) {
  const metrics = await page.evaluate(() => ({
    innerWidth: window.innerWidth,
    documentScrollWidth: document.documentElement.scrollWidth,
    bodyScrollWidth: document.body.scrollWidth,
    scrollLeft: document.documentElement.scrollLeft,
  }));
  check.ok(
    `${label}: no horizontal page overflow`,
    metrics.documentScrollWidth <= metrics.innerWidth && metrics.bodyScrollWidth <= metrics.innerWidth,
    `innerWidth ${metrics.innerWidth}, document ${metrics.documentScrollWidth}, body ${metrics.bodyScrollWidth}`
  );
  return metrics;
}

/* --- J01: cold entry -------------------------------------------------------------- */

async function j01(check, page, context) {
  await page.goto(`${context.baseUrl}/`, { waitUntil: 'load' });

  const headings = await page.evaluate(() =>
    [...document.querySelectorAll('h1')].map((node) => node.textContent.replace(/\s+/g, ' ').trim())
  );
  check.ok('one first-level heading on the homepage', headings.length === 1, `found ${headings.length}`);
  check.eq('the headline is the offer', headings[0], 'Build more than software');

  const lede = squash(await textOf(page, 'p.lede'));
  check.ok('the lede names the agents and the staying power',
    lede.includes('specialized AI agents') && lede.includes('keep your team capable'), lede.slice(0, 200));

  const actions = await page.evaluate(() => {
    const nav = document.querySelector('nav.actions');
    if (!nav) return null;
    return [...nav.querySelectorAll('a')].map((link) => ({
      text: link.textContent.replace(/\s+/g, ' ').trim(),
      href: link.getAttribute('href'),
      className: link.className,
    }));
  });
  check.ok('a ways-to-start action group is present', Boolean(actions), 'nav.actions missing');
  check.eq('the primary action offers the example', `${actions[0].text} -> ${actions[0].href}`,
    'Try an example -> /worksheet/');
  check.eq('the second action offers the developer route', `${actions[1].text} -> ${actions[1].href}`,
    'I have an existing app -> /developers/');

  const ordering = await page.evaluate(() => {
    const nav = document.querySelector('nav.actions');
    const later = ['#approach', '#what-this-is', '#limits'].map((sel) => document.querySelector(sel));
    return {
      present: later.every(Boolean),
      before: later.map((node) => Boolean(nav.compareDocumentPosition(node) & Node.DOCUMENT_POSITION_FOLLOWING)),
    };
  });
  check.ok('the actions sit before the philosophy and the limits',
    ordering.present && ordering.before.every(Boolean),
    `present ${ordering.present}, before ${JSON.stringify(ordering.before)}`);

  const offered = await page.evaluate(() => {
    const claim = document.querySelector('#what-this-is [data-claim="home-offer"]');
    const labels = claim ? [...claim.querySelectorAll('[data-label]')].map((b) => b.getAttribute('data-label')) : [];
    const evidence = claim ? [...claim.querySelectorAll('[data-evidence]')].map((b) => b.getAttribute('data-evidence')) : [];
    const account = document.querySelector('[data-claim="home-account-path"]');
    const limits = document.querySelector('#limits [data-claim="home-trust-limits"]');
    return {
      offerText: claim ? claim.textContent.replace(/\s+/g, ' ').trim() : '',
      labels,
      evidence,
      accountText: account ? account.textContent.replace(/\s+/g, ' ').trim() : '',
      limitsText: limits ? limits.textContent.replace(/\s+/g, ' ').trim() : '',
    };
  });
  check.ok('the offer claim carries a maturity label and an evidence class',
    offered.labels.length === 1 && offered.evidence.length === 1 &&
      Boolean(offered.labels[0]) && Boolean(offered.evidence[0]),
    `labels ${JSON.stringify(offered.labels)}, evidence ${JSON.stringify(offered.evidence)}`);
  check.ok('the offer claim says what this preview offers',
    offered.offerText.includes('This preview offers two things'), offered.offerText.slice(0, 160));
  check.ok('the page states that sign-up is not offered in this preview',
    offered.accountText.includes('Sign-up is not offered in this preview'), offered.accountText.slice(0, 160));
  check.ok('the limits claim is present', offered.limitsText.length > 0, '');

  const body = squash(await pageText(page));
  check.ok('the page says a visitor needs no account, upload or repository connection',
    body.includes('Explore this preview without an account, upload or connection to your repository.'),
    body.slice(0, 200));
  check.ok('the page says nothing of ours runs behind it',
    body.includes('nothing of ours runs behind them'), '');

  const controls = await page.evaluate(() => ({
    forms: document.forms.length,
    inputs: document.querySelectorAll('input').length,
    buttons: document.querySelectorAll('button').length,
    textareas: document.querySelectorAll('textarea').length,
    scripts: document.querySelectorAll('script').length,
  }));
  check.ok('the homepage asks for nothing: no form, no input, no button, no script',
    controls.forms === 0 && controls.inputs === 0 && controls.buttons === 0 &&
      controls.textareas === 0 && controls.scripts === 0,
    JSON.stringify(controls));

  await assertNoHorizontalOverflow(check, page, 'J01 homepage');

  await page.click('nav.actions a.action-primary');
  await page.waitForLoadState('load');
  check.eq('the primary action lands on the worksheet', new URL(page.url()).pathname, '/worksheet/');

  await page.goBack({ waitUntil: 'load' });
  await page.click('nav.actions a.action-secondary');
  await page.waitForLoadState('load');
  check.eq('the second action lands on the developer diagnostic', new URL(page.url()).pathname, '/developers/');
  const developerHeading = squash(await textOf(page, 'h1'));
  check.eq('the developer page carries its own heading', developerHeading, 'I have an existing app');
}

/* --- J02: the worksheet ------------------------------------------------------------ */

async function j02(check, page, context) {
  await page.goto(`${context.baseUrl}/worksheet/`, { waitUntil: 'load' });

  const tables = await page.evaluate(() =>
    [...document.querySelectorAll('table')].map((table) => ({
      case: table.getAttribute('data-case'),
      header: [...table.querySelectorAll('thead th')].map((th) => th.textContent.replace(/\s+/g, ' ').trim()),
      cells: [...table.querySelectorAll('td')].map((td) => ({
        text: td.textContent.replace(/\s+/g, ' ').trim(),
        column: td.cellIndex,
        row: td.closest('tr') ? td.closest('tr').querySelector('th[scope="row"]').textContent.trim() : '',
      })),
    }))
  );
  const comparison = tables.filter(
    (table) => table.header.length === 3 && table.header[0] === 'Metric' &&
      table.header[1] === 'Run A' && table.header[2] === 'Run B'
  );
  check.eq('three Metric | Run A | Run B tables', comparison.length, 3);
  check.eq('the three cases are the sample, the zero and the missing score',
    comparison.map((table) => table.case).join(','), 'sample,zero,missing');

  const sample = comparison.find((table) => table.case === 'sample');
  const zero = comparison.find((table) => table.case === 'zero');
  const missing = comparison.find((table) => table.case === 'missing');

  const sampleCost = sample.cells.filter((cell) => cell.row === 'Cost per usable clip').map((cell) => cell.text);
  check.eq('the sample cost row reads $1.33 against $1.60', sampleCost.join(' | '), '$1.33 | $1.60');

  const zeroCost = zero.cells.filter((cell) => cell.row === 'Cost per usable clip').map((cell) => cell.text);
  check.eq('a run with no qualifying clip shows no usable clips, never a zero price',
    zeroCost.join(' | '), 'no usable clips | $1.60');
  const zeroPrices = zero.cells.map((cell) => cell.text).filter((text) => /^\$0(\.0+)?$/.test(text));
  check.eq('no cell in the zero case is a zero price', zeroPrices.join(','), '');

  const missingCost = missing.cells.filter((cell) => cell.row === 'Cost per usable clip').map((cell) => cell.text);
  check.eq('a missing score withholds that run\'s price', missingCost.join(' | '), 'withheld | $1.60');

  const winners = await page.evaluate(() =>
    ['worksheet-sample-result', 'worksheet-zero-result', 'worksheet-missing-result'].map((name) => {
      const claim = document.querySelector(`[data-claim="${name}"]`);
      return claim ? claim.getAttribute('data-winner') : 'missing';
    })
  );
  check.eq('the sample has a winner and the two withheld cases have none',
    winners.join(','), 'A,withheld,withheld');

  const zeroClaim = squash(await textOf(page, '[data-claim="worksheet-zero-result"]'));
  check.ok('the zero case says there is no price for that run',
    zeroClaim.includes('shows no price for it'), zeroClaim.slice(0, 160));
  const missingClaim = squash(await textOf(page, '[data-claim="worksheet-missing-result"]'));
  check.ok('the missing-score case says the comparison is withheld',
    missingClaim.includes('withheld'), missingClaim.slice(0, 160));

  const arithmetic = squash(await textOf(page, '#check pre'));
  check.ok('the check panel works out the tie at five of ten and the cheaper run at six',
    arithmetic.includes('five of them = $120 / 75 = $1.60, so the runs tie') &&
      arithmetic.includes('six or more = $120 / 76 = $1.58, so A is cheaper'),
    arithmetic.slice(-240));

  // Keyboard: the skip link takes focus first and shows it, and arrow keys never drag
  // the page sideways into hidden values.
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.keyboard.press('Tab');
  const focus = await page.evaluate(() => {
    const active = document.activeElement;
    if (!active) return null;
    const style = window.getComputedStyle(active);
    return {
      className: active.className,
      text: active.textContent.replace(/\s+/g, ' ').trim(),
      outlineStyle: style.outlineStyle,
      outlineWidth: style.outlineWidth,
      left: Math.round(active.getBoundingClientRect().left),
    };
  });
  check.ok('the first tab stop is the skip link', Boolean(focus) && String(focus.className).includes('skip-link'),
    JSON.stringify(focus));
  check.ok('the focused control is visible on screen and wears a focus ring',
    focus.left >= 0 && focus.outlineStyle !== 'none' && Number.parseFloat(focus.outlineWidth) > 0,
    JSON.stringify(focus));

  for (let press = 0; press < 5; press += 1) {
    await page.keyboard.press('ArrowRight');
  }
  const afterArrows = await assertNoHorizontalOverflow(check, page, 'J02 worksheet after ArrowRight');
  check.eq('arrow keys do not scroll the page sideways', afterArrows.scrollLeft, 0);

  // Every value cell of every comparison table is readable where it is painted: nothing
  // is laid over it, and no cell is pushed past the edge of the viewport.
  const obscured = await page.evaluate(() => {
    const problems = [];
    let checked = 0;
    for (const wrap of document.querySelectorAll('.table-wrap.compare-metrics')) {
      for (const cell of wrap.querySelectorAll('td')) {
        checked += 1;
        cell.scrollIntoView({ block: 'center', inline: 'center' });
        const rect = cell.getBoundingClientRect();
        const x = Math.round(rect.left + rect.width / 2);
        const y = Math.round(rect.top + rect.height / 2);
        const hit = document.elementFromPoint(x, y);
        const belongs = hit === cell || cell.contains(hit) || (hit && hit.contains(cell));
        if (!belongs) {
          problems.push(`covered: ${cell.textContent.trim()} hit ${hit ? hit.tagName + '.' + hit.className : 'nothing'}`);
        }
        if (rect.left < -1 || rect.right > window.innerWidth + 1) {
          problems.push(`outside the viewport: ${cell.textContent.trim()} at ${Math.round(rect.left)}..${Math.round(rect.right)}`);
        }
      }
    }
    return { problems, checked };
  });
  check.eq('every comparison value cell was measured, not a sample of them', obscured.checked, 30);
  check.eq('no comparison value is obscured or pushed off the viewport', obscured.problems.join('; '), '');

  await assertNoHorizontalOverflow(check, page, 'J02 worksheet');
}

/* --- J03: the developer diagnostic ------------------------------------------------- */

async function j03(check, page, context) {
  await page.goto(`${context.baseUrl}/developers/`, { waitUntil: 'load' });

  const heading = squash(await textOf(page, 'h1'));
  check.eq('the developer page heading', heading, 'I have an existing app');

  const fixture = await page.evaluate(() => {
    const box = document.querySelector('#fixture-csv');
    if (!box) return null;
    return {
      value: box.value,
      readOnly: box.readOnly,
      tag: box.tagName.toLowerCase(),
    };
  });
  check.ok('the fixture box is there and is read-only copyable text',
    Boolean(fixture) && fixture.readOnly === true && fixture.tag === 'textarea',
    JSON.stringify(fixture));
  const expected = context.fixtureText.replace(/\r\n/g, '\n').replace(/\n$/, '');
  check.eq('the page\'s fixture is the committed fixture', fixture.value.replace(/\r\n/g, '\n'), expected);

  const controls = await page.evaluate(() => ({
    forms: document.forms.length,
    fileInputs: document.querySelectorAll('input[type="file"]').length,
    inputs: document.querySelectorAll('input').length,
    buttons: document.querySelectorAll('button').length,
    scripts: document.querySelectorAll('script').length,
    iframes: document.querySelectorAll('iframe').length,
  }));
  check.ok('the page holds no form, no file input, no upload and no script',
    controls.forms === 0 && controls.fileInputs === 0 && controls.inputs === 0 &&
      controls.buttons === 0 && controls.scripts === 0 && controls.iframes === 0,
    JSON.stringify(controls));

  const rankings = await page.evaluate(() =>
    [...document.querySelectorAll('table[data-metric]')].map((table) => ({
      metric: table.getAttribute('data-metric'),
      rows: [...table.querySelectorAll('tbody tr')].map((row) =>
        [...row.querySelectorAll('th, td')].map((cell) => cell.textContent.replace(/\s+/g, ' ').trim()).join(' | ')
      ),
    }))
  );
  check.eq('two rankings come from the one fixture', rankings.map((table) => table.metric).join(','),
    'per-generated,per-accepted');
  check.eq('per generated clip: B is cheaper', rankings[0].rows.join(' / '), 'A | 120 | 100 | $1.20 / B | 120 | 150 | $0.80');
  check.eq('per accepted clip: A is cheaper', rankings[1].rows.join(' / '), 'A | 120 | 90 | $1.33 / B | 120 | 75 | $1.60');

  const winners = await page.evaluate(() =>
    ['developers-per-generated', 'developers-per-accepted'].map((name) => {
      const claim = document.querySelector(`[data-claim="${name}"]`);
      return claim ? claim.getAttribute('data-winner') : 'missing';
    })
  );
  check.eq('the two metrics name two different winners', winners.join(','), 'B,A');

  await assertNoHorizontalOverflow(check, page, 'J03 developer diagnostic');
}

/* --- J04: the Ethos ---------------------------------------------------------------- */

async function j04(check, page, context) {
  await page.goto(`${context.baseUrl}/ethos/`, { waitUntil: 'load' });

  const headings = await page.evaluate(() =>
    [...document.querySelectorAll('h1')].map((node) => node.textContent.replace(/\s+/g, ' ').trim())
  );
  check.ok('one first-level heading on the Ethos page', headings.length === 1, `found ${headings.length}`);
  check.eq('the Ethos page is headed by its own title', headings[0], 'The Aspiring Ethos');

  const canonical = await page.evaluate(() => {
    const region = document.querySelector('pre#ethos-canonical');
    return region ? { present: true, text: region.textContent } : { present: false, text: '' };
  });
  check.ok('the canonical region is on the page', canonical.present, 'no pre#ethos-canonical');
  const vendor = context.vendorText.replace(/\r\n/g, '\n');
  const rendered = canonical.text.replace(/\r\n/g, '\n');
  check.ok('the rendered canonical text is the vendored operator-authored text, byte for byte',
    rendered === vendor,
    `rendered ${rendered.length} characters, vendored ${vendor.length}`);

  const download = await page.evaluate(() => {
    const link = document.querySelector('#canonical a');
    return link ? link.getAttribute('href') : '';
  });
  check.eq('the original file is offered as authored', download, '/ethos/THE_ASPIRING_ETHOS.md');

  const disclosure = page.locator('#canonical details');
  await disclosure.evaluate((node) => node.scrollIntoView({ block: 'center' }));
  check.eq('the disclosure starts closed', await disclosure.evaluate((node) => node.open), false);

  for (const key of ['Enter', 'Space']) {
    await page.evaluate(() => document.querySelector('#canonical details summary').focus());
    await page.keyboard.press(key);
    const opened = await page.evaluate(() => ({
      open: document.querySelector('#canonical details').open,
      focused: document.activeElement === document.querySelector('#canonical details summary'),
    }));
    check.ok(`${key} opens the disclosure and focus stays on its summary`,
      opened.open === true && opened.focused === true, JSON.stringify(opened));
    await page.keyboard.press(key);
    const closed = await page.evaluate(() => ({
      open: document.querySelector('#canonical details').open,
      focused: document.activeElement === document.querySelector('#canonical details summary'),
    }));
    check.ok(`${key} closes the disclosure again and focus stays on its summary`,
      closed.open === false && closed.focused === true, JSON.stringify(closed));
  }

  await assertNoHorizontalOverflow(check, page, 'J04 ethos');
}

/* --- J05: reduced motion ----------------------------------------------------------- */

async function j05(check, page, context) {
  for (const path of ['/', '/worksheet/', '/ethos/']) {
    await page.goto(`${context.baseUrl}${path}`, { waitUntil: 'load' });
    const motion = await page.evaluate(() => {
      const nodes = [document.querySelector('.skip-link'), document.querySelector('a'), document.querySelector('summary')]
        .filter(Boolean);
      return nodes.map((node) => {
        const style = window.getComputedStyle(node);
        return { duration: style.transitionDuration, animation: style.animationDuration };
      });
    });
    const still = motion.every((item) => item.duration === '0s' && item.animation === '0s');
    check.ok(`reduced motion is honoured on ${path}`, still, JSON.stringify(motion));
    await assertNoHorizontalOverflow(check, page, `J05 ${path} with reduced motion`);
  }
}

const JOURNEYS = [
  { id: 'J01', title: 'cold entry to the homepage', run: j01 },
  { id: 'J02', title: 'the Framecheck worksheet', run: j02 },
  { id: 'J03', title: 'the developer diagnostic', run: j03 },
  { id: 'J04', title: 'the Aspiring Ethos', run: j04 },
  { id: 'J05', title: 'reduced motion over the served pages', run: j05, reducedMotionOnly: true },
];

async function main() {
  const options = parseArgs(process.argv.slice(2));
  const context = {
    baseUrl: options.baseUrl.replace(/\/$/, ''),
    vendorText: fs.readFileSync(options.vendor, 'utf8'),
    fixtureText: fs.readFileSync(options.fixture, 'utf8'),
  };

  const surfaces = options.widths.map((width) => ({ label: `${width}px`, width, height: width <= 480 ? 800 : 900, reducedMotion: 'no-preference' }));
  if (options.reducedMotion) {
    surfaces.push({ label: `${options.widths[0]}px reduced-motion`, width: options.widths[0], height: 900, reducedMotion: 'reduce' });
  }

  const browser = await chromium.launch({ headless: !options.headed });
  const results = [];
  let assertionCount = 0;
  let failureCount = 0;

  try {
    for (const surface of surfaces) {
      const browserContext = await browser.newContext({
        viewport: { width: surface.width, height: surface.height },
        reducedMotion: surface.reducedMotion,
        // A lane serves over TLS with a certificate that lane's own CA signed. Chromium
        // keeps its own trust store, so the journey context takes that pair on trust
        // while the runner checks the same address against the CA file itself, which is
        // the check a lane harness takes of a member's address.
        ignoreHTTPSErrors: context.baseUrl.startsWith('https://'),
      });
      const page = await browserContext.newPage();
      for (const journey of JOURNEYS) {
        if (journey.reducedMotionOnly && surface.reducedMotion !== 'reduce') continue;
        const check = new Checker(journey.id, surface.label);
        let error = '';
        try {
          await journey.run(check, page, context);
        } catch (failure) {
          error = failure instanceof Failure ? failure.message : `${journey.id} @ ${surface.label}: ${failure && failure.stack ? failure.stack : failure}`;
        }
        const failed = check.assertions.filter((item) => !item.ok);
        assertionCount += check.assertions.length;
        failureCount += failed.length + (error && failed.length === 0 ? 1 : 0);
        const ok = failed.length === 0 && !error;
        results.push({
          journey: journey.id,
          title: journey.title,
          surface: surface.label,
          width: surface.width,
          reducedMotion: surface.reducedMotion,
          ok,
          assertions: check.assertions,
          error,
        });
        const line = `${ok ? 'PASS' : 'FAIL'} ${journey.id} ${journey.title} @ ${surface.label}: ` +
          `${check.assertions.filter((item) => item.ok).length}/${check.assertions.length} assertions`;
        process.stdout.write(`${line}${ok ? '' : ` — ${error}`}\n`);
      }
      await browserContext.close();
    }
  } finally {
    await browser.close();
  }

  const journeysRun = results.length;
  const journeysFailed = results.filter((item) => !item.ok).length;
  const summary = {
    baseUrl: context.baseUrl,
    widths: options.widths,
    reducedMotion: options.reducedMotion,
    journeysRun,
    journeysFailed,
    assertions: assertionCount,
    assertionsFailed: failureCount,
    ok: journeysFailed === 0,
    results,
  };
  if (options.out) {
    fs.writeFileSync(options.out, `${JSON.stringify(summary, null, 2)}\n`, 'utf8');
  }
  process.stdout.write(
    `browser-journeys: ${summary.ok ? 'PASS' : 'FAIL'} — ${journeysRun} journeys, ` +
      `${assertionCount} assertions, ${failureCount} failed\n`
  );
  process.exit(summary.ok ? 0 : 1);
}

main().catch((error) => {
  process.stderr.write(`browser-journeys: the run did not finish: ${error && error.stack ? error.stack : error}\n`);
  process.exit(1);
});
