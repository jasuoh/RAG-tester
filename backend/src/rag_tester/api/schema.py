"""Prints the API description from which the page's types are generated."""

import json
import tempfile
from pathlib import Path

from rag_tester.api.main import Settings, create_app


def main() -> None:
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        settings = Settings(project=folder, project_name="", storage=folder, page=folder)
        print(json.dumps(create_app(settings).openapi(), indent=2))


if __name__ == "__main__":
    main()
