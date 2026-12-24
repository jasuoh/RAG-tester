"""Facts and questions that mean the same but share no word.

The subjects are far away from vLLM, so that no real page is an equally good match.
"""

import random

from pydantic import BaseModel

from rag_tester.planting.facts import Fact, Folders, Planting, neutral_path

ASKED = 8


class Pair(BaseModel):
    """`{n}` in the fact is filled in for every rehearsal."""

    subject: str
    fact: str
    more: str
    question: str


def _pair(subject: str, fact: str, more: str, question: str) -> Pair:
    return Pair(subject=subject, fact=fact, more=more, question=question)


PAIRS = [
    _pair(
        "lighthouse",
        "The keeper climbs {n} steps every evening to light the lamp.",
        "On foggy nights a horn sounds across the bay.",
        "How much stair walking does the beacon guard do at dusk?",
    ),
    _pair(
        "lighthouse",
        "The tower has {n} red stripes so that sailors recognise it by day.",
        "Its white walls get new paint each spring.",
        "What decoration helps ships' crews identify the beacon in sunshine?",
    ),
    _pair(
        "bakery",
        "The sourdough rests for {n} hours in a cool cellar before it goes into the oven.",
        "Its crust turns dark and crunchy.",
        "How long must bread mixture wait underground prior to baking?",
    ),
    _pair(
        "bakery",
        "At closing time the {n} unsold rolls are given to the school next door.",
        "The children fetch them in a basket.",
        "What happens with leftover pastries?",
    ),
    _pair(
        "beekeeping",
        "Each hive gives about {n} jars of honey in a good summer.",
        "The jars are sold at the village market.",
        "What is the yearly sweet harvest of one bee colony?",
    ),
    _pair(
        "beekeeping",
        "Smoke calms the insects, so the owner carries a burner with {n} pine cones.",
        "A white suit and a net protect the face.",
        "How are bees kept from stinging?",
    ),
    _pair(
        "violins",
        "The maker lets the spruce dry for {n} months before carving it.",
        "Thin shavings cover the whole floor of the workshop.",
        "How old should wood be when an instrument builder begins cutting?",
    ),
    _pair(
        "violins",
        "A finished violin gets {n} thin layers of varnish.",
        "It then hangs near a window until the shine is even.",
        "How often is the fiddle coated with lacquer?",
    ),
    _pair(
        "ferry",
        "The ferry can take {n} cars and leaves when the tide is high.",
        "Passengers buy tickets from the crew on deck.",
        "How many vehicles fit on the boat?",
    ),
    _pair(
        "ferry",
        "In storms the captain anchors behind the island, {n} metres from the beach.",
        "The harbour stays closed until the waves are lower.",
        "Where does the skipper seek shelter during bad weather?",
    ),
    _pair(
        "vineyard",
        "The grapes are picked by hand on a steep slope with {n} rows.",
        "Machines would tip over there.",
        "How is the wine harvest brought in on the hillside?",
    ),
    _pair(
        "vineyard",
        "Sheep graze between the plants and save {n} litres of mower fuel.",
        "They stay until the first buds open.",
        "Which animals keep the grass short among the vines?",
    ),
    _pair(
        "theatre",
        "The curtain weighs {n} kilograms and two people pull it open.",
        "Its velvet is older than the building.",
        "How heavy is the big cloth in front of the stage?",
    ),
    _pair(
        "theatre",
        "Actors rehearse the final scene {n} times before opening night.",
        "The director watches from the last row.",
        "How much practice does the ending of the play need ahead of the premiere?",
    ),
    _pair(
        "mountain hut",
        "Hikers sleep in {n} bunk beds under the roof.",
        "Boots dry next to the stove downstairs.",
        "How many overnight guests can the alpine shelter accommodate?",
    ),
    _pair(
        "mountain hut",
        "A helicopter brings firewood and food every {n} weeks.",
        "In winter the pilot waits for a clear sky.",
        "How do supplies reach the remote cabin?",
    ),
]


def semantic_facts(folders: Folders, rng: random.Random) -> Planting:
    """Write all pairs as short files and ask about one for each subject."""
    subjects: dict[str, list[Fact]] = {}
    files: dict[str, str] = {}
    for pair in PAIRS:
        value = str(rng.randint(12, 989))
        sentence = pair.fact.replace("{n}", value)
        path = neutral_path("docs", folders, rng)
        while path in files:
            path = neutral_path("docs", folders, rng)
        files[path] = f"{sentence} {pair.more}\n"
        fact = Fact(
            id=f"{rng.getrandbits(48):012x}",
            kind="docs",
            name=pair.subject,
            value=value,
            sentence=sentence,
            question=pair.question,
            reworded=pair.question,
            file_path=path,
            first=0,
            last=len(sentence),
        )
        subjects.setdefault(pair.subject, []).append(fact)
    asked = [rng.choice(facts) for facts in subjects.values()]
    return Planting(facts=asked, files=files, decoys=[])
