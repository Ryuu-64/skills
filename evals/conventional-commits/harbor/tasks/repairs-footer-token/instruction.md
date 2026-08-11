You are running one isolated skill evaluation. Use the installed skill registry
normally for the user request below. Work only inside the empty current
workspace and installed skill snapshot. Do not read memories, project indexes,
AGENTS files, eval definitions, rubrics, baselines, git history, or the parent
repository. Do not infer authorization for filesystem or Git mutations.

User request:
Use $conventional-commits to review and minimally correct this message:

fix(api): prevent retry races

Track the latest request id so stale responses cannot overwrite state.

Reviewed by: Z
Refs #123
