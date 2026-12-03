# yatr

**y**et **a**nother **t**emplate **r**enderer: render Jinja2 snippets from layered YAML configs.

## Install

```bash
pip install git+https://github.com/Lufu251/yatr.git@v0.1.0
```

Or in `pyproject.toml`:

```toml
dependencies = ["yatr @ git+https://github.com/Lufu251/yatr.git@v0.1.0"]
```

## Usage

```python
from pathlib import Path
from yatr import Config, ConfigRenderer

config = Config()
config.load_config(Path("configs/base.yaml"))         # load layers, later ones win
config.load_config(Path("configs/site-zurich.yaml"))
config.set_vars({"snmp": {"community": "s3cr3t"}})    # merge vars from code
config.set_params({"hostname": "sw-zrh-01", "mgmt_ip": "10.0.0.10"})
config.check_required()                               # raises if a required value is missing

rendered = ConfigRenderer(Path("snippets")).render_snippets(config)  # {name: text}
```

See [`example.py`](example.py) with [`configs/`](configs) and [`snippets/`](snippets) for a runnable version:

```bash
python example.py   # writes output/sw-zrh-01.cfg
```

## Config files

Three kinds of top-level keys:

```yaml
snippets:            # templates to render, in order (snippets/<name>.j2)
  - system
  - ntp

required:            # values set at runtime via set_params(), each written to all listed paths
  hostname:
    - system.hostname
    - snmp.name

system:              # any other key is a section of template variables
  domain: example.net
```

When layering configs:

- `snippets` are appended; duplicates are skipped.
- `required` paths are added to the existing names.
- Sections are merged **one level deep**: keys inside a dict section are merged, anything else (lists, scalars) replaces the whole section. Every overwrite is logged as a warning.

## Templates

Snippets are Jinja2 templates named `<name>.j2`, rendered with all config sections as variables.
Undefined variables raise an error (`StrictUndefined`); use `| default(...)` for optional values.
`trim_blocks` and `lstrip_blocks` are enabled, so `{% %}` tags don't leave blank lines.

```jinja
{% for server in ntp.servers %}
ntp server {{ server }}
{% endfor %}
```

## API

| Method | Description |
|---|---|
| `Config.load_config(path)` | Merge a YAML file |
| `Config.set_vars(dict)` | Merge sections from code |
| `Config.set_snippets(list)` | Append snippet names |
| `Config.set_required(dict)` | Add required names and their paths |
| `Config.set_params(dict)` | Set values of required names |
| `Config.check_required()` | Raise `ValueError` if a required value is missing |
| `ConfigRenderer(snippet_dir)` | Create a renderer for a snippet directory |
| `ConfigRenderer.render_snippet(name, config)` | Render one snippet |
| `ConfigRenderer.render_snippets(config)` | Render all snippets in `config.snippets` |

yatr logs via the standard `logging` module (logger `yatr.generator`).

## Releasing

```bash
./release.sh 0.2.0
```

Bumps the version in `pyproject.toml`, builds, commits, tags `v0.2.0`, pushes and creates a GitHub release.
Requires a clean `main` in sync with `origin`, the [GitHub CLI](https://cli.github.com) (`gh auth login`) and `pip install build`.

## License

MIT
