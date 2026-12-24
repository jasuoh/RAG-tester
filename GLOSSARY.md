# Glossary

The words of this project. Code, tests, page and docs use them in this sense.

**Rehearsal**: one complete test of a project, like the defense at 42. Also called a
run once it is stored. _Avoid_: job, session.

**Section**: one part of a rehearsal with a single topic, such as Setup or Planted
facts.

**Check**: one question with one result, such as "make lint finds no problem". It
belongs to a section.

**Verdict**: the answer for the whole rehearsal: ready, not ready or incomplete. Only
mandatory checks count.

**Mandatory**: required by 42 before any bonus is looked at.

**Quick** and **Full**: the two modes. Quick has the basics, Full has everything.

**Project**: the student's repository, at its last commit.

**Corpus**: the vLLM 0.10.1 files that a project indexes.

**Slice** and **small corpus**: 300 and 40 files of the corpus, for checks that cannot
index everything.

**Planted fact**: a made-up sentence that the tester writes into the corpus, so that
nobody can have prepared for its question.

**Decoy**: a text that resembles a planted fact but does not answer its question.

**Reworded question**: a question about a planted fact in other words than the fact.

**Source**: a file with a first and a last character, as a project returns it.

**Hit**: a returned source that shows the right place. For public questions it overlaps
with the expected source; for a planted fact it covers at least half of the sentence.

**Recall@5**: the share of questions with a hit among the first five sources.

**Moulinette**: 42's own program that judges search results.

**Edge case**: an unusual but possible input that must not end in a traceback.

**Open data**: public question sets of others, used as guidance only.

**Grade**: good, weak or bad, for one generated answer. A hint, never a failure.

**Variant**: the fake project broken in exactly one way, to prove that a check notices.

**Interrupted**: stopped by something other than the student, such as a logout. It can be
continued.
