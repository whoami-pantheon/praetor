# Praetor

Skills for AI agents. Most of them are ways of thinking rather than steps for a task: how to model a problem, weigh a
decision, or look past the usual answer. A few do practical jobs, such as checking a stranger's skill before you install
it.

Praetor is not meant to replace your reasoning. It is meant to show you things you might not see.

A skill is a folder with a `SKILL.md` file: instructions your agent reads when a request fits.

## Try it

### Claude Code

```bash
claude plugin marketplace add whoami-pantheon/praetor
```

```bash
claude plugin install praetor@praetor
```

That installs all 14 skills. They appear with a `praetor:` prefix, such as `praetor:reality-modeling`, and take effect in
your next session. Inside a session you can type `/plugin marketplace add` and `/plugin install` instead.

To get later changes:

```bash
claude plugin marketplace update praetor
```

```bash
claude plugin update praetor@praetor
```

The first command works because of the manifest, [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json).
It lets Claude Code use this repository as a plugin source, so you do not have to copy folders. The skills work without
it.

### Other agents, or copying by hand

This copies all 14 skills into Claude Code's skills folder. For another agent, change that folder. **It overwrites any
skill of yours that has the same folder name.**

```bash
git clone https://github.com/whoami-pantheon/praetor.git
```

```bash
mkdir -p ~/.claude/skills && find praetor/skills -name SKILL.md -exec sh -c 'cp -R "$(dirname "$1")" ~/.claude/skills/' _ {} \;
```

For one skill, copy just its folder, plus the folders of the skills it requires.

Skills are instructions your agent will follow, so read them before you install them. That goes for these too.

## Catalog

"Requires" comes from each skill's header. Your agent may not act on it, so install those skills yourself.

### Foundation: how to think

| Skill | Use it to | Requires |
|---|---|---|
| [reality-modeling](skills/foundation/reality-modeling/SKILL.md) | Work out what is really going on, and test it against competing explanations | |
| [executive-principles](skills/foundation/executive-principles/SKILL.md) | Apply the basic rules of sound judgment: scarcity, opportunity cost, reversibility | |
| [frontier-exploration](skills/foundation/frontier-exploration/SKILL.md) | Look for better solutions than current practice, without leaving what is possible | reality-modeling, executive-principles |
| [conceptual-transduction](skills/foundation/conceptual-transduction/SKILL.md) | Borrow a mechanism from another field and test whether it really applies | reality-modeling, executive-principles |

### Executive: how to decide and design

| Skill | Use it to | Requires |
|---|---|---|
| [executive-decision-making](skills/executive/executive-decision-making/SKILL.md) | Choose between options and decide what happens next | reality-modeling |
| [strategic-architecture](skills/executive/strategic-architecture/SKILL.md) | Design a structure that lasts: a system, product, organisation or plan | reality-modeling |
| [strategic-positioning](skills/executive/strategic-positioning/SKILL.md) | Decide where something should sit among its competitors and partners | reality-modeling, executive-principles |
| [institution-design](skills/executive/institution-design/SKILL.md) | Build an organisation that keeps working after its founders leave | reality-modeling, executive-principles |
| [human-systems](skills/executive/human-systems/SKILL.md) | Understand how groups behave: incentives, trust, culture, conflict | reality-modeling, executive-principles |

### Domain: specific fields

| Skill | Use it to | Requires |
|---|---|---|
| [ai-security-engineer](skills/domain-layer/cybersecurity/ai-security-engineer/SKILL.md) | Threat model and review systems built on language models and agents | reality-modeling |
| [skill-cleanse](skills/domain-layer/cybersecurity/skill-cleanse/SKILL.md) | Check a skill, plugin, hook or MCP server before you install it | |
| [editorial-carousel](skills/domain-layer/design/editorial-carousel/SKILL.md) | Make a LinkedIn carousel, exported as images and a PDF. Needs Node.js and Chrome or Edge | |
| [quiet-enterprise-design-language](skills/domain-layer/design/web-design/design-styles/quiet-enterprise-design-language/SKILL.md) | Design calm, trustworthy interfaces for business software | |

### Utility

| Skill | Use it to | Requires |
|---|---|---|
| [alexandria](skills/utility/alexandria/SKILL.md) | Find which of your skills fit a task, and in what order. Also called "the librarian". Needs Python 3 | |

## Not here yet

`frontier-exploration` and `conceptual-transduction` list two optional skills, `mental-models` and
`knowledge-synthesis`, that are not in this repository yet. Both work without them.

## Licence

Copyright 2026 Clive Akporube. There are two licences, one for the writing and one for the code.

| What | Licence | If you share it |
|---|---|---|
| Skills, reference notes, images and this README | [CC BY 4.0](LICENSE-CC-BY-4.0) | Credit Clive Akporube, link to the licence and say what you changed |
| Code: the `.py` and `.js` scripts, and the carousel template | [Apache 2.0](LICENSE-APACHE) | Keep the licence and the [NOTICE](NOTICE) file, and mark the files you changed |

You may use, change and sell both. A credit can read: "Praetor by Clive Akporube,
https://github.com/whoami-pantheon/praetor".
