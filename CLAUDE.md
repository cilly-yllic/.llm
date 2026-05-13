# Project Settings

## Language

The default language for this project is **Japanese**. Responses, commit messages, PR descriptions, etc. should be written in Japanese unless the user explicitly specifies English.

## Skills

The `./skills/` directory contains skill definitions organized by language (`ja/`, `en/`). These are **reference files** and must **not** be registered as commands or slash commands at startup. They are intended to be copied or symlinked into each project.

## Skill Authoring Guidelines

- New skills must be created in both `ja/` and `en/`
- Skill content must follow these rules:
  - Do not assume or reference any specific repository or project
  - Respect the LLM files and SKILL rules of the target repository where the skill is executed; do not write anything that would conflict with them
  - Ensure the skill works universally across any project
