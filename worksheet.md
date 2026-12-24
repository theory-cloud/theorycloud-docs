---
layout: default
title: "Framecheck worksheet"
description: "Compare two invented video runs by cost per usable clip, with the arithmetic written out and a plain-text take-away you can keep."
---

<section class="prose" aria-labelledby="worksheet-heading">
  <p class="eyebrow">Framecheck · invented data</p>
  <h1 id="worksheet-heading">Framecheck worksheet</h1>

  <p class="lede">Two runs cost the same. One produces more clips. Decide what counts as usable
  before you compare the cost — then check the arithmetic yourself.</p>

  <p class="claim" data-claim="worksheet-boundary">
    <span class="badge" data-label="lab-only" data-label-date="2026-12-21">Lab only · 2026-12-21</span>
    <span class="badge" data-evidence="local">Checked locally</span>
    This worksheet is a static page. In this preview there is no account to create, nothing to
    upload and no persistence: what you read here is what every visitor reads, and the numbers
    are invented sample data. The arithmetic on this page is re-computed from the page's own
    figures by an automatic check, so the numbers you read are the numbers it shows.
  </p>
</section>

<section class="panel" id="define" aria-labelledby="define-heading">
  <p class="eyebrow">01 / Define success</p>
  <h2 id="define-heading">Which run gives us more usable video?</h2>

  <p>Both runs cost $120. One produced more clips than the other. Before comparing cost, decide
  which clips should count: a reviewer scored every sample clip from 1 to 5, and the same rule
  applies to both runs.</p>

  <dl>
    <dt>What makes a clip usable?</dt>
    <dd>A quality score of at least 4 out of 5.</dd>
    <dt>What does that rule cost you in output?</dt>
    <dd>Clips scoring 1 to 3 produced nothing you can use, whatever they cost per clip.</dd>
  </dl>

  <p class="muted">Both runs are invented. Nothing was generated, uploaded or measured.</p>
</section>

<section class="panel" id="compare" aria-labelledby="compare-heading">
  <p class="eyebrow">02 / Compare the runs</p>
  <h2 id="compare-heading">Three cases: all scored, none qualifying, and a score missing</h2>
  <p class="muted">Run A and run B are the two runs in every case.</p>

  <h3>All scored</h3>
  <p class="muted">Invented data. Set the rule: a quality score of at least 4 out of 5.</p>

  <div class="table-wrap compare-metrics">
    <table data-case="sample">
      <caption>All scored · sample run summary, rounded at the end</caption>
      <colgroup>
        <col class="col-metric">
        <col class="col-run">
        <col class="col-run">
      </colgroup>
      <thead>
        <tr>
          <th scope="col">Metric</th>
          <th scope="col">Run A</th>
          <th scope="col">Run B</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">Spend</th>
          <td>$120</td>
          <td>$120</td>
        </tr>
        <tr>
          <th scope="row">Produced</th>
          <td>100</td>
          <td>150</td>
        </tr>
        <tr>
          <th scope="row">Qualified</th>
          <td>90</td>
          <td>75</td>
        </tr>
        <tr>
          <th scope="row">Unscored</th>
          <td>0</td>
          <td>0</td>
        </tr>
        <tr>
          <th scope="row">Cost per usable clip</th>
          <td>$1.33</td>
          <td>$1.60</td>
        </tr>
      </tbody>
    </table>
  </div>

  <p class="claim" data-claim="worksheet-sample-result" data-winner="A">
    <span class="badge" data-label="lab-only" data-label-date="2026-12-21">Lab only · 2026-12-21</span>
    <span class="badge" data-evidence="local">Checked locally</span>
    At a quality score of at least 4 out of 5, <strong>run A costs $1.33 per usable clip and
    run B costs $1.60</strong>. Run B produced 50 more clips and 15 fewer you could use. Cost per clip
    would have said the opposite: B looks cheaper at $0.80 against $1.20 for A. That is why the
    rule comes first.
  </p>

  <h3>None qualify</h3>
  <p class="muted">The same rule, and one run has nothing that meets it.</p>

  <div class="table-wrap compare-metrics">
    <table data-case="zero">
      <caption>None qualify · one run has no clip scoring 4 or 5</caption>
      <colgroup>
        <col class="col-metric">
        <col class="col-run">
        <col class="col-run">
      </colgroup>
      <thead>
        <tr>
          <th scope="col">Metric</th>
          <th scope="col">Run A</th>
          <th scope="col">Run B</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">Spend</th>
          <td>$120</td>
          <td>$120</td>
        </tr>
        <tr>
          <th scope="row">Produced</th>
          <td>100</td>
          <td>150</td>
        </tr>
        <tr>
          <th scope="row">Qualified</th>
          <td>0</td>
          <td>75</td>
        </tr>
        <tr>
          <th scope="row">Unscored</th>
          <td>0</td>
          <td>0</td>
        </tr>
        <tr>
          <th scope="row">Cost per usable clip</th>
          <td>no usable clips</td>
          <td>$1.60</td>
        </tr>
      </tbody>
    </table>
  </div>

  <p class="claim" data-claim="worksheet-zero-result" data-winner="withheld">
    <span class="badge" data-label="lab-only" data-label-date="2026-12-21">Lab only · 2026-12-21</span>
    <span class="badge" data-evidence="local">Checked locally</span>
    Run A has <strong>no usable clips</strong>, so it has no cost per usable clip — and this page
    shows no price for it, because a zero here would read as "free" when it means "nothing
    qualified". No ranking is given either: a comparison that needs a number A does not have is
    withheld rather than won.
  </p>

  <h3>Some scores missing</h3>
  <p class="muted">One run has clips nobody scored. The ranking is withheld.</p>

  <div class="table-wrap compare-metrics">
    <table data-case="missing">
      <caption>Some scores missing · one run has clips with no score</caption>
      <colgroup>
        <col class="col-metric">
        <col class="col-run">
        <col class="col-run">
      </colgroup>
      <thead>
        <tr>
          <th scope="col">Metric</th>
          <th scope="col">Run A</th>
          <th scope="col">Run B</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <th scope="row">Spend</th>
          <td>$120</td>
          <td>$120</td>
        </tr>
        <tr>
          <th scope="row">Produced</th>
          <td>100</td>
          <td>150</td>
        </tr>
        <tr>
          <th scope="row">Qualified</th>
          <td>70</td>
          <td>75</td>
        </tr>
        <tr>
          <th scope="row">Unscored</th>
          <td>10</td>
          <td>0</td>
        </tr>
        <tr>
          <th scope="row">Cost per usable clip</th>
          <td>withheld</td>
          <td>$1.60</td>
        </tr>
      </tbody>
    </table>
  </div>

  <p class="claim" data-claim="worksheet-missing-result" data-winner="withheld">
    <span class="badge" data-label="lab-only" data-label-date="2026-12-21">Lab only · 2026-12-21</span>
    <span class="badge" data-evidence="local">Checked locally</span>
    Run B has a complete score, so its cost per usable clip is $1.60. Run A has 70 clips that
    qualified and ten nobody scored, so A's price lies between $1.71 and $1.50 — $1.71 if none
    of the ten qualify, $1.50 if all of them do — and that range falls on both sides of B's
    $1.60. Which run is cheaper turns on information nobody has, so A has
    <strong>no price</strong> here and the comparison is <strong>withheld</strong>: no winner.
    A missing score is not a failed clip.
  </p>

  <p>If five of the ten unscored clips qualify, the runs tie. If six or more qualify, A becomes cheaper.</p>
</section>

<section class="panel" id="check" aria-labelledby="check-heading">
  <p class="eyebrow">Check the calculation</p>
  <h2 id="check-heading">The arithmetic, written out</h2>

  <p>Divide total spend by qualifying clips. Round only the result.</p>

  <pre>All scored · rule: at least 4 out of 5
  A: $120 / 90 usable clips = $1.33
  B: $120 / 75 usable clips = $1.60

None qualify · rule: at least 4 out of 5
  A: $120 / 0 usable clips  = no usable clips, and no unit price
  B: $120 / 75 usable clips = $1.60

Some scores missing · rule: at least 4 out of 5
  A: 10 of 100 clips carry no score = A's price lies between $1.71 and $1.50, on both sides of B's $1.60; no price for A, ranking withheld, no winner
  B: $120 / 75 usable clips = $1.60 on its own, and no winner
  If the ten unscored clips qualify: five of them = $120 / 75 = $1.60, so the runs tie; six or more = $120 / 76 = $1.58, so A is cheaper</pre>

  <p class="muted">A pocket calculator gives the same numbers. If yours does not, the page is
  wrong and the people who run Theory Cloud want to know.</p>

  <h3>What this doesn't prove</h3>
  <ul>
    <li>The scores are invented. Neither run happened, and no model was measured.</li>
    <li>It tells you how to compare two trials under one rule. It says nothing about how any
    real model performs.</li>
    <li>It is not a benchmark, a price or a prediction of savings.</li>
    <li>One rule, applied to both runs, is the whole method. A different rule can change the
    answer, and this page does not work out what that answer would be.</li>
  </ul>
</section>

<section class="panel" id="takeaway" aria-labelledby="takeaway-heading">
  <p class="eyebrow">03 / Take the result with you</p>
  <h2 id="takeaway-heading">The comparison as plain text</h2>

  <p>You have a comparison you can repeat in a spreadsheet or hand to a teammate. You do not need
  an application for a one-off decision.</p>

  <p><label for="takeaway-text">Plain-text take-away — ready to copy</label></p>
  <textarea id="takeaway-text" rows="12" readonly>Framecheck worksheet / Example only · Not a benchmark
Rule: quality score at least 4 out of 5, applied to both runs
A: $120 / 90 accepted = $1.33 per usable clip
B: $120 / 75 accepted = $1.60 per usable clip
Decision for this sample: A costs less per usable clip
If none qualify: report "no usable clips" instead of a unit price
If a score is missing: withhold the ranking
If the ten unscored were filled in: five qualifying ties the runs, six or more makes A cheaper
No customer data or credentials are included.
Sample scores are fictional. Nothing was uploaded, generated or measured.</textarea>

  <p class="hint">The box holds read-only text on a static page: select the text, then press
  ⌘C or Ctrl+C, or use Copy on your device. The page sends nothing anywhere.</p>

  <h3>When would a tool help?</h3>
  <p>If you compare runs every week, a small calculator could check each new pair and flag a
  missing score. Creating one is a later decision, and it is not offered here: this page links to
  no product and asks you for nothing. Who owns that decision: the people who run Theory Cloud.</p>

  <p class="muted">Review workspace access is an optional step, described under
  <a href="/developers/#next">workspace access on the developer page</a> and not offered by this
  page. Who owns that decision: the people who run Theory Cloud.</p>
</section>
