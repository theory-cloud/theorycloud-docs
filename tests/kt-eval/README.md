# Knowledge-base evaluation sets for `theorycloud-docs`

Two suites live here, and both are plain data: a question, the corpus document that should
answer it (or the fact that it should not be answered), and nothing that carries an endpoint, a
profile, an account or a credential.

| File | What it is for |
| --- | --- |
| `theorycloud-docs-evaluation-set.v1.json` | Usage questions across the entrance pages and all three guide sets, plus abstention controls for questions this corpus cannot answer. |
| `withdrawal-probe.v1.json` | The same question asked before and after one staged document is withdrawn, so a withdrawal that took effect is told apart from one nobody checked. |

Source refs are the staged corpus paths the bundle writes: `docs/index.md`, `docs/changes.md`,
`docs/worksheet.md`, `docs/developers.md`, `docs/ethos.md` and `docs/guide/<task>.md` — one staged
markdown document per built page, produced by `scripts/docs/build_kt_bundle.py`.

## Running the suite against a deployed module

The suite format is the knowledge base's own benchmark suite format, so `ktc theorycloud-eval`
replays it directly. The lab run belongs to Factory and the operator: nothing in this repository
publishes, and nothing here holds the credentials a lab run needs.

```sh
ktc theorycloud-eval \
  --suite tests/kt-eval/theorycloud-docs-evaluation-set.v1.json \
  --kb-name theorycloud-docs \
  --stage lab \
  --aws-profile <operator profile> \
  --output /tmp/theorycloud-docs-eval.json
```

## Checking the responses in this repository

`scripts/docs/verify_kt_lab_retrieval.py` reads the responses the same way and applies the
rules this repository is willing to be held to, including the isolation rule that no returned
`source_ref` may sit outside the staged `docs/` corpus:

```sh
# from response bodies collected by any transport
python3 scripts/docs/verify_kt_lab_retrieval.py \
  --suite tests/kt-eval/theorycloud-docs-evaluation-set.v1.json \
  --responses /tmp/theorycloud-docs-responses.json

# or by naming a transport this repository knows nothing about
python3 scripts/docs/verify_kt_lab_retrieval.py \
  --suite tests/kt-eval/theorycloud-docs-evaluation-set.v1.json \
  --command "<a command that takes {query_id} and {query} and prints the response JSON>"

# the withdrawal probe, one phase at a time
python3 scripts/docs/verify_kt_lab_retrieval.py \
  --suite tests/kt-eval/withdrawal-probe.v1.json --phase before --responses /tmp/before.json
python3 scripts/docs/verify_kt_lab_retrieval.py \
  --suite tests/kt-eval/withdrawal-probe.v1.json --phase after --responses /tmp/after.json
```

A `--responses` file is either a mapping of question id to response body or a list of
`{"id": ..., "response": ...}` entries. The program's own parsing and assertion logic is covered
offline by `tests/controls/test_kt_retrieval_probe.py`; the lab run is the lab's.

## The withdrawal probe, in order

1. Run the probe with `--phase before` against the published lab module: the recovery page is
   cited.
2. Withdraw `docs/guide/recovery.md` — remove the staged document and its line in the bundle's
   `docs/_contract.yaml`, re-sync the prefix, and request the publish again.
3. Run the probe with `--phase after`: the withdrawn document must not be cited any more, and
   the unaffected control question must still be answered from its page.
4. Restore the document, re-sync and publish again, then re-run the evaluation suite.

A module that answers nothing at all cannot pass step 3: the control question in the same phase
still expects its citation.
