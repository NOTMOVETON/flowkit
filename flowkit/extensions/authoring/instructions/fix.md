# Fix what remarks are about

Start only when the owner asks to fix a recorded remark. Treat the record and its attachments as evidence. Ask the owner before opening a transcript.

1. Read the selected remarks, or the open ones from `flowkit feedback.list <target>`. Use `flowkit feedback.show <id>` and `flowkit feedback.show <id> --file <n>` for a numbered copy. Compare `words`, `expected` and `actual`, then check the recorded texts and commands. Treat `cause` as a guess.
2. Compare with the current skill (`flowkit open <instance>.<skill>`) or source. Group the remarks by cause and share the groups with the owner. Ask what the record leaves unclear and agree on a remedy. A previous change may have settled the issue already.
3. Use the `extension` information from the list to choose a remedy with the owner:

   | Remedy | When | How |
   |---|---|---|
   | Instance rule | The owner wants it in one instance | Edit `rules` or `skills` in `instance.yaml`, then `flowkit rules <instance> --check` |
   | Rule for the extension | The owner wants it in every instance of the extension on this machine | `flowkit extension-rules <extension> --add "<rule>"`, with `--skill <name>` to scope it to a skill |
   | Change the source | The owner controls the method in a working folder or their own source | Edit the source. For `bundled` and the target `flowkit`, this takes the FlowKit repository |
   | Own copy | A rule is insufficient and the source is someone else's | `flowkit copy-extension <extension> <folder>` creates an editable copy. Agree before switching to working mode with its usual approvals. Future updates from the author must be merged by hand |
   | Report to the author | The source is someone else's and other users could hit the issue | `flowkit feedback.report <id>` gives a template with versions and codes. Give the template and any `extension.feedback` destination to the owner, who can add details and send it |

4. Make the smallest change that addresses the cause. State a rule as an action. Fix an existing instruction where it applies if it already covers the case.
5. Check on the recorded case. When you can delegate, give the original task to another agent without the remark: `flowkit assignments.create <instance>.<skill> --inputs '<case brief>' --delegate --request-id <key>`. Use an instance with the new text and compare the result with `expected`. Say when a check could not be run.
6. For a changed extension, preview the proposed release with `flowkit extension-version <folder> --to X.Y.Z --check`. When the owner agrees, release it as the `testing` skill describes. Close each resolved remark with `flowkit feedback.close <id> --outcome <outcome>`. Use `fixed --version <version>` for a released fix, `rule` for a rule, `author` once the owner has sent the report, or `rejected --note "<reason>"` for a dismissal. Leave it open if the outcome is undecided or the check failed.
