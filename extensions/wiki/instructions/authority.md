### Who owns the result

The calling project sets the question and the scope of the work. The ancestor in `ANCESTOR::SKILL` provides the procedure. A material or rule belongs to the instance where it is declared. Choose the parent of a new instance separately. Neither shared search nor a skill export grants permission to write.

If you need both the calling project's rules and the full procedure, open `flowkit session open PROJECT --context --skill SKILL`. Do not request context you already have. Before writing, get permission for the specific change and open `flowkit session open OWNER --context` for the owner of the destination.

If sources disagree, first compare their scope and status. A published note does not override a mandatory rule, and finding a neighboring project's rule in search does not make it apply here. If the conflict remains within the same scope, show the owner both versions and recommend which rule or revision to adopt and where. Until a decision is made, do not change the sources or present a disputed conclusion as settled. For example, if the shared rule requires an ISBN on every record but the local rule requires it only on published records, ask the owners whether drafts are exempt.

For an assignment from another project, reply in the requester's language as specified in their context, and write the material in the owner's language as specified in the destination context. If only one language is known, do not assume it applies to both. A one-off request changes only the specified deliverable. Do not translate commands, keys, quotes, or existing materials unless asked to do so.

Use `instances`, `context`, `work overview`/`work show`, and the material commands to check registered state. Do not read the registry, work tree, map, or archive directly for that purpose. Editing an approved rule source and preparing a new manifest are separate actions, not ways to inspect registered state.
