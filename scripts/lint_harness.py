"""Fail when agent instructions point at files, scripts, or paths that do not exist.

Checks AGENTS.md, CLAUDE.md, and project instructions in .claude/: `@` imports, relative
links, repository paths in backticks, `bun run` scripts, rule `paths:` globs, and
hook commands in settings.json.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / "apps/studio"
FRONTMATTER = re.compile(r"\A---\n(?P<body>.*?)\n---\n", re.DOTALL)
GLOB_ITEM = re.compile(r'^\s+-\s+"?(?P<glob>[^"\n]+)"?\s*$', re.MULTILINE)
IMPORT = re.compile(r"^@(?P<path>\S+)$", re.MULTILINE)
LINK = re.compile(r"\]\((?P<target>[^)\s]+)\)")
CODE = re.compile(r"`(?P<code>[^`\n]+)`")
PATH_WORD = re.compile(r"^[\w.@-]+(/[\w.@*-]+)+/?$")
BUN_SCRIPT = re.compile(r"\bbun run (?P<script>[a-z][\w:-]*)")
HOOK_PATH = re.compile(r'"?\$CLAUDE_PROJECT_DIR"?/(?P<path>\S+?)(?:"|\s|$)')


def instruction_files() -> list[Path]:
    claude = ROOT / ".claude"
    files = [ROOT / "AGENTS.md", ROOT / "CLAUDE.md"]
    for directory, children, names in claude.walk():
        if directory == claude and "worktrees" in children:
            children.remove("worktrees")
        files.extend(directory / name for name in names if name.endswith(".md"))

    return sorted(path for path in files if path.is_file())


def rule_globs(text: str) -> list[str]:
    frontmatter = FRONTMATTER.match(text)
    if frontmatter is None:
        return []

    return GLOB_ITEM.findall(frontmatter["body"])


def glob_base(glob: str) -> Path:
    fixed = []
    for part in Path(glob).parts:
        if any(character in part for character in "*?[{"):
            break

        fixed.append(part)

    return ROOT.joinpath(*fixed)


def resolves(reference: str, bases: list[Path]) -> bool:
    candidate = reference.rstrip("/")
    if any(character in candidate for character in "*?[{"):
        return any(any(base.glob(candidate)) for base in bases)

    return any((base / candidate).exists() for base in bases)


def code_paths(text: str) -> list[str]:
    words = (word for match in CODE.finditer(text) for word in match["code"].split())

    return [word for word in words if PATH_WORD.match(word) and "://" not in word]


def studio_scripts() -> set[str]:
    manifest = json.loads(STUDIO.joinpath("package.json").read_text())

    return set(manifest.get("scripts", {}))


def check_instructions(path: Path, scripts: set[str]) -> list[str]:
    text = path.read_text()
    globs = rule_globs(text)
    bases = [ROOT, path.parent, *(glob_base(glob) for glob in globs)]
    problems = []

    for glob in globs:
        if not any(ROOT.glob(glob)):
            problems.append(f"paths glob matches no file: {glob}")

    references = [match["path"] for match in IMPORT.finditer(text)]
    references += [
        match["target"].split("#")[0]
        for match in LINK.finditer(text)
        if not match["target"].startswith(("http://", "https://", "mailto:", "#"))
    ]
    references += code_paths(text)

    for reference in references:
        if reference and not resolves(reference, bases):
            problems.append(f"missing path: {reference}")

    for match in BUN_SCRIPT.finditer(text):
        script = match["script"]
        if script not in scripts:
            problems.append(f"missing Studio script: bun run {script}")

    return problems


def check_settings(path: Path) -> list[str]:
    settings = json.loads(path.read_text())
    problems = []

    for groups in settings.get("hooks", {}).values():
        for group in groups:
            for hook in group.get("hooks", []):
                for match in HOOK_PATH.finditer(hook.get("command", "")):
                    target = ROOT / match["path"]
                    if not target.is_file():
                        problems.append(f"hook command missing: {match['path']}")
                    elif not target.stat().st_mode & 0o111:
                        problems.append(f"hook command not executable: {match['path']}")

    return problems


def main() -> int:
    scripts = studio_scripts()
    problems = []

    for path in instruction_files():
        relative = path.relative_to(ROOT)
        problems += [f"{relative}: {problem}" for problem in check_instructions(path, scripts)]

    for path in [ROOT / ".claude/settings.json"]:
        if not path.is_file():
            continue

        relative = path.relative_to(ROOT)
        problems += [f"{relative}: {problem}" for problem in check_settings(path)]

    if problems:
        sys.stderr.write("\n".join(problems) + "\n")

        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
