# Prompt for ChatGPT: writing-quality check of LATENT v11 against the model papers

Paste everything below the line into ChatGPT, with the v11 bundle attached. Give it the three model papers as links (or
PDFs if it cannot open links).

---

You reviewed v6 of this paper ("LATENT: A Fermi-LAT AI Agent for Transient Events") and recommended a focused revision.
That revision is done (v9), and the paper has since been cut to a 12–15-page main text (v11). This round is NOT another
scientific review. I want one thing: **is the writing as good as the best recent agent papers in astro-ph, and if not,
exactly where and how does it fall short?**

## Attached
- `LATENT_paper_v11.tex` / `.pdf` (main paper) and `LATENT_supplement_v11.tex` / `.pdf`.
- `LATENT_paper_v9_to_v11_diff.pdf`: what the cut removed or moved (red) and added (green).

## The comparison set
Read these first and judge our paper against them, as a reader would:
- NuSrcAgent: An AI Agent for High-Energy Neutrino Source Searches — https://arxiv.org/abs/2611.33324
- AstroGenesis: A Domain-Specific Multi-Agent AI for Astrophysical Research — https://arxiv.org/abs/2609.28579
- Astro-COLIBRI GCN Circular extraction — https://arxiv.org/abs/2608.23270 (PASP 138, 114505)

## What to assess (in this order)
1. **First impression.** Read only the title, abstract, Figure 1 and its caption, and the first and last paragraphs of
   the introduction. Does a busy reader understand what LATENT is, what it does differently and what was shown, as fast
   as with the model papers? Score 1–5 against each model paper, and say what would raise it.
2. **Flow and structure.** Does each section open with its point and end where it should? Does the agent section read as
   a user journey (before, during, after the analysis)? Do the examples move clearly from a benchmark (GRB 260226A in the
   bins of Banerjee et al.) to a discovery (its sustained soft spectrum) to rapid response (GRB 261029A)? Point to every
   paragraph that breaks the flow.
3. **Sentence-level quality.** Our house style: one action per sentence, agent first, verbs stay verbs; density, not
   length, makes prose heavy. Find the 20 heaviest sentences (clauses welded together, nominalisations, passives,
   parentheticals left over from earlier reviews) and rewrite each. Flag any AI-prose tells: unearned emphasis, defending
   numbers nobody attacked, qualifiers whose contrast never appears, meta-labelling, hyphen and dash density.
4. **Figures and captions.** Do the figures look as finished as the model papers' figures? Do the captions say what is
   plotted and what the reader should see, without repeating the text?
5. **What the cut did.** Did it remove anything a referee would miss, or leave a dangling reference to moved material? Are
   these qualifications still stated?
   - curvature as a preference, not a detection;
   - conditional decay intervals;
   - the development status of the agent pilot;
   - exposure relative to a 1-s reference;
   - the TS sensitivity to the background treatment;
   - the timed boundary of the 7.3-min run;
   - the localization check.

## Constraints (unchanged)
- Never change a number, a result or a citation; flag inconsistencies instead.
- No new scope.
- Keep the name LATENT and the code names in code font.
- "Prompt" never means "rapid" (it names GRB prompt emission).
- The main text must stay within 15 pages.

## What I want back
- **A.** A one-paragraph verdict, and the 1–5 scores against each model paper (first impression, flow, sentences,
  figures).
- **B.** A numbered list of edits in paper order. Each gives the section, the exact current text (verbatim from the
  `.tex`, unique), the replacement, and the reason (rule or flow problem). Aim for the 30–50 edits that matter most.
- **C.** Anything the cut broke (dangling references, lost qualifications), with the location.
- **D.** At most five changes that would most raise the paper to the level of the model papers, in priority order.

I will check every edit against the source before applying it, so exact quotes matter more than volume.
