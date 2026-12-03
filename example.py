"""Minimal yatr example: layer two configs, set runtime values, render snippets.

Run from the repository root:

    python example.py

The result is written to output/<hostname>.cfg.
"""

import logging
from pathlib import Path

from yatr import Config, ConfigRenderer

ROOT = Path(__file__).parent
CONFIG_DIR = ROOT / "configs"
SNIPPET_DIR = ROOT / "snippets"
OUTPUT_DIR = ROOT / "output"


def main() -> None:
    # yatr logs loaded files, overwritten variables and render counts
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(message)s")

    # 1. Load config layers; later files override earlier ones
    config = Config()
    config.load_config(CONFIG_DIR / "base.yaml")
    config.load_config(CONFIG_DIR / "site-zurich.yaml")

    # 2. Optional: merge extra variables from code
    config.set_vars({"snmp": {"community": "s3cr3t"}})

    # 3. Supply the values listed under `required`, then verify all are set
    hostname = "sw-zrh-01"
    config.set_params({"hostname": hostname, "mgmt_ip": "10.0.0.10"})
    config.check_required()

    # 4. Render every snippet listed under `snippets`
    renderer = ConfigRenderer(SNIPPET_DIR)
    rendered = renderer.render_snippets(config)

    # 5. Write the output
    OUTPUT_DIR.mkdir(exist_ok=True)
    output_file = OUTPUT_DIR / f"{hostname}.cfg"
    output_file.write_text("\n".join(rendered.values()))
    print(f"\nwrote {output_file.relative_to(ROOT)}:\n")
    print(output_file.read_text())


if __name__ == "__main__":
    main()
