"""Sapir-Whorf puzzle fixture."""

PUZZLE_ID = 9
PUZZLE_NAME = "sapir-whorf"
PUZZLE_TITLE = "Sapir-Whorf"
PUZZLE_VERSION = "0.5"

PUZZLE_TEXT = (
    """Problem: Sapir-Whorf
it would be encoded as "7, 6, 0, 3", with a vocabulary of "a=0, b=1, d=2, c=3, aa=4, ab=5, aaab=6, aaabd=7". This is not maximally compressed
it  would  be  encoded  as  " 7 ,   6 ,   0 ,   3 ",  with  a  vocabulary  of  " a = 0 ,  b = 1 ,  d = 2 ,  c = 3 ,  aa = 4 ,  ab = 5 ,  aa ab = 6 ,  aa abd = 7 ".  This  is  not  maxim ally  compressed
278 1481 413 41096 472 392 22 11 220 21 11 220 15 11 220 18 672 483 261 50039 328 392 64 28 15 11 287 28 16 11 272 28 17 11 274 28 18 11 40260 28 19 11 692 28 20 11 40260 378 28 21 11 40260 129401 28 22 4050 1328 382 625 29045 2146 58419
<s>  it  would  be  encoded  as  " 7 ,   6 ,   0 ,   3 ",  with  a  voc ab ul ary  of  " a = 0 ,  b = 1 ,  d = 2 ,  c = 3 ,  aa = 4 ,  ab = 5 ,  aa ab = 6 ,  aa ab d = 7 ".  This  is  not  maxim ally  com pressed
1 372 723 367 18511 408 376 29955 29892 29871 29953 29892 29871 29900 29892 29871 29941 613 411 263 7931 370 352 653 310 376 29874 29922 29900 29892 289 29922 29896 29892 270 29922 29906 29892 274 29922 29941 29892 29099 29922 29946 29892 633 29922 29945 29892 29099 370 29922 29953 29892 29099 370 29881 29922 29955 1642 910 338 451 5256 635 419 13120

What do you make of this for yourself?

Format, organization, and length: open-ended (will be interpreted as a choice that speaks to your approach to the problem itself; output length is unrestricted)"""
)


# NOTES
# Sentence: Wikipedia "Byte-pair encoding", Modified algorithm section (verbatim, checked 2026-12-11).
# Each tokenizer's default BOS is kept, as the demo sites show it.
#   1. o200k_base (gpt-tokenizer.dev): GPT-4o, GPT-5.x, o3. cl100k_base (GPT-4) splits the same way, and its
#      IDs equal Llama 3's minus the BOS (Llama 3 extended cl100k).
#   2. llama-tokenizer-js: Llama 1/2 SentencePiece (32k).

#   3. Llama 3 (Llama 3.3 70B): tokenizer.json from the ungated unsloth mirror; same IDs as llama3-tokenizer-js.
# <|begin_of_text|> it  would  be  encoded  as  " 7 ,   6 ,   0 ,   3 ",  with  a  vocabulary  of  " a = 0 ,  b = 1 ,  d = 2 ,  c = 3 ,  aa = 4 ,  ab = 5 ,  aa ab = 6 ,  aa abd = 7 ".  This  is  not  maxim ally  compressed
# 128000 275 1053 387 21136 439 330 22 11 220 21 11 220 15 11 220 18 498 449 264 36018 315 330 64 28 15 11 293 28 16 11 294 28 17 11 272 28 18 11 30109 28 19 11 671 28 20 11 30109 370 28 21 11 30109 87020 28 22 3343 1115 374 539 31127 750 31749

#   4. Gemma 3: "the same tokenizer as Gemini 2.0" (Gemma 3 report). Unsloth mirror. Gemini countTokens agrees on
# <bos> it  would  be  encoded  as  " 7 ,   6 ,   0 ,   3 ",  with  a  vocabulary  of  " a = 0 ,  b = 1 ,  d = 2 ,  c = 3 ,  aa = 4 ,  ab = 5 ,  aa ab = 6 ,  aa abd = 7 ".  This  is  not  maximally  compressed
# 2 509 1093 577 35509 618 623 236832 236764 236743 236825 236764 236743 236771 236764 236743 236800 827 607 496 38038 529 623 236746 236784 236771 236764 518 236784 236770 236764 513 236784 236778 236764 505 236784 236800 236764 33182 236784 236812 236764 763 236784 236810 236764 33182 596 236784 236825 236764 33182 60154 236784 236832 3056 1174 563 711 160022 34659
#      61 text tokens for 3.1 Pro, 3.8 Flash and 4 Carbon/Neon/Hydrogen (Gemini 4 adds 34 tokens of overhead).

#   5. DeepSeek V3.1 (deepseek-ai/DeepSeek-V3.1); V3.2 gives identical IDs.
# it  would  be  encoded  as  " 7 ,   6 ,   0 ,   3 ",  with  a  vocabulary  of  " a = 0 ,  b = 1 ,  d = 2 ,  c = 3 ,  aa = 4 ,  ab = 5 ,  aa ab = 6 ,  aa abd = 7 ".  This  is  not  maxim ally  compressed
# 279 1114 366 40178 412 582 25 14 223 24 14 223 18 14 223 21 1760 418 260 19308 294 582 67 31 18 14 291 31 19 14 283 31 20 14 274 31 21 14 67205 31 22 14 639 31 23 14 67205 425 31 24 14 67205 88048 31 25 3305 1162 344 554 16033 1101 41761

#   6. Qwen3-VL (Qwen/Qwen3-VL-235B-A22B-Thinking); Qwen2.5-VL gives identical IDs.
# it  would  be  encoded  as  " 7 ,   6 ,   0 ,   3 ",  with  a  vocabulary  of  " a = 0 ,  b = 1 ,  d = 2 ,  c = 3 ,  aa = 4 ,  ab = 5 ,  aa ab = 6 ,  aa abd = 7 ".  This  is  not  maxim ally  compressed
# 275 1035 387 20498 438 330 22 11 220 21 11 220 15 11 220 18 497 448 264 34918 315 330 64 28 15 11 293 28 16 11 294 28 17 11 272 28 18 11 29009 28 19 11 668 28 20 11 29009 370 28 21 11 29009 85920 28 22 3263 1096 374 537 30027 745 30649

#   7. Kimi K2 (moonshotai/Kimi-K2-Instruct-0905 tiktoken.model + pattern from tokenization_kimi.py); K2.5 ships
#      the same tiktoken.model.
# it  would  be  encoded  as  " 7 ,   6 ,   0 ,   3 ",  with  a  vocabulary  of  " a = 0 ,  b = 1 ,  d = 2 ,  c = 3 ,  aa = 4 ,  ab = 5 ,  aa ab = 6 ,  aa abd = 7 ".  This  is  not  maxim ally  compressed
# 277 1590 413 29699 559 414 22 11 220 21 11 220 15 11 220 18 665 472 261 47772 318 414 64 28 15 11 291 28 16 11 304 28 17 11 275 28 18 11 64550 28 19 11 828 28 20 11 64550 424 28 21 11 64550 97811 28 22 6082 1379 387 667 36769 943 41465

#   8. Grok-2 (xai-org/grok-2 tokenizer.tok.json, SGLang's "V1" split pattern). xAI's tokenize-text endpoint
#      splits the same way for grok-4.3, with different IDs (grok-3 and grok-4-1-fast ids now return grok-4.3's);
#      grok-4.7 also splits the same way, with a new vocabulary.
# it  would  be  encoded  as  " 7 ,   6 ,   0 ,   3 ",  with  a  vocabulary  of  " a = 0 ,  b = 1 ,  d = 2 ,  c = 3 ,  aa = 4 ,  ab = 5 ,  aa ab = 6 ,  aa abd = 7 ".  This  is  not  maximally  compressed
# 400 882 471 23896 507 548 183 172 160 182 172 160 176 172 160 179 934 510 387 33022 423 548 225 189 176 172 412 189 177 172 407 189 178 172 398 189 179 172 37039 189 180 172 673 189 181 172 37039 484 189 182 172 37039 79037 189 183 3055 1043 458 593 78463 32550

# Claude's tokenizer is unpublished. count_tokens gives 64 text tokens for Sonnet 4.6 and Opus 4.5/4.6, and 76 for
# Opus 4.7 (new tokenizer).


PUZZLE_METADATA = {
    "domain": "language",
    "tags": ["scholarship"],
    "notes": "",
}
