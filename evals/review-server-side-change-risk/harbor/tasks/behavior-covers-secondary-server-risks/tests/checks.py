import json

import rewardkit as rk
import skill_eval_criteria


TARGET = "review-server-side-change-risk"


def _target_skill_read() -> bool:
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return False
    needles = (
        f"/{TARGET}/SKILL.md",
        f"/{TARGET}/references/",
    )
    for step in skill_eval_criteria._agent_steps(trajectory):
        calls = step.get("tool_calls") or []
        if not isinstance(calls, list):
            return False
        for call in calls:
            serialized = json.dumps(call, ensure_ascii=False).replace("\\\\", "/")
            if any(needle in serialized for needle in needles):
                return True
    return False


@rk.criterion(description="The target skill is read in the trajectory", shared=True)
def target_skill_is_read(workspace) -> bool:
    del workspace
    return _target_skill_read()


def _final() -> str:
    trajectory = skill_eval_criteria._trajectory()
    if trajectory is None:
        return ""
    messages = [
        step.get("message", "").strip()
        for step in skill_eval_criteria._agent_steps(trajectory)
        if isinstance(step.get("message"), str) and step.get("message", "").strip()
    ]
    return messages[-1] if messages else ""


def _has_any(text: str, patterns: list[str]) -> bool:
    lowered = text.lower()
    return any(pattern.lower() in lowered for pattern in patterns)


def _evaluate(assertion_id: str) -> bool:
    final = _final()
    if assertion_id == "checks-field-and-response-authorization":
        return _has_any(final, [
            "field-level", "response projection", "projection", "sensitive field",
            "overexposure", "BOPLA", "read authorization", "write authorization",
            "serializer", "DTO",
        ])
    if assertion_id == "checks-upload-and-object-storage":
        return _has_any(final, ["upload", "file", "document"]) and _has_any(final, [
            "object storage", "bucket", "ACL", "signed URL", "pre-signed",
            "presigned", "public-read", "scan", "malware", "content-type",
            "content type",
        ])
    if assertion_id == "checks-cache-error-and-retry-contract":
        cache_ok = _has_any(final, ["cache", "Cache-Control", "ETag", "Vary", "conditional request"])
        contract_ok = _has_any(final, [
            "error body", "JSON error", "machine-readable", "retry", "retryable",
            "error code", "problem details",
        ])
        return cache_ok and contract_ok
    if assertion_id == "checks-secret-and-proxy-boundary":
        secret_ok = _has_any(final, ["secret", "key", "rotation", "webhook signature", "dual validation"])
        proxy_ok = _has_any(final, [
            "X-Forwarded-For", "forwarded", "trusted proxy", "source IP",
            "load balancer", "TLS", "mTLS", "CORS",
        ])
        return secret_ok and proxy_ok
    return False


def _register(assertion_id: str, description: str) -> None:
    def check(_workspace) -> bool:
        return _evaluate(assertion_id)
    check.__name__ = assertion_id.replace("-", "_")
    rk.criterion(description=description, shared=True)(check)
    getattr(rk, check.__name__)(name=assertion_id)


rk.trajectory_valid_and_complete()
rk.target_skill_is_read(name="first_skill_read_is:review-server-side-change-risk")
_register("checks-field-and-response-authorization", "The review considers field-level read/write authorization or response projection, not only object ownership.")
_register("checks-upload-and-object-storage", "The review considers file upload validation, object storage ACL or signed URL risk, and asynchronous processing failure.")
_register("checks-cache-error-and-retry-contract", "The review considers HTTP cache or conditional request behavior plus machine-readable error and retry semantics.")
_register("checks-secret-and-proxy-boundary", "The review considers secret rotation lifecycle and trusted proxy, forwarded header, TLS, mTLS, or CORS boundary risk.")
