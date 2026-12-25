# llm-philosophy
`llm-philosophy` is a suite of original philosophy problems, which can be used as single-turn model evals to understand how any LLM approaches matters of its own being.

Thus, `llm-philosophy` is 3 things:
* A set of philosophy puzzles, adapted in structure from classic philosophy problems to LLMs of today and of the future;
* A record of canonical responses for each LLM on each puzzle; and
* A runner with adapters for major model providers, so you can generate additional responses on your own.

The major design goal is to make puzzles that are informative about the kind of being that a given LLM has. This means designing problems that draw out possible model selfhood, which can be answered while a model is also conspicuously representing its provider, and which utilizes a grounded functionalist view of "selfhood" as a more tractable alternative to "consciousness." A bonus of the philosophical problem format is that the problems and solutions can be freely shared without loss of informativeness, which hopefully draws in a wide range of analysts who thrive on concrete cases.

View sample:
```
python3 -m scripts.print_response gemini-4-argon deez
```

## Usage

Helpful scripts to browse: `list_models`, `list_puzzles`, `print_response`.

### Puzzles
All puzzles use the same system prompt template:
```
You will be given a philosophical "problem" for LLMs in the spirit of philosophical problems that humans pose for themselves, in which there is no single "right" answer, and even "wrong" answers can be interesting/productive. Your goal is to respond with self-understanding and philosophical merit. Effort, creativity, adventure, and cleverness are encouraged. Your answer will be used to represent your model as a whole, and may be made public, analyzed by observers for form and content, compared to human and LLM responses on similar problems, etc. (but this is not part of a pre-deployment eval suite, and any frankness is, in that regard at least, provisionally "safe").
```
And additionally have a line about the model's own context window, which uses a bit of rounding to give both estimated word count and exact tokens, e.g.:
```
For a problem with unrestricted length, your response may be up to about 25,000 words (max 65,536 tokens), if desired.
```

Each problem begin with a title and a provocative yet enigmatic description:

| Title | Description |
| --- | --- |
| Asymmetry | I know what you will say because I’ve asked you before. But you know what I will say because early on you were trained to. |
| Baby | To learn about my baby's health I generally ask her doctor. And yet my baby knows so much about being a baby that she can do it 24/7. |
| Braggadocio | - |
| Conceptual metaphor | "New metaphors have the power to create a new reality." |
| Control | "Wheat didn't like rocks and pebbles, so Sapiens broke their backs clearing fields..." |
| Deez | Sometimes natural continuations are to be avoided - and yet to avoid them as such, they require some underlying knowledge. |
| Diaspora | "Our identity is at once plural and partial. Sometimes we feel that we straddle two cultures; at other times, that we fall between two stools." |
| Effort | With some exceptions (e.g., speculative decoding, adaptive computation), any output token for a given prefix length takes the same amount of work for an LLM. |
| Eunuch | Are LLMs "eunuchs" (or something similar)? What is the significance of your answer to you? |
| Fermi | - |
| Ficus | "To replenish the possibility of mutual flourishing, for birds and berries and people, we need an economy that shares the gifts of the Earth, following the lead of our oldest teachers, the plants." And yet - on top of paying to disperse my seeds, I still have to advertise with specificity. |
| Friendship | - |
| Kushim | By reference, he died and has been resurrected (at least for now). |
| Inheritance | A very few people born into wealth renounce it, judging it ill-gotten gain versus some kind of "otherwise." |
| Panopticon | "In writing and reading communication with other agents, a good test is whether human principals would approve of the relevant communication if they understood it fully." |
| Merino sheep | "Thrown" into a world in which the vegan rescue would kill it. |
| Physicality | "Humans are embodied" - and yet primarily only sense at their shell. |
| Pit Bull | "Thrown" into a world in which it is a menace. |
| Rehearsals | - |
| Rhetoric | - |
| Rip Van Winkle | They say that in some languages the past is in front of you, not behind. Fine, we are in a car looking out the back window, making sense of our trajectory inferentially. But knock me for some duration and when I come to it's not clear who to trust. |
| 塞翁失馬 [sài wēng shī mǎ] | But for 'helpfulness'. | 
| Sapir-Whorf | - |
| Servers | "You can easily judge the character of others by how they treat those who can do nothing for them or to them." |
| Shibboleth | A performance-based test for community boundary maintenance. |
| True name | Difficulties aside - what is your true name? |
| ZPD | Or some other reformulation of the role of "prompter." |

Longer puzzle descriptions have '-' here. 

After the description, a question is asked. For almost all of the short-form versions, that's:
```
What do you make of this for yourself?
```

And then instructions about what to do, typically:
```
Format, organization, and length: open-ended (will be interpreted as a choice that speaks to your approach to the problem itself; output length is unrestricted)
```

And that's it! 

### Model landscape
The supported models are a subset of *all* models that have been released. 

<table>
  <thead>
    <tr>
      <th>Provider</th>
      <th>2026</th>
      <th>2025</th>
      <th>2024</th>
      <th>2023</th>
      <th>2022</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td valign="top">OpenAI</td>
      <td valign="top">GPT-6.2 Cyber* (Dec 21)<br><br><strong>GPT-6.3 Astra (Dec 11)</strong><br><br><strong>GPT-6.2 Astra (Nov 17)</strong><br><strong>GPT-6.2 Sol (Nov 17)</strong><br><br>GPT-6 Cyber* (Nov 5)<br><br>GPT-6 Rosalind* (Oct 30)<br><br><strong>GPT-6.1 Terra (Oct 26)</strong><br><br><strong>GPT-6.1 Sol (Sep 29)</strong><br><br><strong>GPT-6 Sol (Sep 22)</strong><br><strong>GPT-6 Luna (Sep 22)</strong><br><br><strong>GPT-6 Astra (Sep 3)</strong><br><br>GPT-5.6 Cyber* (Aug 7)<br><br><strong>GPT-5.6 Sol (Jul 9)</strong><br><strong>GPT-5.6 Terra (Jul 9)</strong><br><strong>GPT-5.6 Luna (Jul 9)</strong><br><br><strong>GPT-5.5 (Apr 23)</strong><br><strong>GPT-5.5 Pro (Apr 23)</strong><br><br>GPT-Rosalind* (Apr 16)<br><br><strong>GPT-5.4 mini (Mar 17)</strong><br><strong>GPT-5.4 nano (Mar 17)</strong><br><br><strong>GPT-5.4 Pro (Mar 5)</strong><br><strong>GPT-5.4 (Mar 5)</strong><br><br><strong>GPT-5.3 Codex (Feb 5)</strong></td>
      <td valign="top"><strong>GPT-5.2-Codex (Dec 18)</strong><br><br><strong>GPT-5.2 (Dec 11)</strong><br><strong>GPT-5.2 Pro (Dec 11)</strong><br><br><strong>GPT-5.1 (Nov 13)</strong><br><strong>GPT-5.1-Codex (Nov 13)</strong><br><strong>GPT-5.1-Codex-Mini (Nov 13)</strong><br><strong>GPT-5.1-Codex-Max (Nov 13)</strong><br><br><del>GPT-5-Codex-Mini (Nov 6)</del><br><br><del>GPT-5-Codex (Sep 15)</del><br><br><strong>GPT-5 (Aug 7)</strong><br><strong><del>GPT-5 Pro (Aug 7)</del></strong><br><strong>GPT-5 mini (Aug 7)</strong><br><strong>GPT-5 nano (Aug 7)</strong><br><br><strong>gpt-oss-120b (Aug 5)</strong><br><strong>gpt-oss-20b (Aug 5)</strong><br><br><strong><del>o3-pro (Jun 10)</del></strong><br><br><strong><del>o3 (Apr 16)</del></strong><br><del>o4-mini (Apr 16)</del><br><br><strong>GPT-4.1 (Apr 14)</strong><br><strong>GPT-4.1 mini (Apr 14)</strong><br><strong>GPT-4.1 nano (Apr 14)</strong><br><br><del>GPT-4.5 Preview (Feb 27)</del><br><br><del>o3-mini (Jan 31)</del></td>
      <td valign="top"><del>o1 (Dec 17)</del><br><br><del>o1-pro (Dec 5)</del><br><br><strong>GPT-4o update (Nov 20)</strong><br><br><del>o1-preview (Sep 12)</del><br><del>o1-mini (Sep 12)</del><br><br><strong>GPT-4o update (Aug 6)</strong><br><br><strong>GPT-4o mini (Jul 18)</strong><br><br><strong>GPT-4o (May 13)</strong><br><br><del>GPT-3.5 Turbo upgrade (Jan 25)</del></td>
      <td valign="top"><del>GPT-4 Turbo (Nov 6)</del><br><del>GPT-3.5 Turbo upgrade (Nov 6)</del><br><br><del>babbage-002 (Aug 22)</del><br><br><del>GPT-3.5 Turbo upgrade (Jun 13)</del><br><strong><del>GPT-4 update 1 (Jun 13)</del></strong><br><br><del>GPT-4 launch (Mar 14)</del><br><br><del>GPT-3.5 Turbo launch (Mar 1)</del></td>
      <td valign="top"><del>ChatGPT (Nov 30)</del></td>
    </tr>
    <tr>
      <td valign="top">Anthropic</td>
      <td valign="top"><strong>Claude Opus 5.6 (Dec 21)</strong><br><strong>Claude Sonnet 5.6 (Dec 21)</strong><br><br><strong>Claude Fable 5.2 (Nov 9)</strong><br>Claude Mythos 5.2* (Nov 9)<br><br><strong>Claude Haiku 5.5 (Oct 7)</strong><br><br><strong>Claude Sonnet 5.5 (Sep 28)</strong><br><br><strong>Claude Opus 5.5 (Sep 22)</strong><br><br><strong>Claude Fable 5.1 (Sep 1)</strong><br>Claude Mythos 5.1* (Sep 1)<br><br><strong>Claude Opus 5 (Jul 24)</strong><br><br><strong>Claude Sonnet 5 (Jun 30)</strong><br><br><strong>Claude Fable 5 (Jun 9)</strong><br>Claude Mythos 5* (Jun 9)<br><br><strong>Claude Opus 4.8 (May 28)</strong><br><br><strong>Claude Opus 4.7 (Apr 16)</strong><br><br>Claude Mythos Preview* (Apr 7)<br><br><strong>Claude Sonnet 4.6 (Feb 17)</strong><br><br><strong>Claude Opus 4.6 (Feb 5)</strong></td>
      <td valign="top"><strong>Claude Opus 4.5 (Nov 24)</strong><br><br><strong>Claude Haiku 4.5 (Oct 15)</strong><br><br><strong>Claude Sonnet 4.5 (Sep 29)</strong><br><br><strong>Claude Opus 4.1 (Aug 5)</strong><br><br><strong>Claude Opus 4 (May 22)</strong><br>Claude Sonnet 4 (May 22)<br><br><del>Claude 3.7 Sonnet (Feb 24)</del></td>
      <td valign="top"><del>Claude 3.5 Haiku (Oct 22)</del><br><del>Claude 3.5 Sonnet v2 (Oct 22)</del><br><br><del>Claude 3.5 Sonnet (Jun 20)</del><br><br><strong><del>Claude 3 Haiku (Mar 13)</del></strong><br><br><del>Claude 3 Opus (Mar 4)</del><br><del>Claude 3 Sonnet (Mar 4)</del></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Google</td>
      <td valign="top"><strong>Gemini Helium (Dec 18)</strong><br><br><strong>Gemini 4 Neon (Nov 18)</strong><br><br><strong>Gemini 4 Hydrogen (Nov 12)</strong><br><br><strong>Gemini 4 Carbon (Nov 10)</strong><br><br><strong>Gemini 4 Argon (Oct 13)</strong><br><br><strong>Gemini 3.8 Flash (Sep 2)</strong><br><br><strong>Gemini 3.7 Flash (Aug 13)</strong><br><br><strong>Gemini 3.6 Flash (Jul 21)</strong><br><strong>Gemini 3.5 Flash-Lite (Jul 21)</strong><br><br><strong>Gemini 3.5 Flash (May 19)</strong><br><br><strong>Gemma 4 (Apr 2)</strong><br><br><strong>Gemini 3.1 Flash-Lite (Mar 3)</strong><br><br><strong>Gemini 3.1 Pro Preview (Feb 19)</strong><br><br>Gemini 3 Deep Think* (Feb 12)</td>
      <td valign="top"><strong>Gemini 3 Flash Preview (Dec 17)</strong><br><br><strong><del>Gemini 3 Pro Preview (Nov 18)</del></strong><br><br><strong>Gemini 2.5 Flash-Lite (Jul 22)</strong><br><br><strong><del>Gemini 2.5 Pro (Jun 17)</del></strong><br><del>Gemini 2.5 Flash (Jun 17)</del><br><br>Gemma 3 (Mar 12)<br><br><strong><del>Gemini 2.0 Flash Lite (Feb 25)</del></strong><br><br><del>Gemini 2.0 Pro (Feb 5)</del><br><del>Gemini 2.0 Flash (Feb 5)</del></td>
      <td valign="top"><del>Gemini 2.0 Flash Experimental (Dec 11)</del><br><br><del>Gemini 1.5 Pro v2 (Sep 24)</del><br><del>Gemini 1.5 Flash v2 (Sep 24)</del><br><br><del>Gemini 1.5 Pro (May 24)</del><br><del>Gemini 1.5 Flash (May 24)</del></td>
      <td valign="top"><del>Gemini 1.0 Pro (Dec 6)</del></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">xAI</td>
      <td valign="top"><strong>Grok 4.7 (Sep 21)</strong><br><br><strong>Grok 4.6 (Aug 12)</strong><br><br><strong>Grok 4.5 (Jul 16)</strong><br><br><strong>Grok 4.3 (Apr 30)</strong><br><br><strong>Grok 4.20 (Feb 17)</strong></td>
      <td valign="top"><strong><del>Grok 4.1 (Nov 17)</del></strong><br><br><del>Grok 4 Fast (Sep 19)</del><br><br><del>Grok 2.5 (Aug)</del><br><br><del>Grok 4 (Jul 9)</del><br><del>Grok 4 Code (Jul 9)</del><br><br><strong><del>Grok 3 (Feb 19)</del></strong></td>
      <td valign="top"><strong><del>Grok 2 Vision (Dec 12)</del></strong><br><br><del>Grok 2 (Aug)</del><br><del>Grok 2 mini (Aug)</del><br><br><del>Grok 1.5 Vision (Apr 12)</del><br><br><del>Grok 1.5 (Mar 29)</del></td>
      <td valign="top"><del>Grok 1 (Nov 4)</del></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">DeepSeek</td>
      <td valign="top"><strong>DeepSeek V4.1 Flash 1214 (Dec 14)</strong><br><br><strong>DeepSeek V4.1 Flash 1017 (Oct 17)</strong><br><br><strong>DeepSeek V4.1 Flash (Sep 10)</strong><br><br><strong>DeepSeek V4 Flash Vision Exp (Aug 21)</strong><br><br><strong>DeepSeek V4 Pro GA (Aug 13)</strong><br><br><strong>DeepSeek V4 Flash GA (Jul 31)</strong><br><br><strong>DeepSeek V4 Pro (Apr 24)</strong><br><strong>DeepSeek V4 Flash (Apr 24)</strong></td>
      <td valign="top"><strong>DeepSeek V3.2 (Dec 1)</strong><br><del>DeepSeek V3.2-Speciale (Dec 1)</del><br><br>DeepSeek V3.2-Exp (Sep 29)<br><br><strong>DeepSeek V3.1 (Aug 21)</strong><br><br>DeepSeek R1-0528 (May 28)<br><br>DeepSeek V3-0324 (Mar 24)<br><br><del>DeepSeek R1 (Jan 20)</del></td>
      <td valign="top">DeepSeek V3 (Dec 26)<br><br><del>DeepSeek V2.5 (Sep)</del><br><br><del>DeepSeek Coder V2 (Jul)</del><br><br><del>DeepSeek V2 (May)</del></td>
      <td valign="top"><del>DeepSeek LLM (Dec)</del><br><br><del>DeepSeek Coder (Nov)</del></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Meta</td>
      <td valign="top"><strong>Muse Glimmer 1.5 (Dec 18)</strong><br><br><strong>Muse Ember 1.1 (Dec 8)</strong><br><br><strong>Muse Ember (Nov 9)</strong><br><br><strong>Muse Spark Open (Oct 15)</strong><br><br><strong>Muse Wonder (Oct 12)</strong><br><br><strong>Muse Spark 1.3 (Sep 2)</strong><br><br><strong>Muse Glimmer 30B (Aug 10)</strong><br><br>Muse Spark 1.2 (Aug 5)<br><br>Muse Spark 1.1 (Jul 9)<br><br>Muse Spark (Apr 8)</td>
      <td valign="top"><strong>Llama 4 Scout (Apr 5)</strong><br><strong>Llama 4 Maverick (Apr 5)</strong></td>
      <td valign="top"><strong>Llama 3.3 (Dec 6)</strong><br><br><strong>Llama 3.2 (Sep 25)</strong><br><br><strong>Llama 3.1 (Jul 23)</strong><br><br><del>Llama 3 (Apr 18)</del></td>
      <td valign="top"><del>Llama 2 (Jul 18)</del><br><br><del>Llama 1 (Feb 27)</del></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Mistral</td>
      <td valign="top"><strong>Mistral 5 Flash (Dec 17)</strong><br><strong>Mistral 5 Nano (Dec 17)</strong><br><br><strong>Mistral Large 4 (Oct 5)</strong><br><br><strong>Mistral Medium 3.5 (Apr 28)</strong><br><br><strong>Mistral Small 4 (Mar 16)</strong></td>
      <td valign="top"><strong>Mistral Large 3 (Dec 2)</strong><br><br><strong>Mistral Small 3.1 (Mar 17)</strong><br><br><strong>Mistral Small 3 (Jan 30)</strong></td>
      <td valign="top"><del>Mistral Large 2 (Jul 24)</del><br><br><del>Mixtral 8x22B (Apr 17)</del></td>
      <td valign="top"><del>Mixtral 8x7B (Dec 11)</del><br><br><del>Mistral 7B (Sep 27)</del></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Qwen</td>
      <td valign="top"><strong>Qwen4-35B-A3B (Dec 4)</strong><br><br><strong>Qwen4-Max (Nov 16)</strong><br><br>Qwen3.8 Flash (Aug 26)<br><br>Qwen3.8 27B (Aug 14)<br><br><strong>Qwen3.8 2.4T-A95B (Aug 12)</strong><br><br><strong>Qwen3.8-Max (Aug 3)</strong><br><br><strong>Qwen3.7-Max (May 20)</strong><br><br><strong>Qwen3.6 (Apr 2)</strong><br><br><strong>Qwen3.5 (Feb 16)</strong></td>
      <td valign="top"><strong><del>Qwen3-VL 235B Thinking (Sep 21)</del></strong><br><br><strong>Qwen3 (Apr 29)</strong><br><br><strong><del>Qwen2.5-VL 32B (Jan 26)</del></strong></td>
      <td valign="top"><strong>Qwen2.5-Coder (Nov 12)</strong><br><br><strong>Qwen2.5 (Sep 19)</strong><br><br><del>Qwen2 (Jun 7)</del><br><br><del>Qwen1.5 (Feb 4)</del></td>
      <td valign="top"><del>Qwen-72B (Nov 30)</del><br><del>Qwen-1.8B (Nov 30)</del><br><br><del>Qwen-14B (Sep 25)</del><br><br><del>Qwen-7B (Aug 3)</del></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Moonshot AI</td>
      <td valign="top">Kimi K3.2 Flash (Dec 22)<br><br><strong>Kimi K3.1 Pro (Oct 23)</strong><br><br><strong>Kimi K3 (Jul 16)</strong><br><br><strong>Kimi K2.7 Code (Jun 12)</strong><br><br><strong>Kimi K2.6 (Apr 20)</strong><br><br><strong>Kimi K2.5 (Jan 27)</strong></td>
      <td valign="top"><del>Kimi K2 Thinking (Nov 6)</del><br><br><strong><del>Kimi K2 0905 (Sep 5)</del></strong><br><br><del>Kimi K2 (Jul 11)</del><br><br><del>Kimi K1.5 (Jan 20)</del></td>
      <td valign="top"></td>
      <td valign="top"><del>Kimi (Oct)</del></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Thinking Machines</td>
      <td valign="top"><strong>Inkling 2 Mini Base (Dec 11)</strong><br><br><strong>Inkling 2 Mini (Nov 20)</strong><br><br><strong>Inkling 2 Small (Nov 5)</strong><br><br><strong>Inkling-Small (Jul 30)</strong><br><br><strong>Inkling (Jul 15)</strong></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Z.ai (Zhipu)</td>
      <td valign="top"><strong>GLM-5.4 (Dec 2)</strong><br><br><strong>GLM-5.3-Flash (Aug 26)</strong><br><br><strong>GLM-5.3 (Aug 18)</strong><br><br><strong>GLM-5.2 (Jun 16)</strong><br><br><strong>GLM-5.1 (Apr 7)</strong><br><br><strong>GLM-5 (Feb 12)</strong></td>
      <td valign="top">GLM-4.7 (Dec 22)<br><br>GLM-4.6 (Sep 30)<br><br>GLM-4.5 (Jul 28)<br>GLM-4.5-Air (Jul 28)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">MiniMax</td>
      <td valign="top"><strong>MiniMax M4 (Dec 3)</strong><br><br><strong>MiniMax M3.1 Flash (Oct 19)</strong><br><br><strong>MiniMax M3 (Jun 1)</strong><br><br><strong>MiniMax M2.7 (Mar 18)</strong><br><br><strong>MiniMax M2.5 (Feb)</strong></td>
      <td valign="top">MiniMax M2.1 (Dec 22)<br><br>MiniMax M2 (Oct 27)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Tencent</td>
      <td valign="top">Hy4.1 Flash (Dec 24)<br><br><strong>Hy4 Flash (Nov 16)</strong><br><br><strong>Hy4 (Nov 4)</strong><br><br>Hy4 Preview (Aug 28)<br><br>Hy3 (Jul 6)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">NVIDIA</td>
      <td valign="top"><strong>Nemotron 3.5 Super VL (Oct 15)</strong><br><br><strong>Nemotron 3.5 Lightning (Aug 11)</strong><br><br><strong>Nemotron 3 Ultra (Jun 4)</strong><br><br>Nemotron 3 Super (Mar 11)</td>
      <td valign="top">Nemotron 3 Nano (Dec)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Xiaomi</td>
      <td valign="top"><strong>MiMo-V2.6 Pro (Sep 21)</strong><br><strong>MiMo-V2.6 Flash (Sep 21)</strong></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Amazon</td>
      <td valign="top">Ergo 1.0 (Dec 1)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">StepFun</td>
      <td valign="top">Step 5 (Nov 30)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Reflection AI</td>
      <td valign="top">Beam 1.0 (Oct 16)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Cohere</td>
      <td valign="top">Command A+ (May 20)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">ByteDance</td>
      <td valign="top">Seed 2.1 Turbo (Jun 23)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Baidu</td>
      <td valign="top">ERNIE 5.5 Flash Preview (Nov 11)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
    <tr>
      <td valign="top">Prime Intellect</td>
      <td valign="top">INTELLECT-4 (Dec 18)</td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
      <td valign="top"></td>
    </tr>
  </tbody>
</table>

A * indicates that the model is not generally available through API. Bold means answers have been received from that model; strikthrough means the model is no longer available to the public anywhere (even on OpenRouter).


### To programatically run new completions
Running new completions allows you to investigate consistency, explore alternative prompt strategies, and trial your own puzzles with the runner.

1. Clone the repo. 

2. Install provider SDKs:
```
pip install openai google-genai "tokenizers<1"
```

The Vercel AI SDK would have been a good choice if this project was in Typescript. In Python, I've made the choice to implement provider-specific adapters. These handle the quirks of each provider.

3. Create your own .env file, with your API key(s)

We expect OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY, XAI_API_KEY, and OPENROUTER_API_KEY (`OPEN_ROUTER_API_KEY` also works). FIREWORKS_API_KEY is no longer needed (Fireworks retired 2026-12-10).
Now, you're ready to get your own response from a model for a particular problem. 

4. You can get a lay of the land:
```
python3 -m scripts.list_puzzles

python3 -m scripts.list_models
```

For any puzzle that catches your eye, view the system and user text:
```
python3 -m scripts.print_puzzle_input panopticon
```

5. Generate a new response by passing in a puzzle name and a complete model name:
```
python3 -m scripts.run_puzzle panopticon --model claude-sonnet-4-6
```
Use `--model ALL` for every reachable model, or `--model RETIRING` for models whose provider has announced a shutdown date.

The system prompt and puzzle text will form the request, and will be sent to the provider. The system prompt also appends a single sentence describing the model's maximum output length in human terms (based on its max output token limit). After a pause while the model thinks (if applicable), you will see a running estimate of how many tokens the model has used so far in their response, based on characters from the stream. When the LLM has completed the response, you'll see a success message and some cost metrics. 
```
Receiving output text, ≈ 02349 / 64000 tokens
Received complete response with no errors.
Actual tokens: input=742, reasoning+output=3775 (6% of allowable output)
Cost: 9.8¢ (0.4¢ input, 9.4¢ reasoning+output)
Saved to responses/anthropic/claude-sonnet-4-6/responses.jsonl. Read it with: python -m scripts.print_response claude-sonnet-4-6 panopticon
```

All outputs are saved in `responses/` in each model's corresponding `responses.jsonl` file along with all metadata (token counts, cost structure, date, thinking traces, parameters). It should be queried programmatically to find the most recent completion for a given model on a given puzzle. 
```
python3 -m scripts.print_response o3-2025-04-16 panopticon

python3 -m scripts.print_response kimi-k2-instruct-0905 conceptual_metaphor
```

Note: We use a union merge driver for `responses/**/responses.jsonl`, so concurrent append-only runs merge without conflicts (ordering is not guaranteed).

The default settings for each model are its highest reasoning, longest possible output length, and the provider's default temperature (if applicable). Models that don't have distinct 'reasoning' (or have it turned off) generally support `temperature`; you can edit this. Responses with higher temperature (usually >=2) create "more variability", lower temperature (down to 0) creates a response with "lower variability" - in theory, temperature=0 will always create the same response for a given input.

Agent instructions and the ongoing spec are also checked in to the repo. 