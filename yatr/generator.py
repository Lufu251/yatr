"""Render Jinja2 snippets from layered YAML configuration files."""

import copy
import logging
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

logger = logging.getLogger(__name__)


class Config:
    """Configuration data loaded from YAML files or in-memory dicts.

    Sources are layered on top of each other with `load_config` and
    `set_vars`.

    Attributes:
        data: Top-level sections of the configuration, keyed by section name.
        snippets: Names of the snippets to render, without duplicates.
        required: Required names, each mapped to the dotted variable paths
            (e.g. `system.hostname`) it sets, without duplicates.
    """

    def __init__(self) -> None:
        """Create an empty configuration."""
        self.data: dict[str, Any] = {}
        self.snippets: list[str] = []
        self.required: dict[str, list[str]] = {}

    def load_config(self, config_file: Path) -> None:
        """Merge a YAML file into the existing configuration.

        The top-level keys `snippets` and `required` are treated separately.
        `snippets` must be a list of strings and is passed to `set_snippets`.
        `required` must map names to lists of dotted paths and is passed to
        `set_required`. Everything else is passed to `set_vars`. Both keys
        are optional.

        Args:
            config_file: Path to the YAML file to merge in.

        Raises:
            ValueError: If `snippets` or `required` has the wrong format.
        """
        with open(config_file, "r") as file:
            extra = yaml.safe_load(file) or {}

        # pop so these keys do not end up in self.data as variables
        snippets = self._pop_names(extra, "snippets", config_file)
        required = self._pop_required(extra, config_file)

        # log before merging, so overwrite warnings appear below the file name
        logger.info(
            "loaded %s (%d snippets, %d required, %d sections)",
            config_file.name, len(snippets), len(required), len(extra),
        )
        self.set_snippets(snippets)
        self.set_required(required)
        self.set_vars(extra)

    @staticmethod
    def _pop_names(extra: dict[str, Any], key: str, config_file: Path) -> list[str]:
        """Remove `key` from `extra` and return it as a list of strings.

        Raises:
            ValueError: If the value is not a list of strings.
        """
        names = extra.pop(key, None)
        if names is None:
            return []

        if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
            raise ValueError(f"{config_file.name}: '{key}' must be a list of strings")
        return names

    @staticmethod
    def _pop_required(extra: dict[str, Any], config_file: Path) -> dict[str, list[str]]:
        """Remove `required` from `extra` and return it as a name to paths mapping.

        Raises:
            ValueError: If the value is not a dict of lists of strings.
        """
        required = extra.pop("required", None)
        if required is None:
            return {}

        valid = isinstance(required, dict) and all(
            isinstance(paths, list) and all(isinstance(p, str) for p in paths)
            for paths in required.values()
        )
        if not valid:
            raise ValueError(
                f"{config_file.name}: 'required' must map names to lists of variable paths"
            )
        return required

    def set_vars(self, variables: dict[str, Any]) -> None:
        """Merge a dict from memory into the existing variables.

        The merge goes exactly one level deep:

        - A section that does not exist yet is added.
        - If a section is a dict in both the existing and the new data, the
          keys inside it are merged. Keys only present in the existing data
          are kept, and a warning is logged for each key that is overwritten.
        - In all other cases (lists, scalars, mixed types) the whole section
          is replaced and a warning is logged.

        Args:
            variables: Sections to merge in, keyed by section name.
        """
        # deepcopy so later merges don't modify the caller's dict
        variables = copy.deepcopy(variables)

        for section, values in variables.items():
            current = self.data.get(section)

            # New section: nothing to overwrite
            if current is None:
                self.data[section] = values
                continue

            # Both sides are dicts: merge one layer deeper
            if isinstance(current, dict) and isinstance(values, dict):
                for key, value in values.items():
                    if key in current:
                        logger.warning("overwriting variable '%s.%s'", section, key)
                    current[key] = value
                continue

            # Lists or scalars can't be merged, the whole section is replaced
            logger.warning("replacing the whole section '%s'", section)
            self.data[section] = values

    def set_snippets(self, snippets: list[str]) -> None:
        """Add snippet names to the existing list.

        Names that are not in the list yet are appended in the given order.
        A name that is already present is skipped and a warning is logged.
        The position of existing names never changes.

        Args:
            snippets: Snippet names, without the `.j2` extension.
        """
        for name in snippets:
            if name in self.snippets:
                logger.warning(
                    "snippet '%s' is already present, order of the list not changed",
                    name,
                )
                continue
            self.snippets.append(name)

    def set_required(self, required: dict[str, list[str]]) -> None:
        """Add required names and the variable paths they set.

        If a name already exists, its new paths are added to the existing
        ones, so several layers can map the same name to more variables.
        Paths that are already present are skipped.

        Args:
            required: Names mapped to dotted variable paths, for example
                `{"hostname": ["system.hostname", "snmp.description"]}`.
        """
        for name, paths in required.items():
            current = self.required.setdefault(name, [])
            for path in paths:
                if path not in current:
                    current.append(path)

    def set_params(self, params: dict[str, Any]) -> None:
        """Set the value of each required name on all of its variable paths.

        Missing sections and keys along a path are created.

        Args:
            params: Values keyed by required name.

        Raises:
            ValueError: If a name is not listed under `required`.
        """
        unknown = [name for name in params if name not in self.required]
        if unknown:
            raise ValueError(f"unknown required names: {', '.join(unknown)}")

        for name, value in params.items():
            for path in self.required[name]:
                *parents, key = path.split(".")
                target = self.data
                for part in parents:
                    target = target.setdefault(part, {})
                target[key] = copy.deepcopy(value)

    def check_required(self) -> None:
        """Check that every variable path of every required name is set.

        Raises:
            ValueError: If any required name is not fully set. The message
                lists all missing names.
        """
        missing = [
            name
            for name, paths in self.required.items()
            if not all(self._has_path(path) for path in paths)
        ]
        if missing:
            raise ValueError(f"missing required variables: {', '.join(missing)}")
        logger.info("all %d required variables are set", len(self.required))

    def _has_path(self, path: str) -> bool:
        """Return whether the dotted `path` exists in `data`."""
        value: Any = self.data
        for key in path.split("."):
            if not isinstance(value, dict) or key not in value:
                return False
            value = value[key]
        return True


class ConfigRenderer:
    """Renders Jinja2 snippet templates with the values from a `Config`."""

    def __init__(self, snippet_dir: Path) -> None:
        """Set up the Jinja2 environment.

        Args:
            snippet_dir: Directory containing the `<name>.j2` snippet templates.

        Raises:
            RuntimeError: If `snippet_dir` does not exist.
        """
        if not snippet_dir.exists():
            raise RuntimeError("snippets directory does not exist")

        self._env = Environment(
            loader=FileSystemLoader(snippet_dir),
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
            undefined=StrictUndefined,
        )

    def render_snippet(self, name: str, config: Config) -> str:
        """Render a single snippet.

        The template `<name>.j2` is loaded from the snippet directory and
        rendered with the full configuration data.

        Args:
            name: Snippet name, without the `.j2` extension.
            config: The configuration used as template variables.

        Returns:
            The rendered text.

        Raises:
            jinja2.TemplateNotFound: If there is no template for `name`.
            jinja2.UndefinedError: If the template uses a variable that is
                not in the configuration.
        """
        template = self._env.get_template(f"{name}.j2")
        return template.render(config.data)

    def render_snippets(self, config: Config) -> dict[str, str]:
        """Render several snippets.

        Args:
            config: The configuration used as template variables.

        Returns:
            Rendered text per snippet name, in the order of `config.snippets`.

        Raises:
            jinja2.TemplateNotFound: If a name has no matching template.
            jinja2.UndefinedError: If a template uses a variable that is not
                in the configuration.
        """
        rendered = {
            snippet: self.render_snippet(snippet, config) for snippet in config.snippets
        }
        logger.info("rendered %d snippets", len(rendered))
        return rendered
