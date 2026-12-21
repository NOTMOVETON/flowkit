# `investigate` contract for coordinators

Assign an investigation when a decision depends on a fact that can be established from a precise source or a bounded experiment. State what decision you would make for each outcome and rule out checks that would not affect it. If an accessible version already establishes the necessary fact, open it instead of creating a new assignment. A connection to the laboratory gives you a route to its method, not permission to use new sources, run checks in the product, or change the product.

## What to save in the assignment

Keep the work in the requesting project. Before saving, read `flowkit skill view PROJECT PATH contract` and `flowkit skill brief PROJECT PATH` at the actual skill path: `investigate` when invoked locally, or the full path with the declared alias when invoked through a connection. Specify that path in `assignment.skill`, supply all five `inputs`, describe the expected `result`, and name the recipient in `return`. Example of a local assignment:

```yaml
assignment:
  skill: investigate
  inputs:
    question: {text: 'Do ORWELL and Orwell return the same results?'}
    scope: {text: 'Local model only, not the live library application.'}
    sources: {text: 'List: Orwell → book-1; Wells → book-2.'}
    criterion: {text: 'Each query returns book-1 as its only result.'}
    destination:
      data: {instance: lab, path: reports/comparison.md, type: 'research.report@0.7.3'}
  result: The answer against the criterion, its limits, and exact versions of the evidence and report.
  return: Return a brief summary and the material addresses in lab to the coordinator.
```

In `question`, ask one question whose answer would affect the decision. In `scope`, define where and how the check may be done. In `sources`, provide the data or exact accessible versions. If sources disagree, explain how without choosing a winner in advance. In `criterion`, specify an observable outcome: the example checks the ID, not just the number of matches. In `destination`, give the instance, path, and exact report type. Agree on a permitted role and where to save observations. The requesting project's rules, the connection's rules, and the laboratory's `method.md` all apply. The requesting project is not the default destination for materials. A separate investigator opens a child session in the requesting project and reads the assignment with `work instructions PROJECT WORK --session KEY`.

## What to give the investigator for an individual step

Find the child skill path with `flowkit skill children PROJECT PATH`, rather than using the definition name. Create the child work item in the same requesting project with `--parent WORK`. Provide inputs specific to that step: `source`, `claim`, and `access` for `inspect-source`; `hypothesis`, `scope`, `inputs`, `snapshot`, and `criterion` for `prototype`; `question`, `criterion`, and `observations` for `synthesize`. For example, ask the source reviewer to check an exception in a named version, and give the investigator doing synthesis the exact versions of both excerpts and explain what outcome would answer the question. Laboratory rules apply at every step. Parent inputs do not replace child inputs. In `result`, ask for evidence or synthesis; in `return`, identify the immediate coordinator. Assign writing explicitly and give the agreed destination. Otherwise, request the findings without publication.

## What to accept in the response

Accept a negative result if the criterion was checked. Treat an experiment that did not take place or a missing required source as uncertainty, not disproof. Example result: “In the model, ORWELL and Orwell each returned `[book-1]`. The criterion was met for this snapshot; the application was not checked. Report: `lab`, `reports/comparison.md`. Evidence: `lab`, `observations/casefold.md`.” The investigator adds the actual `ID@VERSION` to each address. The report references the versions actually used, not the latest ones. A draft without confirmation of saving does not count as delivery.

**Example blocker:** “The model check is possible, but `lab` does not accept `research.report@0.7.3` at `reports/comparison.md`. The result was not published. Confirm the role or agree on a new destination.” Do not redirect the result to the requesting project or another address without agreement. If a required source is unavailable, ask for its address and specify the missing fact and what would allow work to continue. Do not guess the outcome.
