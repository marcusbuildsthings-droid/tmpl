# tmpl-cli — Template Rendering CLI

Render Jinja2 templates from files or inline strings with data from JSON, YAML, env vars, or CLI flags.

## Quick Reference

| Command | Purpose |
|---------|---------|
| `tmpl render FILE -d data.json` | Render template with data |
| `tmpl render "{{x}}" --set x=val` | Render inline template |
| `tmpl render tpl.txt --env` | Render with all env vars |
| `tmpl vars FILE` | List variables used |
| `tmpl validate FILE` | Check syntax |
| `tmpl check FILE -d data.json` | Verify all vars provided |

## Common Patterns

```bash
# Config generation
tmpl render nginx.conf.j2 -d prod.json -o /etc/nginx/sites/app.conf

# Inline rendering
tmpl render "DB_URL={{host}}:{{port}}/{{db}}" --set host=localhost --set port=5432 --set db=myapp

# Multiple data sources (later overrides earlier)
tmpl render deploy.yaml -d defaults.json -d env-specific.json --set version=1.2.3

# Environment variables with prefix
APP_HOST=localhost APP_PORT=8080 tmpl render app.conf --env-prefix APP_

# Pipe template from stdin
echo "Hello {{name}}" | tmpl render - --set name=World

# List what variables a template needs
tmpl vars config.j2
# → db_host
# → db_port
# → app_name

# Strict mode (error on undefined)
tmpl render config.j2 -d data.json --strict
```

## Data Priority (low → high)
1. `-d` data files (repeatable)
2. `--env` / `--env-prefix`
3. `--set key=value` (repeatable)

## Prerequisites
- `pip install tmpl-cli` (add `[yaml]` for YAML support)
