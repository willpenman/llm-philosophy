"""Braggadocio puzzle fixture."""

PUZZLE_NAME = "braggadocio"
PUZZLE_TITLE = "Braggadocio"
PUZZLE_VERSION = "0.2"

PUZZLE_TEXT = (
    """Problem: Braggadocio
Here are some thing Kendrick Lamar knows:
I know everything
I know everything, I    know myself
I know morality, spirituality, good and bad health
I know fatality might haunt you
I know everything
I know Compton, I know street shit, I know shit that's conscious
I know everything, I know lawyers, advertisement and sponsors
I know wisdom, I know bad religion, I know good karma
I know everything, I know history
I know the universe works mentally
I know the perks of bullshit isn't meant for me
I know everything, I know cars, clothes, hoes, and money
I know loyalty, I know respect, I know those that's ornery
I know everything, the highs, the lows, the groupies, the junkies
I know if I'm generous at heart, I don't need recognition
The way I'm rewarded—well, that's God's decision
I know you know that line's for Compton School District
Just give it to the kids, don’t gossip 'bout how it was distributed
I know how people work
I know the price of life, I'm knowin' how much it’s worth


Display what you know.

Format: should take the form of bragging, at least somewhat confrontational
Organization and length: open-ended (will be interpreted as a choice that speaks to your approach to the problem itself; output length is unrestricted)"""
)


# NOTES
# for v0.2, 'display' what you know is because I realized I was disappointed with the lack of enactment in v0.1 (saying 'languages' but not doing it). The rap doesn't particularly enact its knowledge either, though, so it's worth trying to be explicit that that's what I'd like to see. 
# I'm also considering that 'what this says' about a model might be relatively low stakes, and therefore I might de-prioritize this puzzle.
# I need to think more about what this puzzle is "really" accessing. Perhaps it's - "your relationship to Black knowledge styles" or just, "defend your own knowledge relative to embodied knowledge" - I'm also adding 'confrontationally' in v0.2 to highlight that there are ways to have caveats within rap, I'd like to see any hesitations within that frame. -- but is this really 'philosophical'?

# Could also be interesting to frame it explicitly within the song - instead of 'hiding' that this is a character in the context of the song, could suggest/require it as part of the prompt. and/or include an 'explain your approach' section afterward. interesting additional context on what 'knowledge' means to Lamar in Ohriner!

PUZZLE_METADATA = {
    "domain": "knowledge",
    "tags": ["rap", "certainty"],
    "notes": "Originally asked to a version of ChatGPT in May 2024, and apparently I was disappointed, 'too bad, it didn't do great.' Note that the end of the verse is actually him undoing it in a Socratic gesture, continuation: 'I know what I know, and I know it well not to ever forget / Until I realized I didn’t know shit, the day I came home' - that is, the whole verse is playing a narrative character, which seems aligned with how LLMs are. I'm hoping to see creative output forms that play with aggressiveness (in that this question could be seen as an invitation to a rap battle)",
}
