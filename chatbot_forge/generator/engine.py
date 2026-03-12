import json
import shutil
from pathlib import Path
from typing import Callable, Optional

from chatbot_forge.config.schema import ChatbotConfig
from chatbot_forge.generator.renderer import Renderer, build_context
from chatbot_forge.generator.file_manifest import get_manifest


class GeneratorEngine:
    def __init__(
        self,
        config: ChatbotConfig,
        on_progress: Optional[Callable[[str, float], None]] = None,
    ) -> None:
        self.config = config
        self.renderer = Renderer()
        self.context = build_context(config)
        self.on_progress = on_progress or (lambda msg, pct: None)

    def generate(self) -> Path:
        output_root = Path(self.config.output_dir) / self.config.project_name
        output_root.mkdir(parents=True, exist_ok=True)

        # Create runtime directories early so file copy can target them
        if self.config.enable_rag:
            (output_root / "data").mkdir(exist_ok=True)
            (output_root / "chroma_db").mkdir(exist_ok=True)

        # Copy local data files BEFORE rendering so ingest.py gets ./data/ paths
        config_dict = self._copy_data_files(output_root)
        self.context["data_sources"] = config_dict.get("data_sources", self.context["data_sources"])

        manifest = get_manifest(self.config)
        total = len(manifest)

        for i, tf in enumerate(manifest):
            self.on_progress(f"Writing {tf.output}", i / total)
            dest = output_root / tf.output
            self.renderer.render_to_file(tf.template, dest, self.context)

        # Ensure all __init__.py stubs exist
        for pkg_dir in [
            "app/routers",
            "app/services",
            "app/models",
            "app/core",
        ]:
            init = output_root / pkg_dir / "__init__.py"
            init.parent.mkdir(parents=True, exist_ok=True)
            if not init.exists():
                init.write_text("")

        # Save config (with updated relative paths) for editing later
        (output_root / "chatbot_config.json").write_text(
            json.dumps(config_dict, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        self.on_progress("Done!", 1.0)
        return output_root

    def _copy_data_files(self, output_root: Path) -> dict:
        """Copy local data files into <project>/data/ and return updated config dict."""
        config_dict = self.config.model_dump(mode="json")
        data_dir = output_root / "data"
        updated_sources = []
        any_copied = False

        for ds in config_dict.get("data_sources", []):
            path_or_url: str = ds.get("path_or_url", "")
            # Skip URLs — nothing to copy
            if path_or_url.startswith(("http://", "https://")):
                updated_sources.append(ds)
                continue
            src = Path(path_or_url)
            if src.exists() and src.is_file():
                # Prefer the stored original filename, fall back to the file's own name
                target_name = ds.get("source_filename") or src.name
                data_dir.mkdir(parents=True, exist_ok=True)
                dest = data_dir / target_name
                if src.resolve() != dest.resolve():
                    shutil.copy2(src, dest)
                ds = dict(ds)
                ds["path_or_url"] = f"./data/{target_name}"
                any_copied = True
            updated_sources.append(ds)

        if any_copied:
            config_dict["data_sources"] = updated_sources
        return config_dict
