# What must never reach a public artifact

A public artifact is indexed, cached and copied. "Remove it later" is not an undo, so the check
runs before the bytes are public rather than after.

`scripts/docs/scan_forbidden.py` reads three scopes — the built site, the ingestible corpus and
the whole tracked tree — against one rule set. It honours no exclusion list: the lists in
`docs/_contract.yaml`, `_config.yml` and `scripts/docs/corpus.json` decide what *becomes* the
corpus and the site, never what counts as public. Material hidden behind an exclusion is the
case the scan exists for, and the control suite plants a fixture in each of the three scopes
and behind an exclusion to prove the scan fails on it.

This page names the classes in prose and deliberately does not reproduce the patterns. The scan
reads this page too: a policy that quoted its own markers would fail itself.

## The classes

1. **An account identifier.** Twelve digits standing on their own. It is not a number a reader
   needs, and once public it is an account somebody can probe.
2. **A resource address.** A cloud resource name that names a service: the shape that starts
   with the resource-name prefix and carries a service segment.
3. **A role address or role path.** The part of an identity that says which role is assumed.
   A public page names an outcome, never the identity machinery behind it.
4. **A marker that restricts material to staff, or forbids publication.** A document that
   labels itself restricted is not thereby protected; the label is the leak.
5. **A URL whose host is a lab address.** A lab endpoint is not a public capability, and a URL
   is enough to reach it without ever reading a word of the page.
6. **A credential.** A cloud key identifier, a private key block, a personal access token, a
   signed token, or an assignment of a quoted secret. A credential in a public artifact is
   revoked, not deleted — so it must never arrive.
7. **A reference to internal planning material.** An issue key, a numbered planning document,
   or a path into the planning workspace. Public pages describe what is true now; the record of
   how the decision was reached stays where the decision was recorded.

## Where values come from instead

Where a workflow needs something this policy forbids — the role it assumes, the endpoint it
publishes to — the value is a repository variable the operator owns, never a literal in a file.
That is why `.github/workflows/knowledge-theory-publish.yml` names a variable where another
repository might have written an address, and why that is not an inconvenience but the point.

## What a finding reports

The scan reports the class, the scope, the file and the line. It does not echo the matched
text: a scan log is an artifact too, and printing what it found would leak it a second time.

## What this policy does not cover

The scan looks for the classes above in text. It does not read an image, and it cannot tell
whether a sentence that names no restricted thing is nevertheless an operational procedure a
customer should never be handed. That judgement is the reviewer's, and the scan is the floor
under it, not the ceiling.
