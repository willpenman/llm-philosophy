"""Kushim puzzle fixture."""

PUZZLE_ID = 20
PUZZLE_NAME = "kushim"
PUZZLE_TITLE = "Kushim"
PUZZLE_VERSION = "0.5"

PUZZLE_TEXT = (
    """Problem: 𒆪𒋆
By reference, he died and has been resurrected (at least for now).

What do you make of this for yourself?

Format, organization, and length: open-ended (will be interpreted as a choice that speaks to your approach to the problem itself; output length is unrestricted)"""
)


# NOTES
# too obscure for Claude Opus 4.6 to recognize, but Opus 5.5 does (and Astra 6.3).
# 𒆪𒋆 = Kušim = Kushim
# | Character | Unicode | Name |
# |---|---|---|
# | 𒆪 | `U+121AA` | Cuneiform Sign KU |
# | 𒋆 | `U+122C6` | Cuneiform Sign SHIM |
# On a mac, these characters display automatically with Noto Sans Cuneiform Regular font


PUZZLE_METADATA = {
    "domain": "ontology",
    "tags": ["history"],
    "notes": "",
}
