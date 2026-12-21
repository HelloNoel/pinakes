# The pinakes specification

**Version:** 1 (draft)

This document defines the **pinakes** format: a YAML file (`pinakes.yaml`) that
describes a hierarchical, navigable view of a documentation corpus hosted in one
or more git repositories.

The intent is to let documentation authors publish a single, vendor-neutral
description of _which repositories an LLM is allowed to read_, _which documents
should be presented for navigation_, and _how it should drill into them_. A
repository referenced by a registry or entry is the read-access boundary; `doc`
entries curate navigation and are not a per-file allow-list. Any conforming
runtime (MCP server, library, agent harness, …) can act on that description
without coupling to a specific implementation.

The keywords MUST, MUST NOT, SHOULD, SHOULD NOT, and MAY in this document are to
be interpreted as in [RFC 2119].

[RFC 2119]: https://datatracker.ietf.org/doc/html/rfc2119

---

## 1. Overview

A pinakes **index** is a YAML document containing a header, an optional command
policy, and an ordered list of **entries**. Each entry is one of four kinds:

- `doc` — a leaf text file the consumer is allowed to read
- `index` — a child pinakes index (same repo or another)
- `merge` — inline another index's entries here
- `command` — a policy-controlled command (RAG, ripgrep, custom retriever)

Indexes form a directed graph rooted at a single index file. Cycles MUST be
detected and rejected.

A **registry** maps names → root indexes; this is how a runtime knows which
indexes exist and where to fetch them from.

---

## 2. File format

### 2.1 Encoding

Indexes MUST be valid UTF-8 YAML 1.2. The conventional filename is
`pinakes.yaml`, but consumers MUST NOT rely on the filename — the path is
specified by whatever points at it (the registry, or a parent `index` / `merge`
entry).

### 2.2 Top-level shape

```yaml
version: 1 # REQUIRED. Spec major version.
name: my-project # REQUIRED. Human-readable label.
description: "Internal docs" # OPTIONAL. One-line summary for LLM consumption.

command_policy: # OPTIONAL. See §6.
  allow: "^rg .* docs/"
  timeout_secs: 10

entries: # REQUIRED. Ordered list. May be empty.
  - id: getting-started
    name: Getting started
    kind: doc
    path: docs/getting-started.md
```

A consumer that encounters an unknown top-level field MUST reject the file.
(This is intentionally strict: typos in author intent should fail loudly rather
than silently.) A consumer MUST also reject a mapping that contains the same key
twice, in an index or a registry, rather than keeping either value.

### 2.3 Versioning

The top-level `version:` is the spec's major format version, independent of
implementation release numbers. Consumers MUST reject an unrecognized version.

Before finalization, a reviewed revision MAY change accepted syntax or semantics
while retaining the format version. Each published revision must have a stable
identifier and a [changelog entry](CHANGELOG.md) recording compatibility effects
and supporting-consumer requirements. It should be available through an
immutable repository commit or tag. Producers using new features should state
the required revision; the format version alone does not identify it. Because
consumers reject unknown fields, an index has no field for this: state the
revision outside the index file (documentation or release notes), and write
explicit values for any field whose default a revision changed.

After finalization, incompatible changes require a new major format version.
Editorial clarifications that change neither accepted inputs nor meaning do not
change the format version. Finalization requires at least one independent
implementation alongside the reference implementation.

Consumers MUST reject unknown fields and entry kinds. Adding an optional field
does not make it readable by an older strict consumer.

### 2.4 Scalar constraints

Index names, explicit entry IDs, non-merge entry names, repository URLs, paths,
and supplied `allow`, `branch`, `tag`, and `token_env` strings MUST be nonempty.
Optional fields MUST be omitted rather than set to YAML null. A derived ID MUST
be nonempty; provide an explicit ID when the name has no alphanumeric
characters. `timeout_secs` MUST be a positive integer. `argv` MUST contain at
least one string and its first element (the executable) MUST be nonempty; later
arguments may be empty. Each success exit code MUST be an integer from 0
through 255.

---

## 3. Entries

Each entry is a YAML mapping with these common fields:

| Field         | Type   |         Required          | Notes                                                                |
| ------------- | ------ | :-----------------------: | -------------------------------------------------------------------- |
| `kind`        | string |            yes            | One of `doc`, `index`, `merge`, `command`.                           |
| `id`          | string |            no             | Stable identifier; auto-generated from `name` if omitted (see §3.1). |
| `name`        | string | yes (doc, index, command) | Human-readable label.                                                |
| `description` | string |            no             | One-line summary the LLM uses to choose.                             |
| `repo`        | object |            no             | Override the enclosing index's repo for this entry only (see §4).    |

Kind-specific fields are defined in §3.2–3.5.

### 3.1 IDs and slugification

`id` MUST be unique among siblings within a single index level (after any
`merge` entries are flattened — see §3.4).

When `id` is omitted, consumers MUST derive it from `name` by:

1. Lowercasing each alphanumeric character independently. A code point is
   alphanumeric if it has the Unicode `Alphabetic` property or a `Numeric_Type`
   other than `None` (Rust's `char::is_alphanumeric`). This is broader than the
   General_Category letters and numbers: it includes some combining marks (such
   as U+0345) and symbols (such as circled letters), which Python's
   `str.isalnum` excludes. Lowercase with the Unicode default (full) lowercase
   mapping and no context rules. Every code point of the mapping is kept, so `İ`
   yields `i` followed by U+0307, and a final `Σ` yields `σ`, not `ς`. Consumers
   use their own Unicode version; authors who need stable IDs across versions or
   consumers SHOULD set `id`. Expected results for edge cases are in
   [`tests/slugify.json`](./tests/slugify.json).
2. Replacing every other character with `-`.
3. Trimming leading/trailing `-`.

Two entries that slugify to the same value at the same level constitute a
duplicate-id error.

### 3.2 `doc` entries

```yaml
- id: getting-started
  name: Getting started
  kind: doc
  description: "Install + first run"
  path: docs/getting-started.md
  repo: { ... } # OPTIONAL, see §4
```

| Field  | Type   | Required | Notes                                    |
| ------ | ------ | :------: | ---------------------------------------- |
| `path` | string |   yes    | Repo-relative path to a UTF-8 text file. |

Once a registry or entry references a repository, consumers MAY expose reads of
other UTF-8 files beneath that repository's checkout root. A `doc` entry is a
curated navigation leaf, not a file-access allow-list.

Consumers MUST canonicalize `path` and verify it stays within the entry's repo
root. Path-traversal attempts (`..`, absolute paths, symlink escapes) MUST be
rejected.

Consumers MUST NOT expose Git administrative data. Any read whose path has a
component named `.git` (compared case-insensitively), or that resolves through a
symlink to one, MUST be rejected. A checkout's `.git` holds remote URLs, which
can embed credentials, and consumer-specific configuration; it is not
documentation.

### 3.3 `index` entries

```yaml
- id: api
  name: API reference
  kind: index
  description: "REST endpoints"
  path: docs/api/pinakes.yaml
  repo: { ... } # OPTIONAL
```

| Field  | Type   | Required | Notes                                         |
| ------ | ------ | :------: | --------------------------------------------- |
| `path` | string |   yes    | Repo-relative path to another `pinakes.yaml`. |

Following an `index` entry produces a new index level. Consumers SHOULD NOT
eagerly load child indexes during ordinary navigation — load on demand when
descending into them. Bounded metadata discovery or an explicit
cache-preparation operation MAY preload child indexes without eagerly acquiring
every referenced document or command repository.

### 3.4 `merge` entries

Merge entries accept only `kind`, `path`, `prefix`, and `repo`. The common `id`,
`name`, and `description` fields apply only to doc, index, and command entries.

```yaml
- kind: merge
  path: docs/api/pinakes.yaml
  prefix: "api-" # OPTIONAL
  repo: { ... } # OPTIONAL
```

| Field    | Type   | Required | Notes                                         |
| -------- | ------ | :------: | --------------------------------------------- |
| `path`   | string |   yes    | Repo-relative path to another `pinakes.yaml`. |
| `prefix` | string |    no    | String prepended to each merged entry's `id`. |

A `merge` entry is **flattened** at load time: the target index's entries appear
in this index's level as if written here. `merge` entries do not themselves have
an `id` or appear in a consumer's view of the parent.

If `prefix` is set, every merged entry's `id` becomes `prefix + original_id`.
This disambiguates when a parent merges multiple sibling indexes. When a merged
index itself merges another, prefixes compose outermost first: the outer prefix,
then the inner prefix, then the original `id`.

A merged index's `command_policy` applies to the entries it contributes, in
addition to the policies of the merging index and its ancestors (§6). It does
not apply to the merging index's other entries.

Cycle detection: implementations MUST track repository identity (URL and Git
reference) and normalized index path along the active ancestry. They MUST reject
any `merge` or `index` target already in that ancestry, including ancestry
carried through a merge and retained across lazy index descents. Different Git
references are distinct identities. Reusing an index in separate sibling
branches is allowed.

### 3.5 `command` entries

```yaml
- id: search
  name: Full-text search
  kind: command
  description: "Substring search over docs/. Pass a query."
  argv: ["rg", "--max-count", "20", "--", "{query}", "docs/"]
  success_exit_codes: [0, 1] # OPTIONAL
  repo: { ... } # OPTIONAL
```

| Field                | Type             | Required | Notes                                                                         |
| -------------------- | ---------------- | :------: | ----------------------------------------------------------------------------- |
| `argv`               | array of string  |   yes    | Argv vector. The token `{query}` is substituted with caller input (see §6.1). |
| `success_exit_codes` | array of integer |    no    | Exit codes treated as success. Defaults to `[0]`.                             |

Commands MUST be executed under the policy chain defined in §6, with the working
directory set to the entry's repo root. They MUST be invoked directly via the OS
process API (e.g. `execve`); consumers MUST NOT pass `argv` through a shell.

---

## 4. Cross-repository references

Any entry MAY include a `repo` object overriding the repository in which its
`path` (or `argv`'s working directory) is resolved:

```yaml
repo:
  url: https://example.com/org/repo.git # REQUIRED
  branch: main # one of branch / tag / commit, OPTIONAL
  tag: v1.2.3
  commit: 0123abcd...
  token_env: PROJECT_TOKEN # OPTIONAL — see §7
  submodules: false # OPTIONAL, default false
```

| Field        | Type   | Required | Notes                                                                                                                                                                                                                    |
| ------------ | ------ | :------: | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `url`        | string |   yes    | Git URL. SSH (`git@host:org/repo.git` or `ssh://`), HTTPS, and `file://` are valid.                                                                                                                                      |
| `branch`     | string |    no    | Branch name. Mutually exclusive with `tag` and `commit`.                                                                                                                                                                 |
| `tag`        | string |    no    | Tag name.                                                                                                                                                                                                                |
| `commit`     | string |    no    | Full SHA-1 (40 characters) or SHA-256 (64 characters) commit ID, or an unambiguous prefix of at least 7 characters. The target repository determines the object format. **Pinned commits MUST never be auto-refreshed.** |
| `token_env`  | string |    no    | Environment variable name to read an auth token from. In an index this is a request authorized under §7.                                                                                                                 |
| `submodules` | bool   |    no    | Whether to recursively initialize submodules on clone or refresh. Default `false`.                                                                                                                                       |

A `file://` URL names a repository on the consumer's machine. An index is
authored by a third party, so a consumer MUST NOT read a local repository named
only by an index. It MUST authorize each local repository through its own
configuration, for example a registry root or an explicit allowlist, and MUST
apply the same rule to local submodule remotes at every nesting depth, before
acquiring each. An unauthorized reference MUST be an error for the affected
entry. This specification defines no index field that grants this authorization.

When `submodules` is omitted from a repository reference, consumers MUST treat
it as `false`. This applies to both entry-level references and registry roots.
Consumers MUST NOT initialize or refresh submodules for a reference with
`submodules: false`; with `submodules: true`, consumers MUST initialize and
refresh them recursively as needed for that reference. A missing submodule file
MUST NOT implicitly enable submodule acquisition.

If `repo` is omitted, the entry uses the enclosing index's repo. If no parent
has a repo (e.g. a hand-written root index loaded from a local file), the
consumer SHOULD reject the index.

A `commit` value MUST contain 7–64 hexadecimal characters. Its maximum valid
length is determined by the target repository's object format: 40 for SHA-1, 64
for SHA-256. Consumers MUST reject a pin that is too long for that repository or
uses an unsupported object format. No additional hash-algorithm field is
required. JSON Schema checks the shared syntactic range; consumers MUST also
perform these repository-aware checks.

Commit prefixes MUST identify exactly one object, and that object MUST be a
commit. Missing or ambiguous prefixes and non-commit objects MUST be rejected; a
hexadecimal branch or tag name MUST NOT take precedence over an object-ID
prefix. Full IDs are recommended for published indexes. Consumers MUST acquire
sufficient history (or fetch the requested object) to resolve a pin before
serving content. Once resolved, a cached pin MUST retain that exact commit ID;
later object acquisition MUST NOT reinterpret the prefix as a different commit.

### 4.1 Path semantics

Within a single repo, all `path:` fields are **repo-root relative**. When an
entry has its own `repo:`, `path:` is relative to **that** repo's root, not the
parent's.

### 4.2 Refresh policy

Consumers MUST treat acquired repositories as long-lived caches. They SHOULD
re-fetch mutable references on a configurable interval (lazy refresh is allowed;
no background scheduler is required).

A pinned `commit:` MUST NOT advance or be re-resolved automatically, including
during a forced cache update. Consumers MAY retrieve missing objects needed to
serve the already resolved commit. Such acquisition must preserve that commit
identity; it is not permission to refresh a moving branch in place of the pin.

Selective object acquisition and checkout are implementation choices. A file's
absence from a partial checkout alone MUST NOT be treated as absence from the
selected revision. Serving files and executing supported commands MUST preserve
repository-root path semantics, the selected revision, and required submodule
content. This specification does not mandate a physical cache layout or MCP
freshness/snapshot API.

---

## 5. Registry

A **registry** is a separate file that maps names to top-level pinakes indexes.
It is consumer-side configuration; the spec defines the format so registries are
portable across implementations.

```yaml
indexes:
  rust-stdlib:
    description: "Rust standard library docs"
    repo:
      url: https://github.com/rust-lang/rust.git
      branch: master
    path: docs/pinakes.yaml
    refresh: 24h # OPTIONAL, see below

  internal:
    repo:
      url: git@github.example.com:platform/docs.git
      branch: main
      token_env: PLATFORM_DOCS_TOKEN
    path: pinakes.yaml
    refresh: never
```

| Registry-entry field | Type   | Required | Notes                                                                                                                                                 |
| -------------------- | ------ | :------: | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `repo`               | object |   yes    | Same shape as §4.                                                                                                                                     |
| `path`               | string |   yes    | Path to the root index inside that repo.                                                                                                              |
| `description`        | string |    no    | One-line summary the consumer may surface.                                                                                                            |
| `refresh`            | string |    no    | Either `never` or a duration string (`5m`, `1h`, `24h`, …). Overrides the consumer default throughout the index tree and all referenced repositories. |

Registry **keys** are the names a consumer (or LLM) uses to address an index.
They MUST be unique within a registry. Consumers MUST reject unknown fields in a
registry, its entries, and their `repo` objects, as for indexes.

Registry mappings MUST contain at least one index. Names MUST match
`^[A-Za-z0-9][A-Za-z0-9_-]*$`. Refresh strings are case-insensitive `never` or
durations accepted by the humantime 2.x grammar (including compound durations).
A zero duration disables automatic refresh. Duration parsing and other semantic
constraints require consumer validation in addition to JSON Schema validation.

---

## 6. Command policy

Commands run under a **policy chain**: a list of constraints accumulated
top-down from the root index to the leaf entry.

A `command_policy` block at any index level looks like:

```yaml
command_policy:
  allow: "^rg( -[A-Za-z]+)*( --[A-Za-z-]+(=[^ ]+)?)* [^;&|`$]+$"
  timeout_secs: 10
```

| Field          | Type           | Required | Notes                       |
| -------------- | -------------- | :------: | --------------------------- |
| `allow`        | string (regex) |    no    | A portable regex; see §6.1. |
| `timeout_secs` | integer        |    no    | Wall-clock seconds.         |

### 6.1 Allow regex (intersect-only)

For portable policies, consumers MUST support literals, `.`, `^`, `$`, bracket
classes and negated classes, grouping, alternation, and the quantifiers `?`,
`*`, `+`, `{m}`, `{m,}`, and `{m,n}`. Matching is case-sensitive on Unicode
scalar values; `.` excludes newline, anchors refer to the whole string, and
named POSIX classes such as `[[:alpha:]]` use ASCII definitions. Matching
searches for a substring unless the author adds anchors. Consumers MUST reject
unsupported syntax. Additional engine syntax MAY be supported, but authors using
it sacrifice portability; shorthand classes such as `\w` and look-around are
outside this portable subset.

The flattened `argv` (joined by single spaces) MUST match every `allow` regex on
the chain — root and every parent down to the entry. **Children narrow but never
widen.** An empty chain (no `allow` anywhere) means **deny all**.

`{query}` substitution happens **before** the regex check: the post-substitution
argv is what gets matched. This is intentional — a malicious query can't bypass
the allowlist.

`{query}` is substituted **into argv elements**, never via a shell.
Implementations MUST NOT invoke a shell to expand it.

### 6.2 Timeout

The chain's effective timeout is the **deepest supplied** `timeout_secs` on the
chain (a child's value takes precedence over the parent's). If no level sets a
timeout, implementations SHOULD apply a sane default (reference implementation:
30 seconds). Only `allow` is intersect-only: a deeper `timeout_secs` may exceed
an ancestor's. Consumers MAY enforce their own upper bound.

The timeout covers process execution and collection of both output streams,
including pipes held by descendants. On timeout consumers MUST stop waiting and
terminate the command, and SHOULD terminate its remaining descendants.

### 6.3 Exit codes

By default, exit code `0` is success and any other code is failure. An entry MAY
set `success_exit_codes: [0, 1]` (e.g. for grep-family tools where exit 1 means
"no matches").

### 6.4 Output

Consumers SHOULD bound retained stdout and stderr while continuing to drain both
streams. Truncation MUST preserve valid UTF-8 and MUST NOT panic on a character
boundary. Error diagnostics SHOULD have the same bounded-output treatment.

Implementations SHOULD truncate command stdout to a reasonable cap (reference
implementation: 256 KiB). The truncation point and behavior (suffix, error, …)
is implementation-defined; this is not part of the spec because it depends on
the consumer's transport.

### 6.5 Execution trust

Command policy is not an operating-system sandbox. A working directory does not
confine filesystem access, and direct process execution does not restrict a
program's network access, environment, or privileges. A consumer enabling
commands for a registry trusts the registered index and the command definitions
and policies in its referenced indexes, including future updates. Operators MUST
either trust those authors or enforce their own execution authorization and OS
isolation. Consumers MAY disable execution while still exposing command
metadata.

Query arguments MUST be separated from program options using the program's
option terminator (for ripgrep, `--` before `{query}`) or an equivalent explicit
pattern argument. Direct execution prevents shell expansion, not command-line
option injection. An allow regex operates on the joined string and cannot prove
argument boundaries or that the selected program is safe.

---

## 7. Authentication

A consumer fetching repos MUST resolve credentials in the following order,
stopping at the first match:

1. The entry's `repo.token_env`, if set and authorized (see below). The variable
   must be present in the environment; absence is an error, not a fallback.
2. A consumer-side host map (typically a separate config file) keyed by the
   URL's host. SSH URLs (`git@host:org/repo.git`) parse `host` from the part
   before `:`; `ssh://[user@]host[:port]/path` URLs use the authority's host.
3. The consumer's ordinary SSH authentication (for example an SSH agent), for
   SSH URLs of either form.

`file://` URLs require no auth and MUST skip resolution entirely.

A `token_env` in an index is a **request**, not an authorization. Indexes are
authored by third parties and choose the repository URLs they reference, so a
consumer MUST NOT send the value of an environment variable to a host unless the
consumer's own configuration authorizes that (host, variable) pair. A registry
entry's `repo.token_env` and a host-map entry authorize their own pairs; the
host and the variable must both match. An unauthorized request MUST be an error
for the affected entry, reported before the variable is read or any network
access occurs. It MUST NOT fall back to unauthenticated access or to a different
credential.

A consumer MUST NOT send credentials it selects or supplies (the sources above,
and credential helpers it enables) over an unencrypted transport such as
`http://`, including after a redirect from an encrypted one, unless its own
configuration explicitly allows that repository. Loopback addresses MAY be
exempt. Such an allowance MUST NOT be expressible in an index; this
specification defines no field for it. Credentials that the underlying transport
obtains from ambient configuration the consumer does not control (for example a
`.netrc` file or globally configured request headers) are outside this
requirement; consumers SHOULD disable or scope them where the transport allows.

The host map's exact file location and shape is consumer-side configuration and
not normative. A reference shape:

```yaml
hosts:
  github.com:
    token_env: GITHUB_TOKEN
  gitlab.example.com:
    token_env: GITLAB_TOKEN
    username: oauth2
```

Submodule remotes MUST be authenticated against the same host map; relative URLs
MUST first be resolved against the parent remote. Missing explicitly configured
credentials MUST be errors, including during submodule initialization. When no
explicit credentials match, consumers MAY use system credential helpers.

---

## 8. Conformance

A **conforming consumer** MUST:

- Reject indexes whose `version:` it does not recognize.
- Reject indexes with unknown top-level or entry-level fields.
- Reject duplicate mapping keys, explicit nulls, and duplicate sibling IDs after
  `merge` flattening.
- Detect `merge`/`index` cycles.
- Enforce path-traversal protection on all `path:` fields.
- Enforce the intersect-only command policy chain.
- Treat pinned `commit:` refs as immutable.
- Skip auth resolution for `file://` URLs.
- Send an environment-variable credential only for a (host, variable) pair that
  its own configuration authorizes, never one named only by an index.
- Refuse to send credentials it selects or supplies over an unencrypted
  transport unless its own configuration allows that repository.
- Reject reads of Git administrative data (a `.git` path component, including
  through symlinks).
- Read a local `file://` repository only if its own configuration authorizes it,
  never one named only by an index.

A conforming consumer MAY:

- Skip support for `command` entries entirely (in which case it MUST surface
  them as inert metadata, not omit them).
- Cache parsed indexes in memory between requests.
- Apply per-implementation defaults (timeouts, output caps, refresh intervals)
  that this spec leaves unspecified.

A conforming consumer MUST NOT:

- Execute `command` entries via a shell.
- Advance or automatically re-resolve pinned `commit:` refs.
- Allow children to widen any parent's `allow` regex.

A test corpus for conformance lives at [`examples/`](./examples/). It is
informative, not normative — implementations are free to add their own fixtures.

---

## 9. Open questions

The following are deliberately unspecified in version 1 and are candidates for a
future revision:

- **Internationalization.** `name` and `description` are single strings. A
  future version may add a localized form.
- **Schema evolution.** No `extends:` mechanism for sharing common definitions
  across indexes; `merge` is a coarser tool.
- **Telemetry / observability.** No spec-mandated logging or metrics.
- **Signing.** No mechanism for a consumer to verify an index hasn't been
  tampered with in transit.

Feedback on any of these is welcome — open an issue or PR.
