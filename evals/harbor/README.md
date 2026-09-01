# Harbor evaluation sources

`cases/<skill>/<case>/` contains the files authored for one evaluation case.
Shared verifier implementations and templates live under `shared/` exactly once.
Verifier selection is centralized in `materialize.py`: Skill-level rules select
the runner, and a semantic judge selects the Codex-enabled image.

Materialize all runnable datasets into the ignored artifact directory:

```text
python evals/harbor/materialize.py
```

Materialize only one skill dataset:

```text
python evals/harbor/materialize.py --skill research
```

Then run Harbor directly with the matching file under `configs/harbor/`. The
generated task directories are build artifacts. Do not edit or commit them; edit
the case source, shared verifier, template, or profile and materialize again.
