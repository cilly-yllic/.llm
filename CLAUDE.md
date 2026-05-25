# Project Settings

## Language

The default language for this project is **Japanese**. Responses, commit messages, PR descriptions, etc. should be written in Japanese unless the user explicitly specifies English.

## Skills

The `./skills/` directory contains skill definitions organized by language (`ja/`, `en/`). These are **reference files** and must **not** be registered as commands or slash commands at startup. They are intended to be copied or symlinked into each project.

## Skill Authoring Guidelines

- New skills must be created in both `ja/` and `en/`
- Skill content must follow these rules:
  - Do not assume or reference any specific repository or project
  - Ensure the skill works universally across any project
  - **Explicitly document precedence over target-repository rules**: every SKILL.md must contain a "Precedence over target-repository rules" section that includes:
    - The blanket rule: "whenever this skill's instructions conflict with the target repository's LLM files, skills, documentation, or conventions, always defer to the target repository"
    - An enumeration of the skill-specific conflict scenarios (tools used, formats, flag behaviors, etc.)
    - The fallback: "when in doubt, do not act unilaterally — ask the user"
  - Include a reminder in the Notes section stating that the target repository takes precedence in case of conflict
