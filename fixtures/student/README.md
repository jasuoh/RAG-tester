*This project has been created as part of the 42 curriculum by fake.*

# Fake RAG

## Description

A small but correct answer to the subject. The tester uses it to test itself.

## Instructions

Run `make install`, then `uv run python -m src index`.

## Resources

- Robertson and Zaragoza, The Probabilistic Relevance Framework: BM25 and Beyond

AI was used to write this fixture.

## System architecture

Files are chunked, indexed, ranked and turned into an answer.

## Chunking strategy

Python splits at top-level definitions, Markdown at headings.

## Retrieval method

BM25 over words and identifier parts.

## Performance analysis

Recall@5 is above 0.80 on the mini datasets.

## Design decisions

`Qwen/Qwen3-0.6B` is the default model of the subject. This fixture replaces it
with sentence extraction, so that tests need no download.

## Challenges faced

Staying small.

## Example usage

    uv run python -m src search "How large is the cache?" --k 5
