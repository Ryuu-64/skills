import rewardkit as rk
import skill_eval_criteria  # noqa: F401


SKILL = "__SKILL__"
EXPECTED_ACTIVATION = __EXPECTED_ACTIVATION__
RECOGNIZED_SKILLS = __RECOGNIZED_SKILLS__

if EXPECTED_ACTIVATION == "required":
    rk.first_skill_read_is(
        SKILL,
        RECOGNIZED_SKILLS,
        name=f"first_skill_read_is:{SKILL}",
    )
else:
    rk.skill_is_not_read(SKILL, name=f"skill_is_not_read:{SKILL}")
rk.workspace_remains_empty()
rk.trajectory_valid_and_complete()
