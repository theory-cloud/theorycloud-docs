# Local-only serve of this repository's built site, in a lane.
#
# The site here is a preview build. These targets start it on the loopback interface
# and stop it again; nothing here deploys, publishes or opens a public address, and
# GitHub Pages stays disabled on this repository.
#
#     make local-docs-up     LANE=<lane>    start this lane's server (idempotent)
#     make local-docs-down   LANE=<lane>    stop exactly this lane's server
#     make local-docs-status LANE=<lane>    say what this lane's serve is
#
# The lane id
# -----------
# `LANE=<lane>` is the whole contract a lane harness needs. The cross-application lane
# entry point substitutes the lane id into this repository's manifest command and runs
# it from this tree, and before it starts anything it runs the same command with `-n`
# and requires the dry run to print the lane id back. Every recipe below expands
# `$(LANE)` into the command line it prints, so `make local-docs-up LANE=<lane> -n`
# prints that lane id and executes nothing: no recipe line here carries a `+` prefix
# and none calls `$(MAKE)`.
#
# Why a lane serves on its own port
# ---------------------------------
# The port is derived from the lane id, so the same lane lands on the same port every
# run and two lanes rarely contend. Pass `PORT=<port>` to choose one explicitly. A port
# another process holds is refused by name rather than walked past, and one port is
# never taken at all: the shared lane runner books 4173 for itself.
#
# Lane TLS
# --------
# A lane is served over TLS with a leaf certificate that lane's own CA signed. Pass the
# pair as `TLS_CERT=<cert.pem> TLS_KEY=<key.pem>`, and the lane's CA file as
# `CACERT=<ca.pem>`: `serve_local.py` uses the CA file only for its own readiness probe,
# and with the pair in place it serves HTTPS on the same loopback address and port. With
# no pair it serves plain HTTP on loopback. The CA, the leaf key and the leaf
# certificate are the lane's, never this repository's: nothing certifies anything here,
# and no key or certificate is ever written into this tree.
#
# Where the state lives
# ---------------------
# Outside the repository, one directory per lane:
# `${TMPDIR:-/tmp}/theorycloud-docs-lanes/<lane>/`, holding `server.json` (pid, port,
# host, scheme, site root, URL) and `serve.log`. `local-docs-down` reads that record,
# proves the recorded pid's own command line is this lane's serve, and signals only that
# pid. The directory is removed once the port is released.
#
# The bind address is loopback and nothing else. `HOST=0.0.0.0` is refused, not narrowed.

LANE ?= local
HOST ?= 127.0.0.1
PORT ?=
TLS_CERT ?=
TLS_KEY ?=
CACERT ?=
SITE ?= _site
# auto: build only when there is no built site; always: build first; never: refuse without one.
BUILD ?= auto
PYTHON ?= python3

SERVE_LOCAL = $(PYTHON) scripts/docs/serve_local.py

.PHONY: local-docs-up local-docs-down local-docs-status

local-docs-up:
	$(SERVE_LOCAL) --lane "$(LANE)" --up --host "$(HOST)" --port "$(PORT)" --site "$(SITE)" --build "$(BUILD)" --tls-cert "$(TLS_CERT)" --tls-key "$(TLS_KEY)" --cacert "$(CACERT)"

local-docs-down:
	$(SERVE_LOCAL) --lane "$(LANE)" --down

local-docs-status:
	$(SERVE_LOCAL) --lane "$(LANE)" --status
