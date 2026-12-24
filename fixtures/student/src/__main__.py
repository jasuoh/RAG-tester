"""Command line interface."""

import sys
from pathlib import Path
from typing import TypeVar

import fire
from pydantic import BaseModel
from tqdm import tqdm

from . import engine, server
from .models import (
    AnsweredQuestion,
    MinimalAnswer,
    MinimalSearchResults,
    MinimalSource,
    RagDataset,
    StudentSearchResults,
    StudentSearchResultsAndAnswer,
)

Model = TypeVar("Model", bound=BaseModel)


def load(path: str, model: type[Model]) -> Model:
    """Read and validate a JSON file."""
    return model.model_validate_json(Path(str(path)).read_bytes())


def save(source: str, directory: str, content: BaseModel) -> None:
    """Write a result next to others, named after its input."""
    target = Path(str(directory)) / Path(str(source)).name
    engine.write(target, content.model_dump_json(indent=2))
    print(f"Saved results to {target}")


def overlaps(found: MinimalSource, wanted: MinimalSource) -> bool:
    """Tell whether two ranges overlap enough to count."""
    shared = min(
        found.last_character_index, wanted.last_character_index
    ) - max(found.first_character_index, wanted.first_character_index)
    total = max(
        found.last_character_index, wanted.last_character_index
    ) - min(found.first_character_index, wanted.first_character_index)
    same_file = found.file_path == wanted.file_path
    return same_file and shared > 0 and shared / total >= 0.05


class Cli:
    """Question answering over the vLLM source code."""

    def index(self, max_chunk_size: int = 2000) -> None:
        """Build the index."""
        changed = engine.build_index(max_chunk_size)
        print(f"Ingestion complete! {changed} files indexed.")

    def search(self, query: str, k: int = 5, method: str = "lexical") -> None:
        """Print the best sources for one question."""
        searcher = engine.Searcher()
        result = MinimalSearchResults(
            question_id="query",
            question=str(query),
            retrieved_sources=searcher.search(str(query), k, method),
        )
        searcher.save_cache()
        print(result.model_dump_json(indent=2))

    def search_dataset(self, dataset_path: str, save_directory: str,
                       k: int = 5, method: str = "lexical") -> None:
        """Search all questions of a dataset."""
        questions = load(dataset_path, RagDataset).rag_questions
        searcher = engine.Searcher()
        results = [
            MinimalSearchResults(
                question_id=q.question_id,
                question=q.question,
                retrieved_sources=searcher.search(q.question, k, method),
            )
            for q in tqdm(questions, desc="Searching")
        ]
        searcher.save_cache()
        output = StudentSearchResults(search_results=results, k=k)
        save(dataset_path, save_directory, output)

    def answer(self, query: str, k: int = 5, method: str = "lexical") -> None:
        """Answer one question."""
        sources = engine.Searcher().search(str(query), k, method)
        result = MinimalAnswer(
            question_id="query",
            question=str(query),
            retrieved_sources=sources,
            answer=engine.answer(str(query), sources),
        )
        print(result.model_dump_json(indent=2))

    def answer_dataset(self, student_search_results_path: str,
                       save_directory: str) -> None:
        """Answer all questions of a search result file."""
        search = load(student_search_results_path, StudentSearchResults)
        answers = [
            MinimalAnswer(
                **item.model_dump(),
                answer=engine.answer(item.question, item.retrieved_sources),
            )
            for item in tqdm(search.search_results, desc="Answering")
        ]
        output = StudentSearchResultsAndAnswer(
            search_results=answers, k=search.k
        )
        save(student_search_results_path, save_directory, output)

    def evaluate(self, student_search_results_path: str,
                 dataset_path: str) -> None:
        """Print recall against a dataset with reference sources."""
        search = load(student_search_results_path, StudentSearchResults)
        dataset = load(dataset_path, RagDataset)
        found = {
            r.question_id: r.retrieved_sources for r in search.search_results
        }
        questions = [
            q for q in dataset.rag_questions
            if isinstance(q, AnsweredQuestion) and q.sources
        ]
        if not questions:
            raise engine.RagError("the dataset has no reference sources")
        for k in (1, 3, 5, 10):
            shares = [
                sum(
                    any(overlaps(f, wanted)
                        for f in found.get(q.question_id, [])[:k])
                    for wanted in q.sources
                ) / len(q.sources)
                for q in questions
            ]
            print(f"Recall@{k}: {sum(shares) / len(shares):.3f}")

    def serve(self, port: int = 8000) -> None:
        """Serve the HTTP API."""
        server.serve(port)


def main() -> None:
    """Run a command and turn problems into messages."""
    try:
        fire.Fire(Cli)
    except KeyboardInterrupt:
        sys.exit("Stopped")
    except Exception as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
