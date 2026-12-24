---
layout: default
title: "I have an existing app"
description: "Reproduce both cost rankings from a synthetic CSV fixture in your own tool, and read what to check before changing any code."
---

<section class="prose" aria-labelledby="diagnostic-heading">
  <p class="eyebrow">Diagnostic guide · no repository connection</p>
  <h1 id="diagnostic-heading">I have an existing app</h1>

  <p class="lede">Why does our dashboard prefer B? Reproduce the ranking locally with two sample
  rows, and leave your stack and hosting where they are.</p>

  <p class="claim" data-claim="developers-boundary">
    <span class="badge" data-label="lab-only" data-label-date="2026-12-21">Lab only · 2026-12-21</span>
    <span class="badge" data-evidence="local">Checked locally</span>
    This page asks for nothing: no intake form, no account to create in this preview, no upload
    and no connection to your repository. Everything it needs is a CSV of two rows you can type
    or paste, and a tool you already have. The fixture is synthetic, and the numbers below are
    re-computed from this page's own figures by a check that runs before the page ships.
  </p>
</section>

<section class="panel" id="fixture" aria-labelledby="fixture-heading">
  <p class="eyebrow">01 / Test fixture · synthetic</p>
  <h2 id="fixture-heading">Two rows, four columns</h2>

  <p>Copy the fixture into your own tool — a spreadsheet, a notebook or a script. Both runs spent
  the same money; one produced more clips and fewer that were accepted.</p>

  <p><label for="fixture-csv">Synthetic CSV fixture — ready to copy</label></p>
  <textarea id="fixture-csv" rows="4" readonly>run,usd,generated,accepted
A,120,100,90
B,120,150,75</textarea>

  <p class="hint">Read-only text on a static page: select it, then press ⌘C or Ctrl+C, or use
  Copy on your device. The page sends nothing anywhere. Compare the cost column in your report
  with the expected amounts below. No real usage records are needed.</p>
</section>

<section class="panel" id="expected" aria-labelledby="expected-heading">
  <p class="eyebrow">02 / Expected results</p>
  <h2 id="expected-heading">Two metrics, two different winners</h2>

  <p>Both rankings below come from the same two rows. Divide spend by the clip count the metric
  names, and round only the result.</p>

  <h3>Per generated clip</h3>
  <div class="table-wrap">
    <table data-metric="per-generated">
      <caption>Cost per generated clip · spend divided by every clip produced</caption>
      <thead>
        <tr>
          <th scope="col">Run</th>
          <th scope="col">Spend (USD)</th>
          <th scope="col">Clips</th>
          <th scope="col">Cost per clip</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">A</th>
          <td>120</td>
          <td>100</td>
          <td>$1.20</td>
        </tr>
        <tr>
          <th scope="row">B</th>
          <td>120</td>
          <td>150</td>
          <td>$0.80</td>
        </tr>
      </tbody>
    </table>
  </div>

  <p class="claim" data-claim="developers-per-generated" data-winner="B">
    <span class="badge" data-label="lab-only" data-label-date="2026-12-21">Lab only · 2026-12-21</span>
    <span class="badge" data-evidence="local">Checked locally</span>
    Per generated clip, <strong>B wins at $0.80</strong> against $1.20 for A.
  </p>

  <h3>Per accepted clip</h3>
  <div class="table-wrap">
    <table data-metric="per-accepted">
      <caption>Cost per accepted clip · spend divided by the clips that were accepted</caption>
      <thead>
        <tr>
          <th scope="col">Run</th>
          <th scope="col">Spend (USD)</th>
          <th scope="col">Clips</th>
          <th scope="col">Cost per clip</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">A</th>
          <td>120</td>
          <td>90</td>
          <td>$1.33</td>
        </tr>
        <tr>
          <th scope="row">B</th>
          <td>120</td>
          <td>75</td>
          <td>$1.60</td>
        </tr>
      </tbody>
    </table>
  </div>

  <p class="claim" data-claim="developers-per-accepted" data-winner="A">
    <span class="badge" data-label="lab-only" data-label-date="2026-12-21">Lab only · 2026-12-21</span>
    <span class="badge" data-evidence="local">Checked locally</span>
    Per accepted clip, <strong>A wins at $1.33</strong> against $1.60 for B.
  </p>

  <p class="muted">Both numbers are correct. They answer different questions. A report that
  matches one of these results <strong>suggests</strong> which metric it counts; it does not
  establish it. Only the metric's own definition confirms that, so check the definition before
  you rely on the number.</p>
</section>

<section class="panel" id="before-code" aria-labelledby="before-heading">
  <p class="eyebrow">03 / Before changing the code</p>
  <h2 id="before-heading">Check what the report promises to count</h2>

  <p>If your dashboard prefers B and this fixture says A, the first thing to check is the
  denominator, not the code:</p>

  <ol>
    <li>Read the metric's own definition in your report: is the denominator every clip produced,
    or only the clips that were accepted?</li>
    <li>Reproduce both numbers above in your tool. If the amounts match, that suggests the
    metric; check the report's metric definition before changing any code.</li>
    <li>Check what happens in your report when a clip has no score, or none are accepted. A
    different ranking may reflect a different metric, not a defect.</li>
  </ol>

  <p class="muted">A missing score is not a failed clip, and zero accepted clips has no unit
  price. The <a href="/worksheet/">Framecheck worksheet</a> works both cases through with the
  same rule.</p>
</section>

<section class="panel" id="next" aria-labelledby="next-heading">
  <p class="eyebrow">04 / What is not offered here</p>
  <h2 id="next-heading">Workspace access is optional, and this page does not offer it</h2>

  <p class="claim" data-claim="developers-workspace-access">
    <span class="badge" data-label="unavailable" data-label-date="2026-12-21">Unavailable · 2026-12-21</span>
    <span class="badge" data-evidence="discovery">Read, not tested here</span>
    The next step after this diagnostic would be an optional workspace connection, so that a
    specialist could look at your workflow with you. <strong>Workspace connection is not offered
    in this preview.</strong> Signing in is not offered in this preview either, so this page
    carries no link, no form and no address for it, and no support path is published. Owner of
    that step: the people who run Theory Cloud.
  </p>

  <p class="claim" data-claim="developers-does-not-prove">
    <span class="badge" data-label="lab-only" data-label-date="2026-12-21">Lab only · 2026-12-21</span>
    <span class="badge" data-evidence="local">Checked locally</span>
    What this diagnostic does not prove: the fixture is synthetic, so it says nothing about your
    workloads, your costs or any model's quality; it does not check your report against live data;
    and matching these two numbers does not establish that your report is correct in any other
    respect.
  </p>

  <p class="muted">Back to the <a href="/">homepage</a>, or start with the worked example on the
  <a href="/worksheet/">Framecheck worksheet</a>.</p>
</section>
