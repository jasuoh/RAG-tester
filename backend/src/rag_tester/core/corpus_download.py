"""Downloads vLLM 0.10.1 from GitHub when the student has no copy."""

import logging
import shutil
from pathlib import Path

from rag_tester.core.archives import ArchiveError, unpack
from rag_tester.core.corpus import CORPUS_NAME
from rag_tester.core.downloads import Download, DownloadError, fetch

# The same files as in the archive that 42 hands out.
CORPUS = Download(
    url="https://github.com/vllm-project/vllm/archive/refs/tags/v0.10.1.tar.gz",
    sha256="fd4b47c2c4154d8cc3dd9e70abd2855903e5f837e806dd846ab2a2e49d4bf567",
)

log = logging.getLogger(__name__)


def download_corpus(cache: Path) -> Path | None:
    """Return the downloaded corpus, or None if that is impossible."""
    folder = cache / f"corpus-{CORPUS.sha256[:12]}"
    ready = folder / CORPUS_NAME
    if ready.is_dir():
        return ready
    partial = cache / "corpus-partial"
    shutil.rmtree(partial, ignore_errors=True)
    try:
        unpack(fetch(CORPUS, cache / "downloads"), partial)
    except (DownloadError, ArchiveError) as error:
        log.warning("%s", error)
        return None
    partial.rename(folder)
    return ready
