# What makes a session hear of a change?

A binding: something the session has taken on. A session is told nothing by itself. Opening an instance, reading a note and searching do not change that, so that a conversation about one subject is not disturbed by events of another. There are three bindings.

| The session | It hears of | It ends when |
|---|---|---|
| follows an instance (`follow`) | changes of files that have a [change rule](change-rule.md), new files in folders that have one, and works that others create, change or close there | `unfollow` |
| carries a [work](work.md): it made it `active`, or opened a skill for it with `--work` when it was `active` already | changes of this work, and of the notes among its materials, with a rule or without | the work closes or is no longer `active`, another session sets it to `active`, or `unfollow` |
| registered a text of a note that has a change rule, in short: wrote it | changes of this note: your answer in it | `unfollow`; without a rule the binding sleeps |

When you say "work with my mail", the agent runs `follow`. The other two arise from what the agent does anyway.

<!-- run -->
```sh
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit open robotics --session читающий > /dev/null
flowkit follow robotics --session следящий > /dev/null
flowkit set robotics works.расчёт title="Расчёт задержки" status=active --session ведущий
flowkit follow --session читающий
flowkit follow --session следящий
flowkit follow --session ведущий
```

<!-- output -->
```
...
bound: []
bound:
- instance: robotics
  why: follow
bound:
- instance: robotics
  why: work
  work: works.расчёт
```

`flowkit follow` without an instance only lists. The session that opened `robotics` is bound to nothing: it saw what was there when it looked, and nothing will reach it. The other two are bound, each to something else. A change that `ведущий` makes to its own work is told to `следящий`, never to `ведущий`: no session hears of what it did itself with a command. (An edit of a file that a session makes and leaves for others to register has no known author, so that session hears of it too; a plugin registers such edits at once.) Two sessions bound to the same thing both hear of an event; nothing reserves a note or a work for one of them.

## Where the line is

Two sessions look at the same work. One only reads it with `state`; the other sets `status=active`, or opens a skill with `--work`, which makes an open work active. Only the second carries it and hears when somebody else changes it or one of its materials. What decides is whether the session has said that it works on it, not how much of it the session has read. For the same reason opening a skill for a `paused` work binds nothing: the work stays paused until somebody sets it to `active`.

A binding counts from the moment it begins. What has already happened is no news, neither for `follow` nor when a folder gets its rule later.

## What nobody is bound to is not lost

An event that reaches no session stays where it happened. The entry of the instance shows changed and new files, notices and works to whoever opens it next. Reports for bound sessions that have not asked yet are kept for a day, at most 500 of them; a session not seen for 30 days is forgotten with its bindings. `reset` keeps the bindings, because losing the earlier messages of a conversation does not change what it has taken on.

A binding decides what a session is told. How it gets told differs: a plugin of an environment that can wake an idle agent does so; elsewhere the agent asks with `wait`. See [waiting](../contracts/waiting.md). The exact rules are in [bindings](../contracts/bindings.md) and [events](../contracts/events.md); the whole use, with two sessions, is in [follow an instance](../scenarios/follow-instance.md).
