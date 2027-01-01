# Checking an extension

## The form

`flowkit validate <folder>` stops at the first error and names the field. It does not run code and does not judge texts.

| Error | Usual reason |
|---|---|
| `invalid_fields`, `invalid_manifest` | A field is missing, misspelled or in the wrong place |
| `missing_file` | A path in the manifest does not exist in the folder |
| `unknown_assembly` | A name in a list is not in `assemblies`; a file needs the ending `.md` |
| `invalid_contract`, `invalid_schema` | A contract mixes the short form with JSON Schema, or a default does not fit |
| `invalid_template` | `{{task.<field>}}` names a field the contract lacks, or stands in an entry |
| `core_incompatible` | `requires` asks for another Core |

## Working mode

`flowkit connect ./<folder> <instance folder>` connects a folder instead of an installed version. Edits count at once, there is no version to raise, and lists mark the instance as a working folder. A folder outside the project needs `flowkit approve --path <folder>` by a person, and so do operations of any working folder; one approval covers later edits.

An edit that breaks the form disables the instances of the extension, not the project. `flowkit status` gives the reason.

## What to look at

- `flowkit brief <instance>.<skill>` is all a caller sees before calling.
- `flowkit open <instance>.<skill> --inputs '...' --full` is all the agent gets. Without `--full` texts are left out that the session already has.
- An executor in another session gets less. Create an assignment with `--delegate` and open it with another `--session`: is everything there that the skill relies on?
- One-off use: `flowkit open ext:<id>.<skill>` with and without `--from <instance>`. The target skill uses its defaults. The caller supplies its context, folder structure and note rules, including through `use` and assignments that carry a caller. `instance.*` fields are absent. Test whether the skill still makes sense and names anything it needs.
- Local rules: put `rules`, a setting, an `add` and a `replace` into the trial’s `instance.yaml`, run `flowkit rules <instance> --check` and open the skill again. Name any assembly a team may want to replace. For user rules, use `flowkit extension-rules <extension>` and check how they appear before the local ones.
- State: create, change and remove a record with `flowkit set`, and try a wrong value.
- Secrets: `flowkit secrets <instance>` lists every need. Try the operation without the secret and with a made-up one that a person stores and allows.
- Notes: write a note of every type from its template, register it, link it with every relation.

## Release

1. Raise the version with every release. Run `flowkit extension-version <folder> --bump patch` for a patch release, use `minor` or `major` as needed, or set it with `flowkit extension-version <folder> --to X.Y.Z`. Add `--check` to preview the version change. Installing other content at the same version is refused.
2. For the first installation a person runs `flowkit install <source> --connect <instance folder>`. A source can be a folder or `git+<url>@<tag>#<folder>`. Omit `--connect` for one-off use. Installation approves the code.
3. For an existing project ask the owner to preview with `flowkit upgrade <id> --source <source> --check`. Review the affected instances, replacements and layout. The plan does not run migrations. Test a migration on a copy of the project before applying it.
4. A person runs the command from the plan to change all instances in this project. Check the result and any remaining approvals. Other projects keep their version.
