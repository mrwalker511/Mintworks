# Mintworks

Mintworks is a factory that turns an approved spec into a tested MCP server (Python) or Agent Skill (a SKILL.md folder with scripts and assets).

Status: day 1 bootstrap. Target is v0.1.0 on Jan 4, 2027. See [docs/PLAN.md](docs/PLAN.md) and [docs/ROADMAP.md](docs/ROADMAP.md).

## Layout

| Path | Purpose | Owner |
| --- | --- | --- |
| `src/` | Mintworks code | Claude |
| `harness/` | Check harness | Claude |
| `ci/` | CI support scripts | Claude |
| `templates/` | Server and skill templates | Claude |
| `skills/` | Agent Skills | Duet |
| `evals/cases/` | Agent eval cases | Duet |
| `docs/` | Plan, decisions, roadmap, guides | Duet |

## Documentation

- [docs/GUIDE.md](docs/GUIDE.md): how to work with and use Mintworks, with what works today marked apart from what is planned.
- [docs/REFERENCE.md](docs/REFERENCE.md): commands, settings, spec and eval formats, CI.
- [harness/README.md](harness/README.md): the check harness in depth.

## Develop

```
pip install -r requirements-dev.txt
pre-commit install
make check
```

`make check` runs every automatable check locally with no stubs. Needs Python 3.12, Node 22 and gitleaks; see [harness/README.md](harness/README.md).

## License

Apache 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
