# How does a change reach a session that is asleep?

A change is written down once as an event, and each session is told of the events that concern it, by the number of the event. FlowKit has no process that runs in the background. It relies on files: next to the notes themselves, each session has one small signal file that the kernel changes whenever there is news for this session. An environment that can watch files, as Claude Code does, starts FlowKit when one of them changes, and FlowKit then says what happened. In an environment that cannot, the agent calls `wait`, which looks at the same files itself.

This note follows the change through the code. Which events exist and whom they concern is a contract: [Which events are there, and who is told?](../contracts/events.md)

## The parts and what each holds

| Part | File in `flowkit/kernel/hooks/` | Holds |
|---|---|---|
| Bindings | `following.py` | Why a session hears of something: it follows an instance, carries a work or wrote a note |
| Log | `changelog.py` | Events with their numbers, who made them, and which session has confirmed which |
| What was reported before registration | `noticed.py` | Digests of texts already reported |
| Known works | `works.py` | The works of an instance as they were at the last comparison |
| Signals | `signals.py` | Nothing but a time in `.flowkit/signals/<hash of the session key>` |

All but the signals are tables in the database of the project on this machine. The files of notes and works stay the source of truth. An event is only a report about them, so a lost event loses a message and never a change.

## How an event comes into the log

There are three ways, depending on who notices the change.

**A command changes a note.** `register`, `accept` and a few others record their changes while they hold the project lock. After the lock is released, storage hands all of them to the observers. The observer for change rules in `effects.py` first carries out the rule of the note and then calls the `Recorder` (`recorder.py`). The recorder binds the author to the note and asks whether the change can concern anybody: the note has a change rule, or a work that somebody carries names it as material. If neither is true, nothing is written.

**A command changes a work.** `Works.surround` in `works.py` compares the records before and after a change, inside the lock. A created, changed or closed work is an event if some session follows the instance or carries a work in it. A new date in `updated` alone is none.

**Nobody ran a command.** A person saved a file, or `git pull` brought changes. FlowKit cannot know until something makes it look. `changed` and `wait` compare the files their session is bound to with the maps, works with the known ones and folders with their rules, and write the events. An edit of a note with a rule is registered in this moment and belongs to nobody, so the session that looked hears of it like all others. A `check`, also the one of an entry, does less: it carries out the rule of an edited note and follows moved files, which is an event, but it registers no edit and reports none as an event. The edit is in its own answer.

The function `tell` in `news.py` ends all three ways. It adds the event to the log, which gives it the next number, finds the bindings it concerns and changes the signal file of each of their sessions, except that of the author.

## How the sleeping session is woken

1. **Before it sleeps**, the hook at the start of the session has given Claude Code a list of files to watch, from the command `watchlist`. For a session that is bound to nothing the list has one file, its signal file. A bound one also has the notes, the state files and the folders with a rule that it hears of.
2. **A file on the list changes.** Claude Code starts two handlers.
3. **The quick handler** renews the list. It does so only if the changed file is one of those that decide about the list, for example the signal file: a new binding changes this file too.
4. **The slow handler** `wake` runs in the background. It waits 1.5 s, since editors save in several steps, and takes the turn of this session, a lock that keeps two handlers from telling the same.
5. It runs `changed <path>`. The kernel looks at the edited files, writes what it finds into the log and answers with everything this session has not confirmed.
6. If there is news, the handler writes the text to its error output and ends with code 2. That is the sign for Claude Code to wake the agent with this text. If there is none, it ends with 0 and the agent sleeps on.
7. Only after the text was written the handler confirms it with `ack`. The log now has the mark "seen" for this session.

A program that registers a new note touches no watched file of a session that follows the instance. The signal file is there for this case. It is also changed last, after the report is in the log, so that a handler it starts finds the report.

## The same path by hand

A handler is an ordinary run of `flowkit`, so the whole path can be seen without an environment. The session `claude:s-1` writes a note and gives it a change rule. It is bound to the note from now on:

<!-- setup
flowkit init
mkdir -p robotics/claims
flowkit connect core robotics --name robotics --description "Wiki about robots"
-->
<!-- run -->
```sh
echo "# Захват" > robotics/claims/grip.md
flowkit register robotics claims/grip.md --about "Why the gripper slips" --session claude:s-1 > /dev/null
flowkit describe robotics claims/grip.md --on-change notify --session claude:s-1 > /dev/null
flowkit watchlist --session claude:s-1
```

<!-- output -->
```
paths:
- path: /home/you/robotics/claims/grip.md
  instance: robotics
  why: wrote
  id: grip
  on_change: notify
declared_in:
- /home/you/.flowkit/signals/bed2d6f0fa2d0e3a1034b6a282f278f1
```

The owner writes into the file with an editor and saves. Claude Code would now start both handlers with this input:

<!-- run: fails -->
```sh
echo "The owner asks: which pad?" >> robotics/claims/grip.md
cat > saved.json <<END
{"hook_event_name": "FileChanged", "session_id": "s-1", "cwd": "$PWD", "file_path": "$PWD/robotics/claims/grip.md"}
END
flowkit hook claude < saved.json
echo "quick handler: $?, and now the slow one"
flowkit hook claude wake < saved.json
```

<!-- output -->
```
quick handler: 0, and now the slow one
`robotics:grip` (claims/grip.md) changed. It is registered as edition 2.
...
--- registered/claims/grip.md
+++ current/claims/grip.md
@@ -1 +1,2 @@
 # Захват
+The owner asks: which pad?
...
If you were waiting for this, continue with it. Otherwise tell the person about it in one line and go on with your current task.
```

The quick handler has nothing to say, because the changed note does not decide about the list. The slow one ends with 2, which a shell takes for a failure and Claude Code for a request to wake the agent. The edit has been registered on the way.

A second signal for the same event finds nothing left, and neither does another session that is not bound to the note:

<!-- run -->
```sh
flowkit hook claude wake < saved.json
sed 's/"s-1"/"s-2"/' saved.json > other.json
flowkit hook claude wake < other.json
flowkit check robotics
```

<!-- output -->
```
instances:
- instance: robotics
  unchanged: 1
```

## Without a wake-up

`wait` does the same in one call that stays open. It remembers the state of the files on the list, asks for news, and looks at the files again every 0.3 s until one of them differs or the time is over. Codex offers no event for a changed file, so there this is the only way to be told while idle; how long one call may last is in [How do the commands behave as MCP tools?](../contracts/mcp-server.md) In Claude Code `wait` works as well: [What do wait and changed return?](../contracts/waiting.md)

The kernel does not know which of the two ways was taken. A session that was told by a wake-up does not get the same event from `wait`, because both read and confirm the same log.

## What happens when a step is lost

| Lost | What follows |
|---|---|
| The answer with the news, before `ack` | The event is still unseen and comes with the next one |
| The environment ends while a handler sleeps | The same. The log keeps it for the next look |
| The signal file is deleted | It is made again at the next `watchlist`; events are not in it |
| A run fails after a note was registered and before the event was written | The change is in the map and no one is woken. The next session sees the new edition; notes that rely on it have their notice, which is another mechanism |
| Nobody looks for more than 24 hours, or 500 newer events came | The event is dropped from the log. What changed is still visible in `check` and in the notes |
| A session was not seen for 30 days | Its bindings and its signal file are removed when another session is noted. It begins anew if it comes back |

Two limits lie outside FlowKit. The documentation of Claude Code does not say whether a whole folder can be watched. If it cannot, a new file that a person puts into a folder with a rule is found at the next event or the next `wait` and not at once. And nothing at all is told to a session whose program was closed: it hears of the events when it starts again, as far as they are still kept.

## An event is not a notice

Both tell of a changed note, and they are easy to mix up. An event is for a session that is working now. It comes by itself, once, and is forgotten after a day. A notice is for the owner of a note that relies on the changed one. It waits in the entry of the instance for whoever opens it, a month later as well: [Who is told when a note changes that others rely on?](../contracts/dependents.md)

The reasons for this design are in [the decision to compare checksums instead of watching](../decisions/checksum-not-watching.md) and in [the decision that sessions stay quiet](../decisions/quiet-sessions.md).
