# Orvienm Polaris

Orvienm Polaris is the public Source-Access Alpha distribution of **Orvienm**, a
deterministic structure-as-code CLI.

You declare a directory structure in YAML. Orvienm validates it, shows you what
it would change, creates what is missing, and verifies the result. Same input,
same output. Nothing is created that you did not declare, and nothing is ever
deleted.

Homepage: [orvienm.ai](https://orvienm.ai)

---

## Alpha status

This is an Alpha, distributed as source. It is usable and tested — the suite
that ships in `tests/` runs against exactly the code in this repository — but
the CLI surface and exit-code contracts may still change between versions.

There is **no package-index release and no binary**. You install from this
source checkout, and `pip install orvienm` will not resolve.

---

## What Orvienm does

Orvienm turns a declaration like this:

```yaml
version: 1

structure:
  name: platform
  directories:
    - core
    - governance
    - products
```

into exactly those directories, and then keeps checking that they are still
there.

It is deliberately narrow. It creates directories, records a fingerprint of the
specification it acted on, and reports. It does not delete, does not rename,
does not move files, and does not modify anything you did not declare.

### The lifecycle

| Step | Command | What it does |
| --- | --- | --- |
| **Define** | `orvienm init <name>` | Writes a specification declaring a managed root |
| **Validate** | `orvienm validate <file>` | Checks the specification without touching the filesystem |
| **Plan** | `orvienm plan [file]` | Shows what would be created, kept, or is undeclared |
| **Apply** | `orvienm apply [file]` | Creates what is missing. Additive only |
| **Verify** | `orvienm verify <file>` | Confirms every declared directory exists |

---

## Requirements

- Python 3.10 or newer
- Two dependencies, installed automatically: `pyyaml` and `colorama`

---

## Installation

### Windows (PowerShell)

```powershell
git clone https://github.com/kw13j1qs0/orvienm-polaris.git
cd orvienm-polaris
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
orvienm --version
```

### macOS / Linux

```bash
git clone https://github.com/kw13j1qs0/orvienm-polaris.git
cd orvienm-polaris
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
orvienm --version
```

Expected output:

```
Orvienm v0.3.0
```

For development, install in editable mode with `python -m pip install -e .` and
run the suite with `pytest`.

---

## Quick start

Work in a new directory — Orvienm creates its structure *beneath* wherever you
run it.

```bash
mkdir workspace && cd workspace
orvienm init platform
```

`init` writes `.orvienm.yaml` in the current directory and **creates nothing
else**. Creating directories is `apply`'s job, and only `apply`'s:

```yaml
version: 1
structure:
  name: platform
  directories:
  - core
  - governance
  - products
```

Check it, preview it, then create it:

```bash
orvienm validate .orvienm.yaml
orvienm plan
orvienm apply
```

Plan prints what is about to happen, and apply does it:

```
+ create platform/
  + create core/
  + create governance/
  + create products/

Plan Summary
--------------------
Create:     4
Keep:       0
Undeclared: 0
```

You now have `workspace/platform/{core,governance,products}`. Run `plan` again
and it reports `Create: 0` — the workspace has converged.

Then inspect it:

```bash
orvienm verify .orvienm.yaml
orvienm status .orvienm.yaml
orvienm doctor .orvienm.yaml --strict
```

---

## Where the structure is created

`structure.name` names a directory created **beneath the directory the command
runs in**. A specification at `workspace/.orvienm.yaml` declaring
`structure.name: platform` governs `workspace/platform/`, and every command —
`plan`, `apply`, `verify`, `doctor`, `status`, `policy`, `graph` — resolves it
the same way.

Two commands write a specification for you, and they differ in where they put
it:

```bash
# init declares a root beneath the directory you are standing in.
mkdir workspace && cd workspace
orvienm init platform          # writes workspace/.orvienm.yaml, declares workspace/platform/
orvienm apply                  # creates workspace/platform/{core,governance,products}

# new scaffolds a directory that already contains its specification.
orvienm new demo               # writes demo/.orvienm.yaml and demo/{core,governance,products}
orvienm plan demo/.orvienm.yaml   # run this from the parent of demo/, not from inside it
```

Both take a required name. With `new`, run the lifecycle commands from the
directory that *contains* the scaffolded project — running them from inside it
would resolve `structure.name` again and declare a second nested root.

Nested entries work and bring their parents with them. Declaring
`services/api/handlers` creates `services`, `services/api` and
`services/api/handlers`, and `plan`, `verify` and `doctor` all reason over that
full set.

---

## How apply behaves

Apply is additive and conservative.

- If the root does not exist, it creates the root and every declared directory
  inside it, including the intermediates a nested entry implies.
- If the root already exists, it creates the declared directories that are
  missing and leaves everything else untouched.
- Directories and files that are **not** declared are never removed, never
  overwritten, and never reported as deletions. `plan` lists them as
  `? undeclared` so you can see them; that is all.
- Applying the same specification twice changes nothing the second time.

A declared directory is satisfied only by a directory. If a regular file
already occupies a declared path, apply names it, creates **nothing at all**,
and exits 2 — the file is never opened, moved or removed:

```
Error while creating structure:
A file already occupies a path the specification declares as a
directory. Nothing was created, moved or removed:
  - platform/data
```

---

## Drift and `.orv.lock`

A successful apply writes `.orv.lock`, recording a fingerprint of the
specification the workspace now stands on. Editing the specification changes
that fingerprint, and apply then refuses to run:

```
! Drift detected
Current YAML fingerprint differs from .orv.lock.
Update YAML or remove .orv.lock to proceed.
```

This is deliberate: an unacknowledged change must never mutate a workspace.
Apply exits 3 and touches nothing.

To accept a change you intended, review the specification, remove the lock, and
apply again:

```bash
rm .orv.lock
orvienm apply .orvienm.yaml
```

Apply then creates whatever the new specification added, keeps everything
already there, and records the new fingerprint.

Note that drift means the *specification* changed, not the filesystem. A
directory deleted by hand does not raise drift — `verify` and `doctor` are what
surface that.

---

## Policy

A specification may declare directory names that must not appear anywhere
inside the managed structure:

```yaml
policy:
  forbid:
    - tmp
    - backup
```

`orvienm policy` reports what it finds and exits 0. `orvienm policy --strict`
exits 2 when a violation is present:

```
Orvienm Policy Check
--------------------
Policy violation detected:
 - forbidden directory: core/tmp
```

The scan covers the declared structure root, not the working directory, so a
forbidden name sitting *beside* that root is outside what the specification
governs and passes even under `--strict`.

`policy.forbid` is the only rule currently implemented. See
`examples/policy-example.orv.yaml`.

---

## Exit codes

```
0   success
1   validation error      the file is well-formed but breaks a rule
2   structure invalid     the workspace does not match the specification
3   drift detected        the specification changed since .orv.lock
4   file error            missing, empty or unparseable file
5   internal error        a defect in the engine
```

A command invoked without a required argument is rejected by the argument
parser, which prints `usage:` and exits 2 as command-line tools conventionally
do. That is a usage error, not a statement about a workspace — the first line of
output tells them apart.

### What gates a build

`verify` gates on structure alone and needs no flag: exit 0 when every declared
directory exists, exit 2 when one is missing.

`doctor` and `policy` report by default and gate under `--strict`:

| Command | Default | `--strict` |
| --- | --- | --- |
| `orvienm doctor <file>` | prints the diagnosis, exits 0 | exits 2 when the diagnosis is not `HEALTHY` |
| `orvienm policy [file]` | prints violations, exits 0 | exits 2 when a violation is found |

Detection is identical in both modes; only the consequence differs. Adding
either step to an existing pipeline cannot turn it red until you ask with
`--strict`.

---

## Commands

```
orvienm init <name>                          declare a structure in the current directory
orvienm new <name>                           scaffold a project directory
orvienm validate <file> [--json]             check a specification
orvienm plan [file]                          show what would change
orvienm apply [file] [--dry-run] [--json]    create the declared structure
orvienm verify <file>                        check every declared directory exists
orvienm status <file> [--json]               root, structure, lock and fingerprint
orvienm doctor <file> [--json] [--strict]    full diagnostic, including undeclared directories
orvienm policy [file] [--strict]             check declared policy rules
orvienm fingerprint <file> [--json]          print the specification's SHA-256
orvienm graph [file] [--edges]               print the declared hierarchy
```

Commands taking an optional file argument auto-detect `.orvienm.yaml`,
`orvienm.yaml` or `orvienm.yml` in the current directory.

---

## Specification format

```yaml
version: 1                 # required
style: enterprise          # optional: enterprise | technical | hybrid

structure:                 # required
  name: platform           # the managed root, created beneath the working directory
  directories:             # required, relative paths; forward slashes nest
    - core
    - services/api

policy:                    # optional
  forbid:
    - tmp
```

The root key set is closed — `version`, `structure`, `style` and `policy` are
accepted, and anything else is rejected rather than ignored.

Working examples live in `examples/`.

---

## Known limitations

Stated plainly, because an Alpha should be honest about its edges.

- **Accepting an intended specification change means removing `.orv.lock`.**
  That discards the recorded fingerprint rather than acknowledging the move from
  one to the next, and it accepts every edit in the file at once. Read the
  specification before you remove the lock. A dedicated acknowledgement step is
  an open design question, not a shipped feature.
- **Apply is additive and non-destructive, but not transactional.** If the
  filesystem refuses a directory partway through, earlier directories remain.
  Nothing is lost — apply is idempotent, so re-running it continues — but there
  is no rollback.
- **`graph` represents structural hierarchy only.** No relationship syntax
  exists in the specification format, so `graph --edges` reports that there are
  none rather than drawing any.
- **No package-index release and no binary.** Install from source.
- **Alpha contracts may evolve.** Commands, flags and exit codes are stable
  within 0.3.x and may change in later versions.

---

## Orvienm CLI and Orvienm Studio

This repository contains the **Orvienm CLI** and nothing else. Everything
documented above is what the CLI does today.

Orvienm Studio is a separate visual product. It is not part of this
distribution, no Studio source is included here, and no capability described on
this page depends on it.

---

## Tests

The suite that validates this code ships with it:

```bash
python -m pip install -e .
pytest
```

---

## License

Apache License 2.0. See [LICENSE](LICENSE).
