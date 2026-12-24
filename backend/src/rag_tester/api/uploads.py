"""Takes 42's files from the browser when they are not in the project."""

import re
import shutil
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path

from pydantic import ValidationError

from rag_tester.core.archives import ArchiveError, is_archive, unpack
from rag_tester.core.corpus import DATASETS, MOULINETTES, find_data
from rag_tester.core.schemas import Dataset, explain, load_dataset

MOST_BYTES = 1_000_000_000
DATASET_FILES = frozenset(name for _, name in DATASETS)


class UploadError(Exception):
    """The file is not used. The message is for the student."""


class TooLarge(UploadError):
    """The file is larger than anything 42 hands out."""


def clean_name(name: str) -> str:
    """Return a file name that cannot leave its folder."""
    last = re.split(r"[/\\]", name)[-1]
    return re.sub(r"[^\w.-]", "_", last).lstrip(".") or "file"


async def receive(stream: AsyncIterator[bytes], name: str, scratch: Path) -> Path:
    """Write the body to disk in pieces. Returns the file, alone in a new folder."""
    scratch.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="upload-", dir=scratch))
    size = 0
    try:
        with (folder / clean_name(name)).open("wb") as file:
            async for piece in stream:
                size += len(piece)
                if size > MOST_BYTES:
                    raise TooLarge("Files can be up to 1 GB.")
                file.write(piece)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder / clean_name(name)


def accept(file: Path, uploads: Path) -> list[str]:
    """Keep the parts that 42 hands out. Returns which ones were found."""
    folder = file.parent / "content"
    name = re.sub(r"(\.tar\.gz|\.tgz|\.zip)$", "", file.name, flags=re.IGNORECASE)
    if is_archive(file.name):
        try:
            unpack(file, folder / name)
        except ArchiveError as error:
            raise UploadError(str(error)) from error
    elif file.name in DATASET_FILES:
        kind = "Answered" if _dataset(file).truth else "Unanswered"
        name = f"{kind}-{file.stem}"
        place = folder / name / f"{kind}Questions"
        place.mkdir(parents=True)
        file.rename(place / file.name)
    elif file.name in MOULINETTES:
        name = "moulinette-file"
        (folder / name).mkdir(parents=True)
        file.rename(folder / name / file.name)
    else:
        raise UploadError(
            "This is not a file from 42. Add vllm-0.10.1.zip, datasets_public.zip, "
            "moulinette.zip or a file from them."
        )
    found = {key: path for key, path in find_data([folder]).model_dump().items() if path}
    if not found:
        raise UploadError("No file from 42 was found in this archive.")
    for field in DATASETS.values():
        if field in found:
            _dataset(found[field])
    uploads.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(uploads / name, ignore_errors=True)
    (folder / name).rename(uploads / name)
    return sorted(found)


def _dataset(file: Path) -> Dataset:
    try:
        dataset = load_dataset(file)
    except ValidationError as error:
        first = error.errors()[0]
        raise UploadError(f"{file.name}: {explain(first['loc'], first['msg'])}") from error
    if not dataset.rag_questions:
        raise UploadError(f"{file.name} has no questions.")
    return dataset
