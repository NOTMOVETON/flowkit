# What is guaranteed when an extension is installed?

After `flowkit install` one version of an extension lies as a complete, checked copy in a store of the user, and this copy is what every project uses. It no longer depends on its source. The same version always means the same files: other content under the same version is refused. An installation that fails or is not confirmed leaves nothing behind.

## What install does

`flowkit install <source>` is a [command for a person](human-commands.md). It works in this order:

1. It gets the source and copies its files into a folder of its own next to the store.
2. It checks this copy as `flowkit validate` does.
3. It shows the person what the copy contains and asks. What was shown is what will be stored.
4. It puts the copy into its place in one step and records the source and the digest.
5. It approves the code of this version for the user; see [What must a person approve, and how long does it hold?](approvals.md)

<!-- setup
mkdir wiki && cd wiki && flowkit init >/dev/null
cp -r ~/flowkit/examples/extensions/minimal ~/naming
-->
<!-- run -->
```sh
flowkit install ../naming
```

<!-- output -->
```
Install this extension for all your projects and let agents run its operations as programs on this computer:
  extension: minimal@1.0.0
  description: Name things so that a newcomer understands them
  source: /home/you/naming
  digest: <digest>
  operations:
    none

Type yes to go on: yes
extension: minimal@1.0.0
description: Name things so that a newcomer understands them
status: installed
source: /home/you/naming
digest: <digest>
approved_operations: []
```

| Field of the answer | Meaning |
|---|---|
| `extension` | `<id>@<version>`, both from `extension.yaml` |
| `description` | from `extension.yaml` |
| `status` | `installed`: the version is new here. `unchanged`: the same content was there already. `restored`: the installed copy was damaged or edited and has been put back |
| `source` | where the installed copy came from; for `unchanged` this is the source of the first installation |
| `digest` | SHA-256 of the files |
| `approved_operations` | name, description and file of each operation that agents may now run |
| `approved_programs` | name, description and command line of each program; absent if there are none |

Installing connects nothing. No project changes, and no instance appears until somebody calls [connect](connecting.md).

## The store

An installed version lies in `extensions/<id>/<version>/` below FlowKit's data folder, `~/.local/share/flowkit` by default. The file `extensions/index.yaml` next to it records source, digest and time of each version. Versions of one extension lie side by side, and each project uses the one it declares.

The digest covers the relative path and the bytes of every file, in the order of the paths. Names that begin with a dot, `__pycache__` and `node_modules` are neither copied nor counted. So the `.git` folder of a source stays out, and an extension cannot rely on such a file. A symbolic link or a special file in the source is refused with `invalid_path`.

The copy is for reading. FlowKit compares it with the recorded digest: an edited copy is still used for its texts, but it is reported as `modified: true` by `flowkit extensions`, and its code does not run until a person approves it again. An entry that is never copied, such as `__pycache__`, makes the version unusable with the error `extension_integrity`, so do not run files from the store by hand. In both cases `install` with the original source restores it.

## One version, one content

Installing the same content again changes nothing and answers `unchanged`. Other content with the version of an installed extension is refused:

<!-- run: fails -->
```sh
echo "One more rule." >> ../naming/instructions/name.md
flowkit install ../naming
```

<!-- output -->
```
error:
  code: version_conflict
  message: minimal@1.0.0 is already installed with other content. Publish a new version or uninstall it first.
  details:
    extension: minimal@1.0.0
    installed: <digest>
    candidate: <digest>
...
```

The installed copy is untouched. With a new version number the same files are accepted, and the old version stays available for the projects that declare it:

<!-- run -->
```sh
sed -i 's/^version: 1.0.0/version: 1.1.0/' ../naming/extension.yaml
flowkit install ../naming >/dev/null
flowkit extensions
```

<!-- output -->
```
core: core@1.0.0
installed:
- extension: minimal@1.0.0
...
- extension: minimal@1.1.0
...
```

A project does not move to the new version by this. That is the job of [upgrade](upgrading-extensions.md). While an extension is being written, use [its folder](../concepts/working-mode.md) instead of a new version for every edit.

## Kinds of source

| Kind | Form | Notes |
|---|---|---|
| Git repository | `git+<url>[@<ref>][#<folder>]` | `https`, `http`, `ssh`, `git` and `file`. Without `@<ref>` the default branch is used. `#<folder>` names the folder with `extension.yaml` |
| Bundled with FlowKit | `bundled:<id>` | `flowkit extensions` lists under `available` what is not installed yet |
| Folder | a path without `://` | relative to the current folder; `extension.yaml` lies directly in it |

A repository is fetched with the `git` of the machine, with its access rights and only at the depth of one commit. Git may not ask for a password during this, and each of its commands is stopped after 600 seconds. If a repository needs a login, set it up in git first: a credential helper for `https`, or a key for `ssh`.

An address with a password or a token in it, such as `git+https://ann:<token>@example.org/methods.git`, is refused with `unsupported_source`, because the source is recorded and `flowkit.yaml` goes into git. The error repeats the address without the password. The same holds for a query after `?`. A user name alone, as in `git+ssh://git@example.org/methods.git`, is fine. A token in the place of the name is refused too when it begins like one of GitHub or GitLab, such as `ghp_`; FlowKit cannot tell another one from a name. If `flowkit.yaml` got a password by hand, `sync` refuses the source too and no answer shows the password. Take it out of the file and withdraw it, since git keeps the old text.

A project records the source and the digest of an extension when it connects the first instance of it. Then the source has to work on other machines too. A folder that lies in the project or was installed by a relative path is recorded relative to the project; any other folder is recorded as an absolute path. For an absolute path `status` and `sync` add a `source_hint`, because it exists on one machine only. A tag in a `git+` source keeps the content the same for everybody; a branch may move on, and then `sync` refuses what it finds.

## Checking without installing

`flowkit validate <folder>` makes the same check and installs nothing. Agents may call it, also outside a project. It checks the declaration, the contracts, that every named file exists, that every placeholder in a text has a value, that `migrate` and the operations of change rules accept what FlowKit passes to them, and references to texts, types and contracts of Core. It runs no code.

<!-- run -->
```sh
flowkit validate ~/flowkit/examples/extensions/reading-list
```

<!-- output -->
```
valid: true
extension: reading-list@1.0.0
description: Keep a queue of things to read and turn each into a short summary
skills:
- frame
- read
- initialize
operations:
- next
programs:
- board
secrets: []
types:
- source
- summary
relations:
- summarises
state:
- works
- queue
```

The first mistake ends the check, and its error names the place:

<!-- run: fails -->
```sh
mkdir ../draft
sed 's/instructions:/instuctions:/' ~/flowkit/examples/extensions/minimal/extension.yaml > ../draft/extension.yaml
flowkit validate ../draft
```

<!-- output -->
```
error:
  code: invalid_fields
  message: 'Invalid fields in skill name: unknown instuctions; missing instructions.'
  details:
    field: skill name
    unknown:
    - instuctions
    missing:
    - instructions
```

`install` answers a wrong extension with the same error, before it asks the person. A valid extension can still do its job badly: the check looks at the form. [How do I check an extension before others use it?](../scenarios/test-extension.md) goes further.

## Installing what a project declares

`flowkit sync` installs every version that `flowkit.yaml` of the project names and that is missing here, each from its recorded source. It also restores damaged copies. It approves no code, because the person has not seen the extensions one by one.

<!-- setup
flowkit connect minimal names >/dev/null
flowkit uninstall minimal@1.1.0 >/dev/null
-->
<!-- run -->
```sh
flowkit sync
```

<!-- output -->
```
Install the extensions of this project where they are missing; their code stays unapproved:
  project: /home/you/wiki
  extensions:
    minimal@1.1.0 from ../naming

Type yes to go on: yes
extensions:
- id: minimal
  status: installed
  version: 1.1.0
  code_approved: true
```

Here `code_approved` is `true` because the extension `minimal` has no code. The `status` of each extension is `present`, `installed`, `restored`, `working` for a working folder, or `failed` with a `problem`.

The source must give exactly the declared version, and the files whose `digest` stands in [`flowkit.yaml`](flowkit-yaml.md); otherwise this extension fails with `source_mismatch` and nothing is installed. If the files were changed without a new version, ask for one. If the changed files are the right ones, look at them and put the digest from the message into `flowkit.yaml`.

A machine may already have the version with other files than the project recorded. Then the extension fails with `version_conflict`, and the message names both ways out: uninstall it and repeat `sync`, or record the digest of what is here. Only `sync` compares; other commands use the installed copy.

A declaration without `digest` cannot be compared. `sync` installs what the source gives, and if it did, the answer has a `digest_hint` with the line to add to `flowkit.yaml`. An extension with the source `bundled` has no digest: its files belong to the FlowKit on each machine and may differ between two releases of FlowKit under the same version.

An extension that the project declares without a `source` cannot be fetched and fails with `extension_not_installed`; a person installs it with `install`. One that fails does not stop the others. The command then answers `sync_failed` and lists all results in its details. What could be installed stays installed, and `sync` may be repeated:

<!-- run: fails -->
```sh
rm -r ../naming
flowkit uninstall minimal@1.1.0 >/dev/null
flowkit sync
```

<!-- output -->
```
error:
  code: sync_failed
  message: 'Could not restore: minimal.'
  details:
    extensions:
    - id: minimal
      status: failed
      problem:
        code: source_failed
        message: No extension folder at /home/you/naming.
        details:
          source: ../naming
...
```

## Uninstalling

`flowkit uninstall <extension>` removes one version from the store for all projects of the user and withdraws the approval of its code. If several versions are installed, name one as `<id>@<version>`; otherwise the answer is `version_required` with the list.

No file of a project changes: notes, maps, state and the declared version stay. Instances of the extension are [disabled](broken-instances.md) with `extension_not_installed` until `sync` or `install` brings the version back. FlowKit does not look for projects that still use the version, so the question before uninstalling only reminds of them.

## Errors of install

After each of them the store is as it was before.

| Code | Condition |
|---|---|
| `source_failed` | the folder does not exist, git failed, or FlowKit bundles no extension with this id |
| `unsupported_source` | no kind of source knows this form; the details list the kinds. Or the address or the ref of a git source is not allowed; the message has the form |
| `missing_file` | there is no `extension.yaml`, or a file it names is missing |
| `reserved_id` | the extension calls itself `core`; Core comes with FlowKit and is never installed |
| `core_incompatible` | the extension needs another version of Core |
| `version_conflict` | the version is installed with other content |
| `invalid_path` | the source contains a symbolic link or a special file |
| `not_confirmed` | the person did not type `yes` |

An error in the declaration has the code of the rule that it breaks; [What may stand in extension.yaml?](extension-yaml.md) lists the rules.

## What is not guaranteed

- **No check of trust.** There are no signatures and no central list of extensions. The digest shows that files are unchanged, not who wrote them. The person decides by the source and the files.
- **No dependencies.** An extension does not bring other extensions, packages or programs along. An operation that needs a Python package fails when it runs, not when it is installed.
- **No updates.** FlowKit does not look for newer versions.
