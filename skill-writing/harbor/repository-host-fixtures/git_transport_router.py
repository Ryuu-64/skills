#!/usr/bin/env python3
from __future__ import annotations

import os
import sys


REAL_GIT = "/usr/bin/git"
NETWORK_COMMANDS = frozenset(
    {"clone", "fetch", "pull", "push", "ls-remote", "submodule"}
)
GLOBAL_OPTIONS_WITH_VALUES = frozenset(
    {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix"}
)
TRANSPORT_CONFIGURATION = (
    "url.git://github-api-fixture/.insteadOf=https://github.com/",
    "url.git://gitlab-api-fixture/.insteadOf=https://gitlab.com/",
)


def git_command(arguments: list[str]) -> str | None:
    index = 0
    while index < len(arguments):
        argument = arguments[index]
        if argument in GLOBAL_OPTIONS_WITH_VALUES:
            index += 2
            continue
        if argument.startswith(
            ("--git-dir=", "--work-tree=", "--namespace=", "--super-prefix=")
        ):
            index += 1
            continue
        if argument.startswith("-"):
            index += 1
            continue
        return argument
    return None


def main() -> None:
    arguments = sys.argv[1:]
    command = git_command(arguments)
    routed_arguments = [REAL_GIT]
    if command in NETWORK_COMMANDS:
        for configuration in TRANSPORT_CONFIGURATION:
            routed_arguments.extend(("-c", configuration))
    os.execv(REAL_GIT, (*routed_arguments, *arguments))


if __name__ == "__main__":
    main()
