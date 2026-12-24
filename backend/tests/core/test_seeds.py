from rag_tester.core.seeds import new_seed, rng_for


def test_same_seed_and_purpose_repeat() -> None:
    assert rng_for(7, "facts").random() == rng_for(7, "facts").random()


def test_purposes_are_independent() -> None:
    assert rng_for(7, "facts").random() != rng_for(7, "fuzz").random()


def test_new_seed_is_easy_to_type() -> None:
    seeds = {new_seed() for _ in range(50)}
    assert len(seeds) > 1
    assert all(0 <= seed <= 999_999 for seed in seeds)
