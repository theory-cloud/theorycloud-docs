# The task-page contract

A guide page is written for one reader who is trying to finish one task, and it earns its
place by moving that reader one step forward. Every field below is required front matter on
every page under `guide/`. `scripts/docs/lint_task_pages.py` fails the build when one is
missing or wrong, and the linter's own negative cases live in
`tests/controls/test_task_page_contract.py`, so a contract that only ever passes is not
possible here.

## The template

`guide/_templates/task-page.md` is the page to copy. It states every field below with a note
on what makes the value wrong, and the control suite requires the template's field list and
the linter's required-field list to be the same list: a field added to the linter and
forgotten in the template fails the tests rather than shipping.

The template is not a page. Its path starts with an underscore, which is private in a Jekyll
site, and `docs/_contract.yaml` names it as contract only and out of scope, so it is never
rendered and never ingested. `scripts/docs/lint_task_pages.py` lints the files under the guide
root that are not on a private path, and `scripts/docs/check_contract_scope.py` is the other
half of that: a file on a private path is still a tracked path, so it has to be named in the
contract as contract only and excluded, or the build fails on a path no class covers. A page
cannot hide under an underscore, and contract material cannot drift into the site.

The reader's next action is the product. A page that cannot offer a real next action states
the status in words and names the owner of that action. It never renders a control that
cannot act.

## The fields

| Field | What it holds | What makes it wrong |
| --- | --- | --- |
| `task_id` | The page's stable identifier; it matches the file name and never changes once published. | A value that differs from the file's stem, or a second page with the same id. |
| `audience` | Who the page is written for, as a role a reader recognises. | A vague audience ("users", "everyone"), or a claim about who may sign up. |
| `eligibility` | What the reader must already be or hold to start — or the word `none`, with the reason. | Silence. Silence hides a gate. |
| `prerequisites` | What must already exist: an account, a host, a tool, a previous task. | A prerequisite the page never tells the reader how to satisfy. |
| `effects` | What changes for the reader and for anyone else. A step that changes nothing says so. | An effect left to be discovered after the step. |
| `cost` | What it costs, with its evidence class — or `unknown`, with the sentence that says why. | A zero that no evidence supports. |
| `time` | How long it takes, with its evidence class — or `unknown`. | A number nobody measured, stated as measured. |
| `steps` | The ordered steps. **One action per step.** Each step has one `action` sentence and at most one link or command. | Two actions in one step, or a step whose only outcome is a control that does not act. |
| `host_variants` | The assistant hosts the steps were written against, and what changes in each. | A single undifferentiated procedure when the steps differ by host. |
| `observable_result` | What the reader can see when the task is done. | "It works", or an outcome only the operator can see. |
| `does_not_prove` | What finishing the task does not establish. This list is never empty. | An empty list: nothing in prose is that complete. |
| `safe_retry` | Whether a failed step can be repeated, and the stop rule when it cannot. | Encouraging a retry that spends money or repeats a destructive step. |
| `undo` | How to reverse the effect, or `not reversible` with that said plainly. | Silence about an effect that cannot be reversed. |
| `return` | Where the reader goes when the task is done, and how to get back to a known state. | A dead end. |
| `help_route` | Where the reader gets help when the page does not work, and who owns that route. | A route that does not exist yet, given as if it did. |
| `owner` | The accountable owner of the page's accuracy. | An owner who cannot be named. |
| `versions` | The versions and pinned heads the page was written against. | A page with no version, or one whose versions are older than the pinned heads. |
| `evidence_class` | One of `discovery`, `local`, `lab`, `live` — the class of the strongest claim the page makes. | Any other value, or a class above what was actually verified. |
| `last_verified` | The date the page's steps were last checked against the versions above. | A date that predates the versions listed. |
| `review_date` | The date the page must be re-checked by, after which it is stale and fails. | A date in the past. |

## The four evidence classes

The classes stay distinct, and a page states the class of each claim it makes rather than the
class of its best day.

- **discovery** — what we read: a manifest, a pinned head, a public page.
- **local** — what was built and checked in a local build or a CI artifact.
- **lab** — what ran in the lab environment.
- **live** — what a customer can reach today.

A lab proof is not a live capability, an authorization is not an outcome, and a proposal is not
a plan. Where the operator's dated claim inventory is silent about a capability, the page says
so and routes the question to the operator instead of answering it.

## One valid forward action per step

A step carries exactly one `action`. If a control cannot act — because the role is not
registered, the capability is not live, the feature has not shipped — the step does not render
the control. The page states the status in words and names the owner of the next real action.

## What the linter enforces

- every field in the table above is present and of the right shape;
- `evidence_class` is one of the four classes named in `docs/_contract.yaml`;
- `task_id` matches the page's file name, and no two pages share an id;
- `steps` is a non-empty list; every step has exactly one `action`;
- no step carries a disabled control (`disabled: true` is refused outright);
- `does_not_prove`, `host_variants` and `observable_result` are not empty;
- `last_verified` and `review_date` are dates; `review_date` is not in the past, and
  `last_verified` is not after `review_date`.
