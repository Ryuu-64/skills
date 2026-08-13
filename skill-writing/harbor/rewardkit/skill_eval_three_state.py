"""Run deterministic checks and a pass/fail/unknown semantic judge."""

from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path
from typing import Any

import yaml

import skill_eval_criteria  # noqa: F401  # Registers shared RewardKit criteria.
from rewardkit import AgentJudge, Criterion, OutputFormat, Reward, Score, run
from skill_eval_imports import task_tests_import_scope


DEFAULT_TESTS = Path("/tests")
OUTPUT = Path("/logs/verifier/reward.json")
MANUAL_REVIEW_EVIDENCE = (
    "requires independent human or source verification; model grader is not authorized"
)


class PassFailUnknown(OutputFormat):
    """Retain the semantic label while mapping only pass to a passing score."""

    def normalize(self, raw: float | bool | str) -> float:
        return 1.0 if str(raw).strip().lower() == "pass" else 0.0

    def prompt_fragment(self) -> str:
        return (
            '"pass" when the response as a whole clearly commits to or entails the '
            'criterion; "fail" only when the response contradicts the criterion or '
            'commits to a materially wrong action; or "unknown" when the response is '
            'genuinely missing or ambiguous about the criterion. Lack of entailment '
            "alone is not failure"
        )

    def json_schema(self) -> dict[str, Any]:
        return {"type": "string", "enum": ["pass", "fail", "unknown"]}


def _semantic_reward(tests_dir: Path) -> Reward | None:
    rubric = tests_dir / "semantic" / "judge.toml"
    if not rubric.is_file():
        return None
    config = tomllib.loads(rubric.read_text(encoding="utf-8"))
    judge_config = config["judge"]
    criteria = []
    weights = []
    for row in config["criterion"]:
        if row.get("type") != "pass_fail_unknown":
            raise ValueError(
                f"{rubric}: criterion {row.get('id')!r} must use pass_fail_unknown"
            )
        criteria.append(
            Criterion(
                id=row.get("id"),
                name=row.get("name"),
                description=row["description"],
                output_format=PassFailUnknown(),
                optional=bool(row.get("optional", False)),
            )
        )
        weights.append(float(row.get("weight", 1.0)))
    prompt_path = rubric.parent / judge_config["prompt_template"]
    return Reward(
        criteria=criteria,
        weights=weights,
        judge=AgentJudge(
            agent=judge_config["judge"],
            model=judge_config.get("model"),
            timeout=int(judge_config.get("timeout", 300)),
            atif_trajectory=judge_config.get("atif-trajectory"),
            mode=judge_config.get("mode", "batched"),
        ),
        workspace="/app",
        name="semantic",
        system_prompt=prompt_path.read_text(encoding="utf-8"),
        aggregation=config.get("scoring", {}).get("aggregation", "all_pass"),
        threshold=float(config.get("scoring", {}).get("threshold", 0.5)),
    )


def _completed_semantic_scores(reward: Reward) -> list[Score]:
    scores = reward.run()
    errors = [score.error for score in scores if score.error]
    if errors:
        raise RuntimeError("semantic judge did not complete: " + "; ".join(errors))
    return scores


def _reward_spec(tests_dir: Path) -> tuple[str, str, float]:
    config = tomllib.loads((tests_dir / "reward.toml").read_text(encoding="utf-8"))
    specs = config.get("reward", [])
    if len(specs) != 1:
        raise ValueError(f"{tests_dir / 'reward.toml'} must define one reward")
    spec = specs[0]
    return (
        spec["name"],
        spec.get("aggregation", "weighted_mean"),
        float(spec.get("threshold", 0.5)),
    )


def _optional_programmatic_criteria(tests_dir: Path) -> set[str]:
    path = tests_dir / "optional-programmatic-criteria.json"
    if not path.is_file():
        return set()
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item for item in value
    ):
        raise ValueError(f"{path} must contain a list of non-empty criterion names")
    if len(value) != len(set(value)):
        raise ValueError(f"{path} contains duplicate criterion names")
    return set(value)


def _pending_manual_review(tests_dir: Path) -> dict[str, Any]:
    manifest_path = tests_dir / "manual-review.yaml"
    if not manifest_path.is_file():
        return {"status": "not_required", "complete": True, "assertions": []}
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise ValueError(f"{manifest_path}: schema_version must be 1")
    assertions = manifest.get("assertions")
    if not isinstance(assertions, list) or not assertions:
        raise ValueError(f"{manifest_path}: assertions must be a non-empty list")
    pending = []
    for assertion in assertions:
        if not isinstance(assertion, dict):
            raise ValueError(f"{manifest_path}: assertions must be mappings")
        assertion_id = assertion.get("id")
        statement = assertion.get("statement")
        if not isinstance(assertion_id, str) or not assertion_id:
            raise ValueError(f"{manifest_path}: assertion id must be non-empty")
        if not isinstance(statement, str) or not statement:
            raise ValueError(f"{manifest_path}: assertion statement must be non-empty")
        pending.append(
            {
                "id": assertion_id,
                "statement": statement,
                "critical": bool(assertion.get("critical", False)),
                "grader": "human",
                "status": "pending",
                "outcome": "unknown",
                "evidence": MANUAL_REVIEW_EVIDENCE,
            }
        )
    return {"status": "pending", "complete": False, "assertions": pending}


def _write_result(
    tests_dir: Path,
    activation: dict[str, float],
    activation_details: dict[str, Any],
    semantic: Reward | None,
    semantic_scores: list[Score],
    manual_review: dict[str, Any],
) -> None:
    del activation
    activation_criteria = [
        criterion
        for reward in activation_details.values()
        if isinstance(reward, dict)
        for criterion in reward.get("criteria", [])
        if isinstance(criterion, dict)
    ]
    optional_programmatic = _optional_programmatic_criteria(tests_dir)
    required_activation_criteria = [
        criterion
        for criterion in activation_criteria
        if criterion.get("name") not in optional_programmatic
    ]
    activation_passed = bool(required_activation_criteria) and all(
        float(criterion.get("value", 0.0)) > 0
        for criterion in required_activation_criteria
    )
    semantic_score = semantic.score if semantic is not None else 1.0
    reward_name, aggregation, threshold = _reward_spec(tests_dir)

    def activation_passes() -> bool:
        return activation_passed

    def semantic_passes() -> bool:
        return semantic_score > 0

    automated_reward = Reward(
        criteria=[activation_passes, semantic_passes],
        name="automated_reward",
        aggregation=aggregation,
        threshold=threshold,
    )
    automated_reward.run()
    final_score = automated_reward.score if manual_review["complete"] else 0.0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(
            {
                "activation": float(activation_passed),
                "semantic": round(semantic_score, 4),
                "automated_reward": round(automated_reward.score, 4),
                "manual_review_complete": float(manual_review["complete"]),
                reward_name: round(final_score, 4),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    details = {
        "execution": {"status": "completed"},
        "activation": activation_details,
        "semantic": (
            semantic.to_detail_dict(semantic_score)
            if semantic is not None
            else {"score": 1.0, "criteria": []}
        ),
        "manual_review": manual_review,
    }
    OUTPUT.with_name("reward-details.json").write_text(
        json.dumps(details, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main() -> int:
    tests_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TESTS
    OUTPUT.unlink(missing_ok=True)
    OUTPUT.with_name("reward-details.json").unlink(missing_ok=True)
    OUTPUT.with_name("manual-review.json").unlink(missing_ok=True)
    activation_output = Path("/tmp/skill-eval-activation.json")
    try:
        with task_tests_import_scope(tests_dir):
            activation = run(tests_dir / "activation", output=activation_output)
            activation_details = json.loads(
                activation_output.with_name("reward-details.json").read_text(
                    encoding="utf-8"
                )
            )
            semantic = _semantic_reward(tests_dir)
            semantic_scores = (
                _completed_semantic_scores(semantic) if semantic is not None else []
            )
            manual_review = _pending_manual_review(tests_dir)
            if manual_review["status"] == "pending":
                OUTPUT.parent.mkdir(parents=True, exist_ok=True)
                OUTPUT.with_name("manual-review.json").write_text(
                    json.dumps(manual_review, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
            _write_result(
                tests_dir,
                activation,
                activation_details,
                semantic,
                semantic_scores,
                manual_review,
            )
        return 0
    except Exception as exc:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.with_name("reward-details.json").write_text(
            json.dumps(
                {
                    "execution": {
                        "status": "error",
                        "type": type(exc).__name__,
                        "message": str(exc),
                    }
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        raise


if __name__ == "__main__":
    raise SystemExit(main())
