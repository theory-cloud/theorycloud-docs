"""What the published pages say about being published, and what they still do not claim.

Product's live verification finding F02 walked the served site and found the opposite of the
truth on every route: the shared footer said the pages were "served at no public address", and
the homepage's limits, the guide's opening paragraph and the changes page repeated it, while the
site was in fact served on the public host. A reader could not tell publicly readable guidance
from an account capability that is still unavailable — which is the distinction the finding
asks the pages to draw.

These controls hold the correction on the built site, over the six routes the recheck walks:

* every route says the pages are published on the public host, and says in the same breath
  that publishing a page makes no capability live;
* no route carries one of the denials the correction removed;
* the capabilities that stay unavailable are still stated in words on the page a reader meets
  them on — sign-up, a connected host, hosting, and a workspace connection;
* and the claim inventory still records the operator's dated claim inventory as not accepted,
  with no claim moved to a live or assisted label by the publication.

The negative cases put each of those faults back into a copy of the built site and require the
check to name them.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import unittest
from pathlib import Path

from tests.support import REPO_ROOT, load_module

claims_lint = load_module("scripts/docs/lint_claims.py")

SITE = REPO_ROOT / "_site"

# The six routes the live recheck walks.
ROUTES = {
    "/": "index.html",
    "/worksheet/": "worksheet/index.html",
    "/developers/": "developers/index.html",
    "/ethos/": "ethos/index.html",
    "/guide/": "guide/index.html",
    "/changes/": "changes/index.html",
}

# The host the site is published on. Product read it from the live site: the canonical `www`
# host answers and the apex redirects to it.
HOST = "www.theorycloud.ai"

# What the shared footer now says on every page: the pages are published, and publication is
# not a capability.
PUBLISHED = "published on the public site at"
PREVIEW_LIMIT = "publishing a page does not make the capability it describes live"

# The denials the correction removed, each of which asserted that the site was not served.
STALE = (
    "served at no public address",
    "no public address serves",
    "no preview is published",
    "GitHub Pages is disabled on this repository",
    "GitHub Pages stays disabled on this repository",
    "The site is built but not served",
)

# What stays unavailable, in the words the page states it in. The evidence wording stays too:
# nothing here was promoted to a live label by being published.
UNAVAILABLE = {
    "/": (
        "Sign-up is not offered in this preview.",
        "Cost is unknown",
        "Checked locally",
    ),
    "/worksheet/": ("Checked locally",),
    "/developers/": ("Workspace connection is not offered in this preview.", "Checked locally"),
    "/ethos/": ("Checked locally",),
    "/guide/": ("no page names a specific assistant host", "Checked locally"),
    "/changes/": (
        "Sign-up is not offered in this preview.",
        "No host is connected and no host is named here",
        "What hosting would cost is unknown",
        "Checked locally",
    ),
}

# The claims the correction rewrote, and the label each one still carries: rewriting a serving
# sentence moved no capability, so the label and its evidence class did not change with it.
CORRECTED = {
    "home-trust-limits": ("lab-only", "local"),
    "guide-index-status": ("lab-only", "local"),
    "changes-page-status": ("lab-only", "local"),
    "changes-published-2026-12-28": ("lab-only", "discovery"),
}

LIVE_LABELS = ("live-self-service", "assisted", "limited")


def squeezed(text: str) -> str:
    """The page as a reader reads it, with the markup's own line wrapping joined back up."""
    return re.sub(r"\s+", " ", text).strip()


def page_text(path: Path) -> str:
    """One built page's words, with its markup taken out and its wrapping joined back up."""
    return squeezed(re.sub(r"<[^>]+>", " ", path.read_text(encoding="utf-8")))


def check(site: Path) -> list[str]:
    """What every published route has to say, and what it may not say any more."""
    problems: list[str] = []
    for route, relative in ROUTES.items():
        path = site / relative
        if not path.is_file():
            problems.append(f"{route}: the built site has no page at {relative}")
            continue
        text = page_text(path)
        for phrase, missing in (
            (HOST, "does not name the host the site is published on"),
            (PUBLISHED, "does not say the pages are published on the public site"),
            (PREVIEW_LIMIT, "does not say that publishing a page makes no capability live"),
        ):
            if phrase not in text:
                problems.append(f"{route}: the page {missing} ({phrase!r} is missing)")
        for phrase in STALE:
            if phrase in text:
                problems.append(f"{route}: the page carries the stale serving denial {phrase!r}")
        for phrase in UNAVAILABLE.get(route, ()):
            if phrase not in text:
                problems.append(
                    f"{route}: the page no longer states {phrase!r}, and publishing it changed "
                    "nothing about what a reader can do"
                )
    return problems


def inventory_problems(root: Path) -> list[str]:
    """The claim inventory the publication left alone."""
    problems: list[str] = []
    inventory = claims_lint.load_inventory(root)
    if inventory["operator_claim_inventory_accepted"]:
        problems.append(
            "docs/claims.yaml records the operator's dated claim inventory as accepted; the "
            "publication of the pages accepted nothing"
        )
    entries = {entry["id"]: entry for entry in inventory["claims"]}
    for claim_id, (label, evidence) in CORRECTED.items():
        entry = entries.get(claim_id)
        if entry is None:
            problems.append(f"docs/claims.yaml no longer records {claim_id}")
            continue
        if entry["label"] != label:
            problems.append(
                f"docs/claims.yaml records {claim_id} as {entry['label']!r}; the corrected "
                f"serving sentence still carries {label!r}"
            )
        if entry["evidence"] != evidence:
            problems.append(
                f"docs/claims.yaml records {claim_id} with evidence {entry['evidence']!r}; it "
                f"carries {evidence!r}"
            )
    for entry in inventory["claims"]:
        if entry["label"] in LIVE_LABELS:
            problems.append(
                f"docs/claims.yaml records {entry['id']} as {entry['label']!r}; publishing a "
                "page makes no capability live, and no label here moved with it"
            )
    return problems


class TestThePublishedPages(unittest.TestCase):
    def test_every_route_states_the_serving_truth(self) -> None:
        self.assertEqual([], check(SITE))

    def test_the_six_routes_are_the_ones_the_site_builds(self) -> None:
        built = {
            path.relative_to(SITE).as_posix()
            for path in SITE.rglob("index.html")
        }
        for route, relative in ROUTES.items():
            with self.subTest(route=route):
                self.assertIn(relative, built)
                self.assertTrue((SITE / relative).is_file(), relative)

    def test_the_claim_inventory_did_not_move_with_the_publication(self) -> None:
        self.assertEqual([], inventory_problems(REPO_ROOT))

    def test_the_homepage_and_the_changes_page_say_publication_is_not_a_capability(self) -> None:
        for relative in ("index.html", "changes/index.html", "guide/index.html"):
            with self.subTest(page=relative):
                text = page_text(SITE / relative)
                self.assertIn(PREVIEW_LIMIT, text)
                self.assertIn("www.theorycloud.ai", text)


class TestTheCheck(unittest.TestCase):
    def broken(self, mutate) -> list[str]:
        """Put one fault back into a copy of the built site, then check it."""
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "_site"
            shutil.copytree(SITE, site)
            mutate(site)
            return check(site)

    def test_negative_a_stale_denial_put_back_in_the_footer_fails(self) -> None:
        def mutate(site: Path) -> None:
            page = site / "developers" / "index.html"
            page.write_text(
                page.read_text(encoding="utf-8").replace(
                    "published on the public site at",
                    "served at no public address",
                    1,
                ),
                encoding="utf-8",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("stale serving denial" in problem for problem in problems), problems
        )
        self.assertTrue(any(problem.startswith("/developers/") for problem in problems), problems)

    def test_negative_a_page_that_drops_the_host_fails(self) -> None:
        def mutate(site: Path) -> None:
            page = site / "ethos" / "index.html"
            page.write_text(
                page.read_text(encoding="utf-8").replace("www.theorycloud.ai", "this site"),
                encoding="utf-8",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("does not name the host the site is published on" in p for p in problems),
            problems,
        )

    def test_negative_a_page_that_drops_the_publication_limit_fails(self) -> None:
        def mutate(site: Path) -> None:
            page = site / "worksheet" / "index.html"
            text = squeezed(page.read_text(encoding="utf-8"))
            page.write_text(
                text.replace(PREVIEW_LIMIT, "these pages are published"), encoding="utf-8"
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("makes no capability live" in problem for problem in problems), problems
        )

    def test_negative_an_unavailable_statement_removed_fails(self) -> None:
        def mutate(site: Path) -> None:
            page = site / "changes" / "index.html"
            page.write_text(
                page.read_text(encoding="utf-8").replace(
                    "Sign-up is not offered in this preview.", "Reading is open to everyone."
                ),
                encoding="utf-8",
            )

        problems = self.broken(mutate)
        self.assertTrue(
            any("Sign-up is not offered in this preview." in problem for problem in problems),
            problems,
        )

    def test_negative_a_missing_route_is_named(self) -> None:
        def mutate(site: Path) -> None:
            (site / "changes" / "index.html").unlink()

        problems = self.broken(mutate)
        self.assertTrue(
            any("the built site has no page at changes/index.html" in problem for problem in problems),
            problems,
        )


class TestTheInventoryCheck(unittest.TestCase):
    def test_negative_an_accepted_inventory_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir(parents=True)
            text = (REPO_ROOT / "docs" / "claims.yaml").read_text(encoding="utf-8")
            (root / "docs" / "claims.yaml").write_text(
                text.replace("operator_claim_inventory_accepted: false",
                             "operator_claim_inventory_accepted: true"),
                encoding="utf-8",
            )
            shutil.copy(REPO_ROOT / "docs" / "_contract.yaml", root / "docs" / "_contract.yaml")
            problems = inventory_problems(root)
            self.assertTrue(
                any("as accepted" in problem for problem in problems), problems
            )

    def test_negative_a_label_moved_to_live_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "docs").mkdir(parents=True)
            text = (REPO_ROOT / "docs" / "claims.yaml").read_text(encoding="utf-8")
            (root / "docs" / "claims.yaml").write_text(
                text.replace(
                    "  - id: home-trust-limits\n    page: index.md\n    label: lab-only",
                    "  - id: home-trust-limits\n    page: index.md\n    label: live-self-service",
                    1,
                ),
                encoding="utf-8",
            )
            shutil.copy(REPO_ROOT / "docs" / "_contract.yaml", root / "docs" / "_contract.yaml")
            problems = inventory_problems(root)
            self.assertTrue(
                any("makes no capability live" in problem for problem in problems), problems
            )


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
