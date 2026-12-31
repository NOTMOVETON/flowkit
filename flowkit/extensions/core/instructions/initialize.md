# Get to know an instance

Do this once, right after an instance was connected. The instance is the one the brief names in `instance` or `caller`; if it names neither, ask which one is meant. You describe what is there. Do not move, rename or rewrite anything.

1. Look. `flowkit open <instance>` gives its folders and skills, `flowkit check <instance>` names the files that are not in the map. Read enough to know what each folder is for: a README or an index, then a few files of every folder.
2. Describe the folders: `flowkit describe <instance> <folder> --about "<what belongs here>"`. Write it for the next agent, who has to choose a folder by these lines. If an existing folder serves the same purpose as one the extension planned, keep the existing one and propose to drop the other.
3. Leave out what is not a note, such as build output and data. `flowkit ignore <instance> --add "build/**" "*.log"` keeps such files out of the map.
4. Register the notes. `flowkit types <instance>` lists the types. Register a folder of one type at once, `flowkit register <instance> <folder> --type <type>`, or name single files instead of the folder; `.` takes all that is left. Then give each its line: `flowkit describe <instance> <id> --about "<what it says>"`. When there are too many to read, write lines for those that others will look for first and report where you stopped.
5. Record links. The registration names links in the prose that have no meaning yet. Where the meaning is clear, use `flowkit link <instance> <note> <relation> <target>`; leave the others. Do not repair links that lead nowhere; name them in the report.
6. Write facts into `instance.yaml`: `description`, and under `project` the folders `code` and `docs` and the file `rules`, which holds the rules of the code repository. Their paths are relative to the instance folder.
7. Check. `flowkit rules <instance> --check` must find nothing wrong in `instance.yaml`, and `flowkit problems <instance>` shows what is left.
8. Propose local rules that the content suggests, such as a language, a naming scheme or a file only the owner edits. Show them as lines for `instance.yaml` and add them only when the owner agrees.

An empty folder needs only steps 6 to 8. Report what you recorded, what you propose and what you left undecided.
