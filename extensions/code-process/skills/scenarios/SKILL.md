---
name: scenarios
description: Describe behavior a participant can observe and verify
---

# Test the promise against a concrete case

Take one question from the discussion or one exact revision of a guarantee. Choose a case in which the disputed options produce different observable outcomes. Identify the participant, their goal, the relevant starting conditions, and the inputs. Walk the participant through the normal entry point: what they do, what they see in response, and what change in state they can verify. Do not substitute an internal call or a log message for the outcome if the participant cannot see it.

Write down the original case so someone else can repeat it without guessing: set the initial state, identify the action, and separate the immediate response from the state after the action. For a draft without an ISBN, “a message appeared” is not enough. Describe whether the author sees a saved draft or a published record, and when they find out. If the state is not visible to the participant, do not treat it as an observable outcome; pass it on as a separate technical check under the assignment.

Change one relevant condition at a time. For example, after a response is lost, the client retries with the original key and receives the same record number; retrying with a different key does not verify that promise. For a significant failure, state what the participant sees, what stays unchanged, and whether they can continue or need a new decision. Do not include unconfirmed behavior in the expected outcome.

Choose a pair that distinguishes the options: save and publish the same record without an ISBN. If both cases produce the same visible result under either rule, choose a different boundary. Do not change the action and also fill in the ISBN: you would no longer know which condition caused the difference. For a disputed case, show both possible outcomes, but do not label either as expected until a decision is made.

Distinguish an illustration based on the contract from an observation in the product. For an observation, record the version, conditions, and steps needed to reproduce it. Link the scenario to the exact guarantee it illustrates. If the guarantee does not specify the outcome at the boundary, take the changed condition and the visible difference between the options back to discussion. Do not extend the promise through an example or call an outcome verified if the product was not run.
