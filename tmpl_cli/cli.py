"""tmpl-cli - Render Jinja2 templates from the command line."""

import json
import os
import sys
from pathlib import Path

import click
from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    UndefinedError,
    TemplateSyntaxError,
    BaseLoader,
    TemplateNotFound,
)


class StringLoader(BaseLoader):
    """Load a template from a string."""

    def __init__(self, source):
        self.source = source

    def get_source(self, environment, template):
        return self.source, None, lambda: True


def _load_data_file(path):
    """Load JSON or YAML data file."""
    p = Path(path)
    text = p.read_text()
    if p.suffix in (".yaml", ".yml"):
        try:
            import yaml
        except ImportError:
            raise click.ClickException(
                "PyYAML required for YAML files: pip install tmpl-cli[yaml]"
            )
        return yaml.safe_load(text) or {}
    else:
        return json.loads(text)


def _build_context(data_files, set_vars, env_prefix, use_env):
    """Build template context from all sources."""
    ctx = {}

    # Load data files (in order, later overrides earlier)
    for df in data_files or []:
        ctx.update(_load_data_file(df))

    # Environment variables
    if use_env:
        ctx.update(os.environ)
    elif env_prefix:
        prefix = env_prefix
        for k, v in os.environ.items():
            if k.startswith(prefix):
                ctx[k[len(prefix):]] = v

    # --set key=value (highest priority)
    for sv in set_vars or []:
        if "=" not in sv:
            raise click.ClickException(f"Invalid --set format: {sv} (expected key=value)")
        k, v = sv.split("=", 1)
        # Try to parse as JSON for typed values
        try:
            v = json.loads(v)
        except (json.JSONDecodeError, ValueError):
            pass
        ctx[k] = v

    return ctx


def _make_env(template_path=None, strict=False):
    """Create Jinja2 environment."""
    kwargs = {}
    if strict:
        kwargs["undefined"] = StrictUndefined
    if template_path:
        kwargs["loader"] = FileSystemLoader(str(Path(template_path).parent))
    return Environment(**kwargs)


@click.group()
@click.version_option(package_name="tmpl-cli")
def main():
    """Render Jinja2 templates from the command line."""


@main.command()
@click.argument("template")
@click.option("-d", "--data", multiple=True, help="Data file (JSON/YAML). Repeatable.")
@click.option("-s", "--set", "set_vars", multiple=True, help="Set variable (key=value). Repeatable.")
@click.option("-o", "--output", help="Output file (default: stdout).")
@click.option("--env", is_flag=True, help="Include all environment variables.")
@click.option("--env-prefix", help="Include env vars with this prefix (prefix stripped).")
@click.option("--strict", is_flag=True, help="Error on undefined variables.")
@click.option("--json-out", "json_out", is_flag=True, help="Wrap output in JSON object.")
def render(template, data, set_vars, output, env, env_prefix, strict, json_out):
    """Render a template file or inline string.

    TEMPLATE can be a file path or an inline template string (use - for stdin).
    """
    ctx = _build_context(data, set_vars, env_prefix, env)

    tmpl_path = Path(template)
    if template == "-":
        source = sys.stdin.read()
        jenv = Environment(
            loader=StringLoader(source),
            **({"undefined": StrictUndefined} if strict else {}),
        )
        t = jenv.get_template("")
    elif tmpl_path.is_file():
        jenv = _make_env(template, strict)
        t = jenv.get_template(tmpl_path.name)
    else:
        # Treat as inline template string
        jenv = Environment(
            loader=StringLoader(template),
            **({"undefined": StrictUndefined} if strict else {}),
        )
        t = jenv.get_template("")

    try:
        result = t.render(ctx)
    except UndefinedError as e:
        raise click.ClickException(f"Undefined variable: {e}")
    except TemplateSyntaxError as e:
        raise click.ClickException(f"Template syntax error: {e}")

    if json_out:
        result = json.dumps({"rendered": result})

    if output:
        Path(output).write_text(result)
        click.echo(f"Written to {output}", err=True)
    else:
        click.echo(result)


@main.command()
@click.argument("template")
def vars(template):
    """List variables used in a template.

    TEMPLATE can be a file path or inline string.
    """
    from jinja2 import meta

    tmpl_path = Path(template)
    if template == "-":
        source = sys.stdin.read()
    elif tmpl_path.is_file():
        source = tmpl_path.read_text()
    else:
        source = template

    jenv = Environment()
    try:
        ast = jenv.parse(source)
    except TemplateSyntaxError as e:
        raise click.ClickException(f"Template syntax error: {e}")

    variables = sorted(meta.find_undeclared_variables(ast))
    for v in variables:
        click.echo(v)


@main.command()
@click.argument("template")
def validate(template):
    """Check template syntax without rendering.

    TEMPLATE can be a file path or inline string.
    """
    tmpl_path = Path(template)
    if template == "-":
        source = sys.stdin.read()
    elif tmpl_path.is_file():
        source = tmpl_path.read_text()
    else:
        source = template

    jenv = Environment()
    try:
        jenv.parse(source)
        click.echo("✓ Valid template")
    except TemplateSyntaxError as e:
        raise click.ClickException(f"Template syntax error on line {e.lineno}: {e.message}")


@main.command()
@click.argument("template")
@click.option("-d", "--data", multiple=True, help="Data file (JSON/YAML).")
@click.option("-s", "--set", "set_vars", multiple=True, help="Set variable (key=value).")
@click.option("--env", is_flag=True, help="Include all environment variables.")
@click.option("--env-prefix", help="Include env vars with prefix.")
@click.option("--strict", is_flag=True, help="Error on undefined variables.")
def check(template, data, set_vars, env, env_prefix, strict):
    """Validate template AND check that all variables are provided.

    Renders with --strict to catch missing variables.
    """
    ctx = _build_context(data, set_vars, env_prefix, env)

    tmpl_path = Path(template)
    if template == "-":
        source = sys.stdin.read()
    elif tmpl_path.is_file():
        source = tmpl_path.read_text()
    else:
        source = template

    jenv = Environment(
        loader=StringLoader(source if not tmpl_path.is_file() else tmpl_path.read_text()),
        undefined=StrictUndefined,
    )

    try:
        t = jenv.get_template("")
        t.render(ctx)
        click.echo("✓ Template valid, all variables provided")
    except TemplateSyntaxError as e:
        raise click.ClickException(f"Syntax error: {e}")
    except UndefinedError as e:
        raise click.ClickException(f"Missing variable: {e}")


if __name__ == "__main__":
    main()
