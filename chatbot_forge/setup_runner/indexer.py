import subprocess
import sys
from pathlib import Path

def index_data(project_path: Path) -> None:
    """Run the generated ingest script to embed data into ChromaDB.

    Data files are already copied to <project>/data/ by the generator engine.
    This function only runs the ingest script to build the ChromaDB embeddings.
    """
    ingest_script = project_path / "ingest" / "ingest.py"
    if not ingest_script.exists():
        return

    subprocess.run(
        [sys.executable, str(ingest_script.resolve())],
        cwd=str(project_path.resolve()),
        check=True,
    )
