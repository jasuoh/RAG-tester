"""Sentences for made-up facts, each with a direct and a reworded question.

The reworded question shares no word with the fact except its name, so finding it
takes more than counting equal words.
"""

import re

from pydantic import BaseModel


class Template(BaseModel):
    """`{name}` and `{value}` are filled in for every rehearsal."""

    noun: str
    sentence: str
    question: str
    reworded: str


def _docs(noun: str, sentence: str, question: str, reworded: str) -> Template:
    return Template(noun=noun, sentence=sentence, question=question, reworded=reworded)


DOCS = [
    _docs(
        "cache",
        "The {name} evicts entries after exactly {value} seconds.",
        "After how many seconds does the {name} evict entries?",
        "How long can something stay in the {name} until it is thrown out?",
    ),
    _docs(
        "gateway",
        "The {name} accepts at most {value} parallel connections.",
        "How many parallel connections does the {name} accept?",
        "What is the largest number of clients the {name} can serve simultaneously?",
    ),
    _docs(
        "scheduler",
        "The {name} runs a full cleanup every {value} steps.",
        "Every how many steps does the {name} run a full cleanup?",
        "How often does the {name} tidy everything?",
    ),
    _docs(
        "buffer",
        "The {name} holds {value} tokens before it is flushed to disk.",
        "How many tokens does the {name} hold before it is flushed to disk?",
        "What amount of text fits into the {name} until its content gets saved?",
    ),
    _docs(
        "tracer",
        "The {name} writes its reports to port {value} by default.",
        "To which port does the {name} write its reports by default?",
        "Which network number must I open to receive what the {name} sends?",
    ),
    _docs(
        "loader",
        "The {name} retries a failed download {value} times before it gives up.",
        "How many times does the {name} retry a failed download?",
        "How persistent is the {name} when fetching something goes wrong?",
    ),
    _docs(
        "arena",
        "The {name} reserves {value} megabytes of memory at startup.",
        "How many megabytes of memory does the {name} reserve at startup?",
        "How much RAM is claimed by the {name} when launching?",
    ),
    _docs(
        "planner",
        "The {name} splits long prompts into pieces of {value} characters.",
        "Into pieces of how many characters does the {name} split long prompts?",
        "How big are the parts that the {name} cuts lengthy input down to?",
    ),
    _docs(
        "watchdog",
        "The {name} restarts a silent worker after {value} milliseconds.",
        "After how many milliseconds does the {name} restart a silent worker?",
        "How patient is the {name} with a process that stopped responding?",
    ),
    _docs(
        "router",
        "The {name} sends {value} requests to one replica before it switches.",
        "How many requests does the {name} send to one replica before it switches?",
        "When does the {name} move on to another server?",
    ),
    _docs(
        "sampler",
        "The {name} starts with a random seed of {value} unless told otherwise.",
        "With which random seed does the {name} start?",
        "Which initial number makes output of the {name} repeatable?",
    ),
    _docs(
        "archive",
        "The {name} keeps the last {value} log files and deletes older ones.",
        "How many log files does the {name} keep?",
        "What is the size of the history stored by the {name}?",
    ),
    _docs(
        "profiler",
        "The {name} was tested with batches of up to {value} images.",
        "With batches of up to how many images was the {name} tested?",
        "What is the biggest group of pictures the {name} has proven to handle?",
    ),
]

CODE = [
    _docs(
        "Cache",
        'class {name}:\n    """Evicts entries after exactly {value} seconds."""',
        "After how many seconds does {name} evict entries?",
        "How long can something stay in {name} until it is thrown out?",
    ),
    _docs(
        "Pool",
        "class {name}:\n    max_connections = {value}",
        "What is the value of max_connections in {name}?",
        "How many clients can {name} serve simultaneously?",
    ),
    _docs(
        "Client",
        "class {name}:\n    def __init__(self, timeout_ms: int = {value}) -> None:\n"
        "        self.timeout_ms = timeout_ms",
        "What is the default timeout_ms of {name}?",
        "How patient is {name} when nobody changes its settings?",
    ),
    _docs(
        "Queue",
        'class {name}:\n    """Refuses new requests once {value} are waiting."""',
        "How many requests may be waiting before {name} refuses new ones?",
        "At which backlog does {name} turn work away?",
    ),
    _docs(
        "Buffer",
        "class {name}:\n    capacity_tokens = {value}",
        "What is the capacity_tokens of {name}?",
        "How much text fits into {name}?",
    ),
    _docs(
        "Loader",
        "class {name}:\n    def fetch(self, path: str, retries: int = {value}) -> bool:\n"
        "        return bool(path) and retries > 0",
        "How many retries does the fetch method of {name} make by default?",
        "How persistent is {name} if downloading something goes wrong?",
    ),
    _docs(
        "Arena",
        'class {name}:\n    """Reserves {value} megabytes when the engine starts."""',
        "How many megabytes does {name} reserve when the engine starts?",
        "How much RAM is claimed by {name} at launch?",
    ),
    _docs(
        "Exporter",
        "class {name}:\n    port = {value}",
        "Which port does {name} use?",
        "Which network number must I open to reach {name}?",
    ),
    _docs(
        "Splitter",
        "class {name}:\n    def split(self, text: str, size: int = {value}) -> list[str]:\n"
        "        return [text[i : i + size] for i in range(0, len(text), size)]",
        "What is the default size in the split method of {name}?",
        "How big are the parts that {name} cuts its input down to?",
    ),
    _docs(
        "Monitor",
        "class {name}:\n    check_interval_steps = {value}",
        "What is the check_interval_steps of {name}?",
        "How often does {name} look whether everything is fine?",
    ),
]

SYLLABLES = re.findall(
    r"\w+",
    """
    bar bel bor dak del dor dran fel fim gar gol grum hul jor kel kov lum mek mir nax nor
    ost pel plon qua quil rax rov sul tan tor tuv vek vim vor vren wex yar zan zor
    """,
)
MENTIONS = [
    "The {name} was reviewed by the maintainers and will move to another module soon.",
    "See the meeting notes for open questions about the {name}.",
    "The {name} is not part of this release and has no settings here.",
    "Nobody has measured the {name} on older hardware yet.",
]

# Everyday Japanese, three bytes for each character, without any numbers.
MANY_BYTES = [
    "この文書は開発者向けの覚え書きです。設定を変更する前に、必ず現在の状態を保存してください。",
    "問題が起きた場合は、記録を確認してから再起動してください。原因が分からない時は担当者に連絡します。",
    "計算の順序は装置によって異なることがあります。結果が少し違っても、誤りとは限りません。",
    "古い版から移行する時は、手順を一つずつ確かめながら進めることをお勧めします。",
    "ここに書かれた内容は、将来の版で予告なく変わる可能性があります。最新の説明も参照してください。",
]
