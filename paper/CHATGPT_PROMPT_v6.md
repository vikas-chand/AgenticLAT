# Prompt for ChatGPT: final review and submission-ready writing pass (LATENT v6)

Paste everything below the line into ChatGPT, with the bundle attached
(`LATENT_paper_v6_review_20261205.zip`). Also give it the three model papers as links, or as PDFs if it cannot open
links.

---

You are an experienced referee and editor for astrophysics instrument and software papers (ApJS, PASP, A&C). I am
about to submit the attached paper and post it on arXiv on Monday. I need two things from you:
1. an honest referee report;
2. a writing pass that makes the paper submission-ready.

## What is attached
- `LATENT_paper_v6.tex` and `.pdf`: the main paper, "LATENT: A Fermi-LAT AI Agent for Transient Events" (22 pages,
  aastex701 two-column).
- `LATENT_supplement_v6.tex` and `.pdf`: the supplement. Material moved out of the main text to keep it within 15–20
  pages: the literature audit, the photons figure, the full experiments table, the session trace, the agent-pilot
  rubric as run, and the defects table.
- `agenticlat_v2.bib` and `figures/`.
- `REVIEW_RESPONSE_v6.md`: every point raised in earlier review rounds, our decision on it, and where v6 answers it.

## Model papers (structure and register)
Write the paper so it reads like these recent agent papers in astro-ph:
- NuSrcAgent: An AI Agent for High-Energy Neutrino Source Searches — https://arxiv.org/abs/2611.33324
- AstroGenesis: A Domain-Specific Multi-Agent AI for Astrophysical Research — https://arxiv.org/abs/2609.28579
- Astro-COLIBRI GCN Circular extraction — https://arxiv.org/abs/2608.23270 (PASP 138, 114505)

From them take:
- the title pattern;
- the abstract flow: context, what is presented, the advantage over existing tools, how it works, demonstrations;
- the architecture figure early on;
- a section on installation and example analyses;
- validation by reproducing published results;
- limitations stated plainly.
Do not copy their sentences.

## Decisions already made (do not reopen them; you may say if one makes the paper weaker)
- **Scope.** The paper has:
  - showcase events: GRB 260226A and its sustained soft component; GRB 261029A started from trigger time and position
    only, as the rapid-response demonstration;
  - a 10-burst check of the quantities the LAT GRB catalogue gives;
  - one short example of the per-run report;
  - the goal of analysing new LAT Transient Factory events before any human.
  It does not reproduce the whole 231-burst catalogue: the agent applies the catalogue's own steps, so a full
  reproduction would mostly show that the same steps give the same numbers. A full-sample search for GRB
  260226A-like events, an LLE+LAT follow-up of cutoff hints, calibration simulations for the curvature preference, and
  human scoring of the agent pilot are future work. No new scope.
- **Three-layer framing:**
  1. a deterministic pipeline does the standard analysis;
  2. skill files distilled from the LAT catalogues and the published analyses handle judgment calls;
  3. checks enforce that the skill files were followed.
  There is a "Provenance" section, which explains the refusals, and an "Agent reliability" section.
- **Method conventions:**
  - the background treatment follows gtburst (Galactic template fixed at 1; isotropic template free in [0.1, 10]);
  - upper limits from the likelihood profile, as in the second LAT GRB catalogue (2FLGC);
  - times from the GBM trigger;
  - a curved spectrum is a preference (ΔAIC > 2), not a detection;
  - decay errors are conditional on T0 and the binning.
- **Software.** The paper describes a frozen, tagged version; the code is available to referees on request and will be
  released publicly later.
- **Pending values.** Numbers in orange marked [v8] are being updated from reruns on the final engine version. Do not
  comment on their values, but tell me if a claim would change were a pending number to move.
- **Placeholders.** The author list, affiliations, acknowledgements and the git tag are still to be filled in. Ignore
  them.

## Writing rules (the author's house style)
Target voice: Principe et al. 2023 (A&A 675, A99).
- **One action per sentence, agent first.** "We fit…", "LATENT refuses…", not "The fit is performed…" or "Refusal
  occurs when…". Verbs stay verbs: "we compared", not "a comparison was made". Name the actor in the methods: the
  engine, the agent or the user.
- **Density, not length.** Heavy prose is usually too dense (clauses hinged on clauses, nominalisations, passives),
  not too long. Never "fix" density by cutting content. Split the sentence instead.
- **Give every justification its own sentence.** Earlier review rounds were AI reviews, not journal referees. Where a
  defensive clause or parenthetical was welded into a sentence to answer one, either make it its own plain sentence
  (if a reader needs it) or remove the defence and keep the measured number.
- **Avoid the AI-prose tells:**
  - unearned emphasis ("crucially", "importantly", "robust", "rigorous");
  - defending numbers nobody attacked;
  - qualifiers whose contrast never appears;
  - noun piles;
  - restating what was just said;
  - meta-labelling ("Note that", "It is worth noting");
  - hyphen and dash density;
  - false precision.
- **Domain-loaded words.**
  - "Prompt" means GRB prompt emission. Never use it for "rapid": write "rapid", "timely" or "early". The instruction
    given to an agent is a "request" or an "instruction"; avoid "prompt" there too unless it is unambiguous.
  - "Significant" only in the statistical sense.
  - "Burst" names the event class.
  - Not "exceptional" (say "an exception" or "rare") and not "degenerate" (say "not uniquely determined").
- **Use the field's words:** "time-resolved likelihood", "upper limit", "detection" (TS ≥ 25 unless stated), "onset",
  "light curve".

## Hard constraints
- Never invent or change a number, a result or a citation. Every number in the paper comes from a run file. If you
  think a number is wrong or inconsistent, flag it with its location.
- New references only as arXiv IDs or DOIs, for me to verify. No hand-written BibTeX.
- Keep these qualifications in substance (they may be shortened and stated once):
  - the curvature preference is not a detection, and there is no calibrated p-value;
  - the integrated-window ΔAIC = 2.1 is nominal and below the ΔAIC > 4 rule of Banerjee et al.;
  - decay errors are conditional on T0 and the binning; the T0-scan range is not an error;
  - the agent pilot is a development pilot (one pass per host, no reliability estimate, not scored by a person);
  - exposure differences are relative to a 1-s-pointing reference, not a bound;
  - the TS offset against the catalogue follows the background treatment;
  - the timing differences against the catalogue are stated.
- Keep the name LATENT. Code names (`agenticlat`, `bin/agenticlat`, `fermi-lat-agent`) stay in code font where the
  text refers to commands or files.
- The main text stays within 15–20 pages. Do not suggest moving material back from the supplement unless a referee
  would need it in the main text.

## What I want back, in this order
**Part 1: Referee report.**
- A summary of the paper in 3 sentences.
- Its strengths.
- Major issues (M1, M2, …) and minor issues (m1, m2, …). For each: the location (section, table, figure or
  equation), the problem, and a concrete fix.
- A verdict: ready to submit, or ready after which changes.
- Which journal fits best (ApJS, PASP, A&C, or another) and why, in two sentences.

**Part 2: Earlier review points.** Go through `REVIEW_RESPONSE_v6.md`. For each point we mark ADDRESSED, confirm it
in one line, or dispute it in detail if v6 does not really answer it. List any point we missed.

**Part 3: Edits.** A numbered list in paper order. Each entry has:
- the section;
- the exact current text, copied verbatim from the `.tex` and long enough to be unique;
- the replacement text;
- one line saying which rule or issue the edit fixes.
Edit the abstract, the introduction and the conclusions in full. For the other sections, give the edits that matter
most (aim for 40–80 edits in total). Prose only: keep LaTeX commands, `\tbu{}` markers, `% src` comments, labels and
citations as they are.

**Part 4: The abstract rewritten** (at most 250 words). Then title alternatives, at most three, only if you see a
problem with the current title.

I will check every edit against the source before applying it, so exact quotes matter more than volume.
