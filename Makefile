# Local-only serve of this repository's built site, in a lane.
#
# The site here is a preview build. These targets start it on the loopback interface
# and stop it again; nothing here deploys, publishes or opens a public address. The
# published site is the operator's Pages deploy from `main`, and never these targets.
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
# The other recipe variables
# --------------------------
# The lane id is not the only value a recipe line interpolates, and the others arrive the
# same way — from a shell, from the lane harness, from the environment. So every one of
# them is read here with `$(value <name>)` as well, the value exactly as it was given and
# unexpanded, and each is checked while this file is read, with pure make functions only:
# no shell, no `$(call ...)`, no `$(eval ...)`, and no value from outside ever reaches one.
# A value outside its domain stops make at parse time — before any recipe line is printed
# or run, `make ... -n` included — and the refusal names the variable, never the value.
#
# The domains mirror the ones `scripts/docs/serve_local.py` checks on its own way in, and
# where the two differ this file is the narrower of the two:
#
#   `HOST`      `127.0.0.1`, `::1` or `localhost` — loopback and nothing else; `0.0.0.0`
#               is refused here, not narrowed.
#   `PORT`      unset, or four or five digits naming a port from 1024 to 65535; never
#               4173, the port the shared lane runner books for itself.
#   `SITE`      one word of `A-Za-z0-9`, `_`, `.`, `/` and `-`, and not empty: a site root
#               that is not named is never taken to be this repository's own directory.
#   `BUILD`     `auto`, `always` or `never`.
#   `TLS_CERT`, `TLS_KEY`, `CACERT`
#               empty — the plain loopback serve — or one word of that same path alphabet.
#   `PYTHON`    one word of that same alphabet and not empty: an executable name or path.
#
# Every one of those alphabets refuses a space, a quote, a `$`, a backtick, a `;`, an `&`
# and a `|`, so a value that reaches a recipe line has nothing to break out of the double
# quotes the recipe line puts around it, and nothing make would read as a function call.
#
# One thing is out of this file's reach, and is stated so it is not mistaken for a gap
# here: `make VAR:=value` is an immediate assignment, and GNU make expands a value given
# that way before it has read any Makefile at all — in a directory that holds none. That
# is make's own pre-file parsing, not a variable this file reads and not a recipe line.
# What is guarded here is the recursive form a shell and a lane harness pass, `VAR=value`,
# which is the form that reaches a recipe line unexpanded.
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

# The executable is read with `$(value ...)` too: a `$(shell ...)` written into `PYTHON=`
# is a string of characters here and never a command, and the guard below refuses it.
SERVE_LOCAL := $(value PYTHON) scripts/docs/serve_local.py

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


# --- the recipe variables, enforced while this file is read ------------------------------
#
# The same idiom as the lane id: `$(value <name>)` for the value as it was given, one word
# per character built with `$(subst <c>, <c> , ...)` so that `$(filter-out ...)` is left
# with any character that may not be there, and pure make functions throughout. The
# alphabet below is the one every path and executable variable is held to.

_SAFE_PATH_CHARS := a b c d e f g h i j k l m n o p q r s t u v w x y z A B C D E F G H I J K L M N O P Q R S T U V W X Y Z 0 1 2 3 4 5 6 7 8 9 _ . / -
_PORT_CHARS := 0 1 2 3 4 5 6 7 8 9

_HOST_RAW := $(value HOST)
_HOST_MEMBERS := 127.0.0.1 ::1 localhost
_HOST_ONE_WORD := $(if $(filter 1,$(words $(_HOST_RAW))),$(if $(subst $(strip $(_HOST_RAW)),,$(_HOST_RAW)),,1),)
_HOST_IN_SET := $(if $(filter $(_HOST_MEMBERS),$(_HOST_RAW)),1,)
_HOST_WELL_FORMED := $(_HOST_ONE_WORD)$(_HOST_IN_SET)

ifneq ($(_HOST_WELL_FORMED),11)
$(error HOST is not a bind address this serve takes: it is 127.0.0.1, ::1 or localhost, loopback and nothing else, and nothing is printed or run until it is)
endif

_PORT_RAW := $(value PORT)
_PORT_WORDS := $(subst 0, 0 ,$(subst 1, 1 ,$(subst 2, 2 ,$(subst 3, 3 ,$(subst 4, 4 ,$(_PORT_RAW))))))
_PORT_WORDS := $(subst 5, 5 ,$(subst 6, 6 ,$(subst 7, 7 ,$(subst 8, 8 ,$(subst 9, 9 ,$(_PORT_WORDS))))))
_PORT_BAD_CHARS := $(filter-out $(_PORT_CHARS),$(_PORT_WORDS))
_PORT_LENGTH := $(words $(_PORT_WORDS))
_PORT_ONE_WORD := $(if $(filter 1,$(words $(_PORT_RAW))),$(if $(subst $(strip $(_PORT_RAW)),,$(_PORT_RAW)),,1),)
_PORT_ALPHABET_OK := $(if $(strip $(_PORT_BAD_CHARS)),,1)
_PORT_LENGTH_OK := $(if $(filter 4 5,$(_PORT_LENGTH)),1,)
# Four digits name a port from 1024 when the value sorts at or after 1024, and five
# digits name one up to 65535 when it sorts before 65536: digits sort as numbers here
# because the words being compared are the same length.
_PORT_FLOOR_OK := $(if $(filter 4,$(_PORT_LENGTH)),$(if $(filter $(_PORT_RAW),$(lastword $(sort $(_PORT_RAW) 1024))),1,),1)
_PORT_CEIL_OK := $(if $(filter 5,$(_PORT_LENGTH)),$(if $(filter 65536,$(lastword $(sort $(_PORT_RAW) 65536))),$(if $(filter 65536,$(_PORT_RAW)),,1),),1)
# The one port this serve never takes, even by number: the shared lane runner books it.
_PORT_NOT_RESERVED := $(if $(filter 4173,$(_PORT_RAW)),,1)
_PORT_CHECKS := $(_PORT_ONE_WORD)$(_PORT_ALPHABET_OK)$(_PORT_LENGTH_OK)$(_PORT_FLOOR_OK)$(_PORT_CEIL_OK)$(_PORT_NOT_RESERVED)
_PORT_WELL_FORMED := $(if $(strip $(_PORT_RAW)),$(_PORT_CHECKS),$(if $(_PORT_RAW),,111111))

ifneq ($(_PORT_WELL_FORMED),111111)
$(error PORT is unset, or four or five digits naming a port between 1024 and 65535 and never 4173, and nothing is printed or run until it is)
endif

_BUILD_RAW := $(value BUILD)
_BUILD_MEMBERS := auto always never
_BUILD_ONE_WORD := $(if $(filter 1,$(words $(_BUILD_RAW))),$(if $(subst $(strip $(_BUILD_RAW)),,$(_BUILD_RAW)),,1),)
_BUILD_IN_SET := $(if $(filter $(_BUILD_MEMBERS),$(_BUILD_RAW)),1,)
_BUILD_WELL_FORMED := $(_BUILD_ONE_WORD)$(_BUILD_IN_SET)

ifneq ($(_BUILD_WELL_FORMED),11)
$(error BUILD is not a build mode: it is auto, always or never, and nothing is printed or run until it is)
endif

_SITE_RAW := $(value SITE)
_SITE_WORDS := $(subst a, a ,$(subst b, b ,$(subst c, c ,$(subst d, d ,$(subst e, e ,$(_SITE_RAW))))))
_SITE_WORDS := $(subst f, f ,$(subst g, g ,$(subst h, h ,$(subst i, i ,$(subst j, j ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst k, k ,$(subst l, l ,$(subst m, m ,$(subst n, n ,$(subst o, o ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst p, p ,$(subst q, q ,$(subst r, r ,$(subst s, s ,$(subst t, t ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst u, u ,$(subst v, v ,$(subst w, w ,$(subst x, x ,$(subst y, y ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst z, z ,$(subst A, A ,$(subst B, B ,$(subst C, C ,$(subst D, D ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst E, E ,$(subst F, F ,$(subst G, G ,$(subst H, H ,$(subst I, I ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst J, J ,$(subst K, K ,$(subst L, L ,$(subst M, M ,$(subst N, N ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst O, O ,$(subst P, P ,$(subst Q, Q ,$(subst R, R ,$(subst S, S ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst T, T ,$(subst U, U ,$(subst V, V ,$(subst W, W ,$(subst X, X ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst Y, Y ,$(subst Z, Z ,$(subst 0, 0 ,$(subst 1, 1 ,$(subst 2, 2 ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst 3, 3 ,$(subst 4, 4 ,$(subst 5, 5 ,$(subst 6, 6 ,$(subst 7, 7 ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst 8, 8 ,$(subst 9, 9 ,$(subst _, _ ,$(subst ., . ,$(subst /, / ,$(_SITE_WORDS))))))
_SITE_WORDS := $(subst -, - ,$(_SITE_WORDS))
_SITE_BAD_CHARS := $(filter-out $(_SAFE_PATH_CHARS),$(_SITE_WORDS))
_SITE_ONE_WORD := $(if $(filter 1,$(words $(_SITE_RAW))),$(if $(subst $(strip $(_SITE_RAW)),,$(_SITE_RAW)),,1),)
_SITE_ALPHABET_OK := $(if $(strip $(_SITE_BAD_CHARS)),,1)
_SITE_NON_EMPTY := $(if $(strip $(_SITE_RAW)),1,)
_SITE_WELL_FORMED := $(_SITE_ONE_WORD)$(_SITE_ALPHABET_OK)$(_SITE_NON_EMPTY)

ifneq ($(_SITE_WELL_FORMED),111)
$(error SITE is one word of A-Z, a-z, 0-9, _ , . , / and - and nothing else, and not empty: no space, no quote, no dollar sign, no backtick, no ;, no & and no |, and nothing is printed or run until it is)
endif

_TLS_CERT_RAW := $(value TLS_CERT)
_TLS_CERT_WORDS := $(subst a, a ,$(subst b, b ,$(subst c, c ,$(subst d, d ,$(subst e, e ,$(_TLS_CERT_RAW))))))
_TLS_CERT_WORDS := $(subst f, f ,$(subst g, g ,$(subst h, h ,$(subst i, i ,$(subst j, j ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst k, k ,$(subst l, l ,$(subst m, m ,$(subst n, n ,$(subst o, o ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst p, p ,$(subst q, q ,$(subst r, r ,$(subst s, s ,$(subst t, t ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst u, u ,$(subst v, v ,$(subst w, w ,$(subst x, x ,$(subst y, y ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst z, z ,$(subst A, A ,$(subst B, B ,$(subst C, C ,$(subst D, D ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst E, E ,$(subst F, F ,$(subst G, G ,$(subst H, H ,$(subst I, I ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst J, J ,$(subst K, K ,$(subst L, L ,$(subst M, M ,$(subst N, N ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst O, O ,$(subst P, P ,$(subst Q, Q ,$(subst R, R ,$(subst S, S ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst T, T ,$(subst U, U ,$(subst V, V ,$(subst W, W ,$(subst X, X ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst Y, Y ,$(subst Z, Z ,$(subst 0, 0 ,$(subst 1, 1 ,$(subst 2, 2 ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst 3, 3 ,$(subst 4, 4 ,$(subst 5, 5 ,$(subst 6, 6 ,$(subst 7, 7 ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst 8, 8 ,$(subst 9, 9 ,$(subst _, _ ,$(subst ., . ,$(subst /, / ,$(_TLS_CERT_WORDS))))))
_TLS_CERT_WORDS := $(subst -, - ,$(_TLS_CERT_WORDS))
_TLS_CERT_BAD_CHARS := $(filter-out $(_SAFE_PATH_CHARS),$(_TLS_CERT_WORDS))
_TLS_CERT_ONE_WORD := $(if $(filter 1,$(words $(_TLS_CERT_RAW))),$(if $(subst $(strip $(_TLS_CERT_RAW)),,$(_TLS_CERT_RAW)),,1),)
_TLS_CERT_ALPHABET_OK := $(if $(strip $(_TLS_CERT_BAD_CHARS)),,1)
_TLS_CERT_WELL_FORMED := $(if $(strip $(_TLS_CERT_RAW)),$(_TLS_CERT_ONE_WORD)$(_TLS_CERT_ALPHABET_OK),$(if $(_TLS_CERT_RAW),,11))

ifneq ($(_TLS_CERT_WELL_FORMED),11)
$(error TLS_CERT is empty, or it is one word of A-Z, a-z, 0-9, _ , . , / and - and nothing else: no space, no quote, no dollar sign, no backtick, no ;, no & and no |, and nothing is printed or run until it is)
endif

_TLS_KEY_RAW := $(value TLS_KEY)
_TLS_KEY_WORDS := $(subst a, a ,$(subst b, b ,$(subst c, c ,$(subst d, d ,$(subst e, e ,$(_TLS_KEY_RAW))))))
_TLS_KEY_WORDS := $(subst f, f ,$(subst g, g ,$(subst h, h ,$(subst i, i ,$(subst j, j ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst k, k ,$(subst l, l ,$(subst m, m ,$(subst n, n ,$(subst o, o ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst p, p ,$(subst q, q ,$(subst r, r ,$(subst s, s ,$(subst t, t ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst u, u ,$(subst v, v ,$(subst w, w ,$(subst x, x ,$(subst y, y ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst z, z ,$(subst A, A ,$(subst B, B ,$(subst C, C ,$(subst D, D ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst E, E ,$(subst F, F ,$(subst G, G ,$(subst H, H ,$(subst I, I ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst J, J ,$(subst K, K ,$(subst L, L ,$(subst M, M ,$(subst N, N ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst O, O ,$(subst P, P ,$(subst Q, Q ,$(subst R, R ,$(subst S, S ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst T, T ,$(subst U, U ,$(subst V, V ,$(subst W, W ,$(subst X, X ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst Y, Y ,$(subst Z, Z ,$(subst 0, 0 ,$(subst 1, 1 ,$(subst 2, 2 ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst 3, 3 ,$(subst 4, 4 ,$(subst 5, 5 ,$(subst 6, 6 ,$(subst 7, 7 ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst 8, 8 ,$(subst 9, 9 ,$(subst _, _ ,$(subst ., . ,$(subst /, / ,$(_TLS_KEY_WORDS))))))
_TLS_KEY_WORDS := $(subst -, - ,$(_TLS_KEY_WORDS))
_TLS_KEY_BAD_CHARS := $(filter-out $(_SAFE_PATH_CHARS),$(_TLS_KEY_WORDS))
_TLS_KEY_ONE_WORD := $(if $(filter 1,$(words $(_TLS_KEY_RAW))),$(if $(subst $(strip $(_TLS_KEY_RAW)),,$(_TLS_KEY_RAW)),,1),)
_TLS_KEY_ALPHABET_OK := $(if $(strip $(_TLS_KEY_BAD_CHARS)),,1)
_TLS_KEY_WELL_FORMED := $(if $(strip $(_TLS_KEY_RAW)),$(_TLS_KEY_ONE_WORD)$(_TLS_KEY_ALPHABET_OK),$(if $(_TLS_KEY_RAW),,11))

ifneq ($(_TLS_KEY_WELL_FORMED),11)
$(error TLS_KEY is empty, or it is one word of A-Z, a-z, 0-9, _ , . , / and - and nothing else: no space, no quote, no dollar sign, no backtick, no ;, no & and no |, and nothing is printed or run until it is)
endif

_CACERT_RAW := $(value CACERT)
_CACERT_WORDS := $(subst a, a ,$(subst b, b ,$(subst c, c ,$(subst d, d ,$(subst e, e ,$(_CACERT_RAW))))))
_CACERT_WORDS := $(subst f, f ,$(subst g, g ,$(subst h, h ,$(subst i, i ,$(subst j, j ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst k, k ,$(subst l, l ,$(subst m, m ,$(subst n, n ,$(subst o, o ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst p, p ,$(subst q, q ,$(subst r, r ,$(subst s, s ,$(subst t, t ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst u, u ,$(subst v, v ,$(subst w, w ,$(subst x, x ,$(subst y, y ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst z, z ,$(subst A, A ,$(subst B, B ,$(subst C, C ,$(subst D, D ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst E, E ,$(subst F, F ,$(subst G, G ,$(subst H, H ,$(subst I, I ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst J, J ,$(subst K, K ,$(subst L, L ,$(subst M, M ,$(subst N, N ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst O, O ,$(subst P, P ,$(subst Q, Q ,$(subst R, R ,$(subst S, S ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst T, T ,$(subst U, U ,$(subst V, V ,$(subst W, W ,$(subst X, X ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst Y, Y ,$(subst Z, Z ,$(subst 0, 0 ,$(subst 1, 1 ,$(subst 2, 2 ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst 3, 3 ,$(subst 4, 4 ,$(subst 5, 5 ,$(subst 6, 6 ,$(subst 7, 7 ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst 8, 8 ,$(subst 9, 9 ,$(subst _, _ ,$(subst ., . ,$(subst /, / ,$(_CACERT_WORDS))))))
_CACERT_WORDS := $(subst -, - ,$(_CACERT_WORDS))
_CACERT_BAD_CHARS := $(filter-out $(_SAFE_PATH_CHARS),$(_CACERT_WORDS))
_CACERT_ONE_WORD := $(if $(filter 1,$(words $(_CACERT_RAW))),$(if $(subst $(strip $(_CACERT_RAW)),,$(_CACERT_RAW)),,1),)
_CACERT_ALPHABET_OK := $(if $(strip $(_CACERT_BAD_CHARS)),,1)
_CACERT_WELL_FORMED := $(if $(strip $(_CACERT_RAW)),$(_CACERT_ONE_WORD)$(_CACERT_ALPHABET_OK),$(if $(_CACERT_RAW),,11))

ifneq ($(_CACERT_WELL_FORMED),11)
$(error CACERT is empty, or it is one word of A-Z, a-z, 0-9, _ , . , / and - and nothing else: no space, no quote, no dollar sign, no backtick, no ;, no & and no |, and nothing is printed or run until it is)
endif

_PYTHON_RAW := $(value PYTHON)
_PYTHON_WORDS := $(subst a, a ,$(subst b, b ,$(subst c, c ,$(subst d, d ,$(subst e, e ,$(_PYTHON_RAW))))))
_PYTHON_WORDS := $(subst f, f ,$(subst g, g ,$(subst h, h ,$(subst i, i ,$(subst j, j ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst k, k ,$(subst l, l ,$(subst m, m ,$(subst n, n ,$(subst o, o ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst p, p ,$(subst q, q ,$(subst r, r ,$(subst s, s ,$(subst t, t ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst u, u ,$(subst v, v ,$(subst w, w ,$(subst x, x ,$(subst y, y ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst z, z ,$(subst A, A ,$(subst B, B ,$(subst C, C ,$(subst D, D ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst E, E ,$(subst F, F ,$(subst G, G ,$(subst H, H ,$(subst I, I ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst J, J ,$(subst K, K ,$(subst L, L ,$(subst M, M ,$(subst N, N ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst O, O ,$(subst P, P ,$(subst Q, Q ,$(subst R, R ,$(subst S, S ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst T, T ,$(subst U, U ,$(subst V, V ,$(subst W, W ,$(subst X, X ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst Y, Y ,$(subst Z, Z ,$(subst 0, 0 ,$(subst 1, 1 ,$(subst 2, 2 ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst 3, 3 ,$(subst 4, 4 ,$(subst 5, 5 ,$(subst 6, 6 ,$(subst 7, 7 ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst 8, 8 ,$(subst 9, 9 ,$(subst _, _ ,$(subst ., . ,$(subst /, / ,$(_PYTHON_WORDS))))))
_PYTHON_WORDS := $(subst -, - ,$(_PYTHON_WORDS))
_PYTHON_BAD_CHARS := $(filter-out $(_SAFE_PATH_CHARS),$(_PYTHON_WORDS))
_PYTHON_ONE_WORD := $(if $(filter 1,$(words $(_PYTHON_RAW))),$(if $(subst $(strip $(_PYTHON_RAW)),,$(_PYTHON_RAW)),,1),)
_PYTHON_ALPHABET_OK := $(if $(strip $(_PYTHON_BAD_CHARS)),,1)
_PYTHON_NON_EMPTY := $(if $(strip $(_PYTHON_RAW)),1,)
_PYTHON_WELL_FORMED := $(_PYTHON_ONE_WORD)$(_PYTHON_ALPHABET_OK)$(_PYTHON_NON_EMPTY)

ifneq ($(_PYTHON_WELL_FORMED),111)
$(error PYTHON is one word of A-Z, a-z, 0-9, _ , . , / and - and nothing else, and not empty: no space, no quote, no dollar sign, no backtick, no ;, no & and no |, and nothing is printed or run until it is)
endif

.PHONY: local-docs-up local-docs-down local-docs-status

local-docs-up:
	$(SERVE_LOCAL) --lane "$(value LANE)" --up --host "$(value HOST)" --port "$(value PORT)" --site "$(value SITE)" --build "$(value BUILD)" --tls-cert "$(value TLS_CERT)" --tls-key "$(value TLS_KEY)" --cacert "$(value CACERT)"

local-docs-down:
	$(SERVE_LOCAL) --lane "$(value LANE)" --down

local-docs-status:
	$(SERVE_LOCAL) --lane "$(value LANE)" --status
