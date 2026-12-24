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
# and requires the dry run to print the lane id back.
#
# A lane id therefore arrives from outside this repository, and it is checked here while
# this file is read — at parse time, before any recipe line is printed or run. The
# precondition is exact: `LANE` must be 6 to 41 characters of `a-z`, `0-9` and `-`, the
# first of them `a-z` or `0-9` — the grammar the lane harness issues its lane ids from.
# A value that does not match is refused at parse time and make stops: nothing is
# printed, nothing is run, and `make ... -n` with such a value exits non-zero too. A
# value that does match is a plain run of those characters, and then `make local-docs-up
# LANE=<lane> -n` prints that lane id and executes nothing: no recipe line here carries
# a `+` prefix and none calls `$(MAKE)`.
#
# The value is read with `$(value LANE)`, so a `$(shell ...)` or `$(eval ...)` written
# inside `LANE=` is never expanded as make syntax, and it is never handed to a shell
# function, to `$(eval ...)` or to `$(call ...)`. `scripts/docs/serve_local.py` checks the
# lane id again on its own way in, and `check_lane_id` there is deliberately no narrower
# than this grammar, so an id the harness issues is never refused by either.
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

LANE ?= local-lane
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

# --- the lane id grammar, enforced while this file is read -------------------------------
#
# `$(value LANE)` is the value exactly as it was given and unexpanded: nothing inside it
# is ever read as make syntax. Every character a lane id may hold then becomes a word of
# its own, so whatever is left over for `$(filter-out ...)` is a character that may not be
# there, and the number of words is the length of the id. Pure make functions only — this
# is never a shell command, a recursive call or a re-evaluation of the value.

_LANE_RAW := $(value LANE)
_LANE_WORDS := $(subst e, e ,$(subst d, d ,$(subst c, c ,$(subst b, b ,$(subst a, a ,$(_LANE_RAW))))))
_LANE_WORDS := $(subst j, j ,$(subst i, i ,$(subst h, h ,$(subst g, g ,$(subst f, f ,$(_LANE_WORDS))))))
_LANE_WORDS := $(subst o, o ,$(subst n, n ,$(subst m, m ,$(subst l, l ,$(subst k, k ,$(_LANE_WORDS))))))
_LANE_WORDS := $(subst t, t ,$(subst s, s ,$(subst r, r ,$(subst q, q ,$(subst p, p ,$(_LANE_WORDS))))))
_LANE_WORDS := $(subst y, y ,$(subst x, x ,$(subst w, w ,$(subst v, v ,$(subst u, u ,$(_LANE_WORDS))))))
_LANE_WORDS := $(subst 3, 3 ,$(subst 2, 2 ,$(subst 1, 1 ,$(subst 0, 0 ,$(subst z, z ,$(_LANE_WORDS))))))
_LANE_WORDS := $(subst 8, 8 ,$(subst 7, 7 ,$(subst 6, 6 ,$(subst 5, 5 ,$(subst 4, 4 ,$(_LANE_WORDS))))))
_LANE_WORDS := $(subst -, - ,$(subst 9, 9 ,$(_LANE_WORDS)))

_LANE_CHARS := a b c d e f g h i j k l m n o p q r s t u v w x y z 0 1 2 3 4 5 6 7 8 9 -
_LANE_BAD_CHARS := $(filter-out $(_LANE_CHARS),$(_LANE_WORDS))
_LANE_LENGTH := $(words $(_LANE_WORDS))

# One word with nothing around it: no space inside, none before or after, and not empty.
_LANE_ONE_WORD := $(if $(filter 1,$(words $(_LANE_RAW))),$(if $(subst $(strip $(_LANE_RAW)),,$(_LANE_RAW)),,1),)
# Nothing outside the alphabet, 6 to 41 characters, and a first character that is not `-`.
_LANE_ALPHABET_OK := $(if $(strip $(_LANE_BAD_CHARS)),,1)
_LANE_LENGTH_OK := $(if $(filter 1 2 3 4 5,$(_LANE_LENGTH)),,$(if $(wordlist 42,999,$(_LANE_WORDS)),,1))
_LANE_FIRST_OK := $(if $(filter -,$(firstword $(_LANE_WORDS))),,1)
_LANE_WELL_FORMED := $(_LANE_ONE_WORD)$(_LANE_ALPHABET_OK)$(_LANE_LENGTH_OK)$(_LANE_FIRST_OK)

# Read here, before any recipe line exists to print or run — `make ... -n` included. The
# message names the grammar and never echoes the value it refused.
ifneq ($(_LANE_WELL_FORMED),1111)
$(error LANE is not a lane id: it must be 6 to 41 characters of a-z, 0-9 and -, the first of them a-z or 0-9, and nothing is printed or run until it is)
endif

.PHONY: local-docs-up local-docs-down local-docs-status

local-docs-up:
	$(SERVE_LOCAL) --lane "$(value LANE)" --up --host "$(HOST)" --port "$(PORT)" --site "$(SITE)" --build "$(BUILD)" --tls-cert "$(TLS_CERT)" --tls-key "$(TLS_KEY)" --cacert "$(CACERT)"

local-docs-down:
	$(SERVE_LOCAL) --lane "$(value LANE)" --down

local-docs-status:
	$(SERVE_LOCAL) --lane "$(value LANE)" --status
