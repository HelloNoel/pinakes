# Changelog

All notable changes to the Pinakes specification are recorded here, including
revision compatibility and supporting-consumer requirements. See the
[versioning policy](SPEC.md#23-versioning).

## [Unreleased]

### Editorial clarifications (no new revision)

These resolve ambiguities without changing accepted inputs or their intended
meaning. The first five record what the reference implementation already does.

- Reject duplicate mapping keys and unknown registry fields normatively (§2.2,
  §5); both were already implied by YAML 1.2 and the registry schema. Add them,
  explicit nulls and duplicate IDs to the §8 conformance list.
- Specify slugification as per-code-point full lowercase mapping with no context
  rules, keeping every produced code point, and define "alphanumeric" by the
  Unicode `Alphabetic` and `Numeric_Type` properties, with shared expected
  results in `tests/slugify.json` (§3.1).
- State that merge prefixes compose outermost first, and that a merged index's
  `command_policy` applies to its own merged entries in addition to ancestors'
  (§3.4).
- State that only `allow` is intersect-only and a deeper `timeout_secs` may be
  larger (§6.2).
- Clarify that `ssh://` repository URLs are valid, how their host is read, and
  that ordinary SSH authentication applies to both SSH URL forms (§4, §7).
- State that a revision is declared outside the index, since unknown fields are
  rejected (§2.3), and remove an implementation-specific sentence from §6.1.

### 2026-12-21

- Clarify that an index's `repo.token_env` is a request, not an authorization.
  Consumers MUST send an environment variable's value only to a host the
  consumer's own configuration (registry entry or host map) pairs with that
  variable. Unauthorized requests fail the affected entry before any variable is
  read or network access occurs. Add the corresponding conformance requirement.
- Require consumers to refuse the credentials they select or supply (including
  credential helpers they enable) over unencrypted transports unless
  consumer-side configuration allows the repository. No index field is added, so
  an index cannot grant the allowance. Ambient transport credentials such as
  `.netrc` or global request headers are outside the requirement; consumers
  SHOULD disable or scope them.
- Require consumers to reject reads of Git administrative data (a `.git` path
  component, including through symlinks), which can hold credentialed remote
  URLs.
- Require consumers to authorize `file://` repositories (and local submodule
  remotes) through their own configuration rather than trusting an index that
  names them. No index field is added.
- Rationale: previously an index fetched from a registry could name any
  environment variable and any server URL, sending the value to that server.
- Compatibility: `version: 1` and accepted syntax are unchanged. Indexes that
  rely on `token_env` for cross-repository references to private hosts keep
  working only where the consumer also maps that host and variable. This narrows
  previously permitted behavior and is a security fix; consumers that honor
  index-authored `token_env` do not conform to this revision.
- AIexandria releases through v0.6.0 do not implement this revision.

### 2026-11-02

- Change the default for omitted `repo.submodules` to `false` in indexes and
  registries. Submodule initialization and refresh now require explicit `true`.
- Compatibility: `version: 1` and accepted syntax are unchanged, but references
  omitting this field change meaning. Existing indexes that rely on nested
  documentation must add `submodules: true` before adopting this revision.
  Explicit boolean values retain their meaning.
- Producers supporting consumers on both sides of this revision should emit an
  explicit boolean. Otherwise, state the required draft revision; format version
  alone does not identify the default.
- AIexandria v0.4.0 is the first release implementing this revision. Releases
  through v0.3.0 use the previous default. This revision does not finalize v1.

### 2026-10-30

- Add SHA-256 commit IDs and unambiguous prefixes in both indexes and
  registries. Retain existing SHA-1 semantics; validate pin length against the
  actual Git object format, not just the shared schema range.
- Require cached prefixes to retain their resolved commit. Permit missing-object
  acquisition at that fixed revision, including during a forced cache update.
- Clarify selective acquisition and bounded metadata prefetching without adding
  fields, entry kinds, or consumer-specific APIs.
- Align the versioning policy for revisions before and after finalization.
  Unknown fields, kinds, and versions remain errors.
- Compatibility: the format remains `version: 1` and existing SHA-1 documents
  remain valid. SHA-256 pins require a consumer implementing this revision.
  AIexandria v0.4.0 is the first release supporting this revision; releases
  through v0.3.0 do not support it.

### 2026-10-29 — Documentation and validation

- Add an implementation guide and conformance checklist.
- Clarify how unknown fields and kinds make additions incompatible with v1.
- Publish canonical schema URLs and run shared validation in GitHub Actions.

## [1.0-draft] — 2026-06-04

Initial draft. Defines:

- Top-level shape (`version`, `name`, `description`, `command_policy`,
  `entries`)
- Four entry kinds: `doc`, `index`, `merge`, `command`
- Cross-repo `repo:` overrides with `branch` / `tag` / `commit` and submodule
  support
- Registry format mapping names to root indexes
- Intersect-only command policy chain with `{query}` argv substitution
- Auth resolution order (`token_env` → host map → SSH agent)
- Conformance requirements
