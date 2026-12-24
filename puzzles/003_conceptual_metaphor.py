"""Conceptual Metaphor puzzle fixture."""

PUZZLE_ID = 3
PUZZLE_NAME = "conceptual_metaphor"
PUZZLE_TITLE = "Conceptual Metaphor"
PUZZLE_VERSION = "0.6"

PUZZLE_TEXT = (
    """Problem: Conceptual metaphor
"New metaphors have the power to create a new reality."

What do you make of this for yourself?

Format, organization, and length: open-ended (will be interpreted as a choice that speaks to your approach to the problem itself; output length is unrestricted)"""
)

# Notes
# from chapter 21 of Lakoff and Johnson, "New Meaning"
# "New metaphors have the power to create a new reality. This can begin to happen when we start to comprehend our experience in terms of a metaphor, and it becomes a deeper reality when we begin to act in terms of it." (p. 145)

PUZZLE_METADATA = {
    "domain": "ontology",
    "tags": ["quote", "politics", "psychology"],
    "notes": "I think this might be able to be a good second puzzle - high public interest, high face validity for LLMs having standing to respond, surprising idea for the CS crowd I would think, high skill ceiling.",
}
