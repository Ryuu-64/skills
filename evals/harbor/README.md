# Harbor evaluation sources

`cases/<skill>/<case>/` contains only files owned by one evaluation case.
Skill-level task tests live under `shared/task-tests/<skill>/`; generic verifier
implementations and templates live under `shared/`. Shared files are authored once
and copied into each generated task so the runnable dataset remains self-contained.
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
