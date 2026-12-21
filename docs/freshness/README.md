# Freshness manifests

The guide describes what other repositories expose: the portal's routes, the MCP tool names,
the help topics, the hosted sign-in faces, the host setup instructions. When one of those moves
and the documentation does not, the page is wrong in the way a reader trusts most — it reads
like an instruction and behaves like a rumour.

These manifests are the docs-side record of each surface at a named pinned head. They are
extracted by a documented command, verified by the build, and compared at release time against
what the release would ship.

## What is here

| File | What it holds |
| --- | --- |
| `sources.json` | Every surface: its repository, the commit it was extracted at, the paths read, the extractor used. |
| `manifests/<surface>.json` | One manifest per surface: the entries, their digest, and the digest of the files they came from. |
| `coverage.json` | The recorded documentation decision for a surface: which task ids cover it. |

## The pinned sources

| Surface | Repository | Commit | What it records |
| --- | --- | --- | --- |
| `tca-portal-routes` | `theory-cloud/theorycloud-ai` | `216da4ee` | the portal's route paths |
| `tca-host-setup` | `theory-cloud/theorycloud-ai` | `216da4ee` | the host setup headings of the bootstrap instructions |
| `tms-mcp-tools` | `theory-cloud/theory-mcp-server` | `7bd6bdb8` | the public MCP tool names |
| `tms-help-content` | `theory-cloud/theory-mcp-server` | `7bd6bdb8` | the help topic documents |
| `autheory-hosted-pages` | `theory-cloud/autheory` | `fe15aad4` | the hosted sign-in faces |

The full commits, the exact paths and the digests are in `sources.json` and the manifests; the
short commits here are a reading aid and never the record.

## Extracting a manifest

The extraction reads the source repository's committed files at a named commit, read-only,
from a checkout that is already on the machine. It clones nothing and fetches nothing:

```bash
python3 scripts/docs/extract_freshness.py \
  --repo <a local checkout of the source repository> \
  --surface tca-portal-routes \
  --sha 216da4ee663ff7034774d6ffb2e80865db55b7c1 \
  --repository theory-cloud/theorycloud-ai \
  --out docs/freshness/manifests/tca-portal-routes.json
```

The command is the whole procedure: the manifest it writes is canonical, so a hand edit shows up
as a failure rather than as a quiet divergence. The extraction runs on a host that has the
checkout, never in continuous integration — CI has no credential for another repository, and
needs none.

If a pinned file cannot be read, that is a blocker to record for that manifest, not a reason to
read it some other way.

## What the build verifies

`python3 scripts/docs/verify_manifests.py` recomputes what each manifest claims about itself —
entry count, entry digest, file digest, sorted order, canonical form — and confirms that the
repository, commit and paths are the ones `sources.json` records. A surface with a recorded
source and no manifest, or a manifest with no recorded source, fails.

## The release-time comparison

This is the step to run before promoting a release, and the step to carry into a promotion
checklist:

1. Extract each surface's manifest at the release's pinned head, into a candidate directory.
2. Compare the candidate against the manifests the documentation was written against:

   ```bash
   python3 scripts/docs/compare_freshness.py --base docs/freshness/manifests --candidate <candidate directory>
   ```

3. Read the output. A surface that changed is listed with the entries added and dropped. A
   surface whose source commit moved without changing an entry is reported and needs no
   decision.
4. For a changed surface, decide the documentation impact and record it in `coverage.json`
   under the surface's `covered_by` task ids — or update the page that the change makes wrong.
5. Re-run the comparison. It passes once every changed surface has a recorded decision.

The comparison fails while a changed surface has no recorded decision, which is the point: the
decision is taken before the promotion, not discovered after it.

The control that exercises this is `tests/freshness/test_freshness.py`, on a real pair of
pinned heads: the portal route map at `b312c5f7` and at `03a9d75d`, where a route is present at
one head and absent at the other.

## Recorded limitations

- **No application repository emits a freshness manifest in P1.** These manifests are
  docs-side, extracted by this repository's command. Detection therefore depends on the
  extraction running at release time and on the pinned heads being current; a manifest emitted
  by the application itself is a later change in those repositories.
- **A manifest records a surface, not a behaviour.** A changed entry says what an application
  exposes. Whether a page teaches it correctly is a review question, and the comparison routes
  it there rather than answering it.
- **The extraction needs a local checkout of the source repository.** On a host without one,
  the manifest cannot be refreshed; the committed manifest stays verifiable and stays as of its
  recorded commit, which is why `sources.json` records the commit rather than a date.
