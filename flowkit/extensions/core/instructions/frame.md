# Frame a task

Your result is a filled brief. Do not start the job itself.

1. Read what the request points at: notes (`flowkit search <instance> "<words>"`), works (`flowkit state <instance>`), code. Whatever can be looked up, look up instead of asking.
2. If you know which skill will do the job, read its contract with `flowkit brief <address>`. Its fields show what else has to be known.
3. Fill the fields.
   - `task`: one or two sentences with the result that is wanted, not the steps to it.
   - `context`: what a reader without this conversation needs, in the order given above. Keep facts apart from guesses and name the note or file behind each fact.
   - `scope`: what is included, and what must stay untouched although it is close by.
   - `criteria`: signs that somebody else can check.
4. With a person, ask only what would change the job and cannot be looked up: at most three questions at a time, each with the answer you would assume. If another agent called you, do not ask; write assumptions.
5. Show a person the brief and correct it until they agree.

Leave a field out when you have nothing to say in it. Put what stayed unclear into `open_questions`.

For a job of several sessions, offer to keep the brief as a note and add it to `materials` of the work, so that it can be refined later.
