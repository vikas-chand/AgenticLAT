# LATENT copy of the PI's earlier code (PI rule: port by import or byte copy, never re-type; PI, 6 Dec 2026:
# vendor before the public release).
# SOURCE: the Two_Breaks harness, dev/gcn_identity.py; copied 6 Dec 2026.
# SOURCE MD5: fb309a3497b5cbbb5d19c1e1ba72df2c (SHA256 88e5a48871326d340fe126aef70c1e0c76fc1b66d942603487044d717f5a415a)
# Everything below this header is the whole source, byte for byte (MD5 fb309a3497b5cbbb5d19c1e1ba72df2c); no line is changed and none
# names a string of notes/release_forbidden.txt. Used by scripts/literature_collect.py: the GCN archive search with its known-positive recipe check (validate_recipe(), search()).
"""Resolve a GBM trigger's GRB name from the circular archive — by evidence, never by guess.

Born 2026-09-14 from bn171013350, where step 0 concluded the burst had no name and no
circulars. It has all four of: a name (GRB 171013B), a CALET detection, a published T90, and
an independent single-pulse confirmation. Two failures produced that dossier, and both are
prose lessons (GCNIntelligence G4, G5) until something executes them — so this does.

FAILURE 1, the guessed suffix. The first query was `GRB 171013A` because A is the common
case. Suffix letters run in time order within a day, and the session had ALREADY established
that A belonged to a Swift trigger eight hours earlier. The premise was proved, the
conclusion was not drawn.

FAILURE 2, the query that failed without erroring. `B` was searched once, through a URL
missing `index&` and `_data=...`. It returned real circular ids from an unrelated part of the
archive. A crash cannot be mistaken for a negative result; a plausible wrong answer can, and
was. Hence `validate_recipe()`: a negative is only believed after a known positive has hit in
the same run.

The identification rule is deliberately strict: a name is only OURS when a circular under
that name quotes our own trigger number. Anything else is a candidate.
"""
import json
import re
import urllib.parse
import urllib.request

SEARCH = ("https://gcn.nasa.gov/circulars?index&query={q}"
          "&_data=routes%2Fcirculars._archive._index")
FETCH = "https://gcn.nasa.gov/circulars/{cid}.json"
SUFFIXES = "ABCDEF"

# A form known to return hits, used to prove the recipe works before any zero is trusted.
# If the archive ever changes shape again (G3), this fails loudly instead of turning every
# burst paperless.
KNOWN_POSITIVE = ("240403A", 1)


class RecipeBroken(RuntimeError):
    """The search recipe returned nothing for a form known to have circulars."""


def _get(url, timeout=30):
    with urllib.request.urlopen(url, timeout=timeout) as fh:
        return json.load(fh)


def search(form, timeout=30):
    """Return (total, [{circularId, subject}]) for one query form."""
    d = _get(SEARCH.format(q=urllib.parse.quote(str(form))), timeout)
    items = d.get("items", []) or []
    return int(d.get("totalItems", len(items))), [
        {"circularId": x.get("circularId"), "subject": x.get("subject", "")} for x in items]


def _matches_query(form, items, get_body=None):
    """Does the returned content actually correspond to the form that was asked for?

    Counting hits is NOT enough, and this project has the receipt: the defect that started
    this module returned FIVE real circulars for a query it had never parsed. A guard that
    only asked "did anything come back" would have passed it. The thing that distinguishes
    a working query from a silent whole-archive answer is whether the hits MENTION what was
    asked for.

    Subject OR body: a name form ("171013B") shows up in the subject, but a TRIGGER NUMBER
    form is usually only in the body — checking subjects alone made this guard reject a
    perfectly good query, which is its own kind of false negative.
    """
    key = str(form).upper().replace(" ", "")
    for it in items:
        if key in str(it.get("subject", "")).upper().replace(" ", ""):
            return True
        if get_body is not None:
            try:
                if key in str(get_body(it.get("circularId"))).upper().replace(" ", ""):
                    return True
            except Exception:
                continue
    return False


def validate_recipe(timeout=30):
    """Prove the recipe ANSWERS before any of its zeroes are believed (G5).

    Raises RecipeBroken rather than returning False: a caller that forgets to check a
    boolean is exactly how the original defect propagated.
    """
    form, at_least = KNOWN_POSITIVE
    total, items = search(form, timeout)
    if total < at_least:
        raise RecipeBroken(
            f"known-positive form {form!r} returned {total} hits, expected >= {at_least}. "
            "The archive recipe is broken (see GCNIntelligence G3); every negative result "
            "from it this run is UNRELIABLE and must not be recorded as 'no circulars'.")
    if not _matches_query(form, items, get_body=lambda c: body(c, timeout)):
        raise RecipeBroken(
            f"known-positive form {form!r} returned {total} hits, but NONE of them mentions "
            f"{form!r}: {[i.get('subject', '')[:50] for i in items[:3]]}. The query was not "
            "parsed — this is an unparsed whole-archive answer, not a result. Every negative "
            "from this run is UNRELIABLE (GCNIntelligence G5).")
    return True


def body(cid, timeout=30):
    d = _get(FETCH.format(cid=cid), timeout)
    return str(d.get("body", ""))


def resolve(trigger_number, yymmdd, suffixes=SUFFIXES, extra_forms=(), timeout=30):
    """Identify a burst by evidence.

    Returns a dict with `name` set ONLY when some circular under that name quotes
    `trigger_number` in its body. Every form searched is reported with its count, including
    the zeroes, so a reader can see which were actually run (G4).
    """
    validate_recipe(timeout)
    tn = str(trigger_number)
    forms = [f"{yymmdd}{s}" for s in suffixes] + [str(yymmdd), tn] + [str(f) for f in extra_forms]

    out = {"trigger_number": tn, "forms": {}, "name": None,
           "confirming_circular": None, "candidates": [], "circulars": []}
    for form in forms:
        total, items = search(form, timeout)
        # per-form, not just the known positive: a query can break for one form and not
        # another, and a non-empty answer that ignores the query is the failure mode here
        if items and not _matches_query(form, items, get_body=lambda c: body(c, timeout)):
            raise RecipeBroken(
                f"form {form!r} returned {total} hits, none mentioning {form!r}: "
                f"{[i.get('subject', '')[:50] for i in items[:3]]}. Unparsed query — "
                "refusing to record this as a result (GCNIntelligence G5).")
        out["forms"][form] = total
        for it in items:
            cid = it["circularId"]
            if any(c["circularId"] == cid for c in out["circulars"]):
                continue
            txt = body(cid, timeout)
            rec = {"circularId": cid, "subject": it["subject"],
                   "quotes_our_trigger": bool(re.search(rf"\b{re.escape(tn)}\b", txt))}
            out["circulars"].append(rec)
            # PI 2026-11-13 ("Fix: accept unlettered"): before about 2010 a day's only burst carried no letter
            # (GCN 8723 "GRB 081224: Fermi GBM Detection ..." quotes trigger 081224887). A lettered name is taken
            # first; an unlettered one only when no letter follows the six digits; never a longer digit run.
            m = (re.search(r"GRB\s*(\d{6}[A-F])(?![0-9A-Za-z])", it["subject"] or "")
                 or re.search(r"GRB\s*(\d{6})(?![0-9A-Za-z])", it["subject"] or ""))
            nm = f"GRB {m.group(1)}" if m else None
            if rec["quotes_our_trigger"] and nm:
                out["name"], out["confirming_circular"] = nm, cid
            elif nm and nm not in out["candidates"]:
                out["candidates"].append(nm)

    out["candidates"] = [c for c in out["candidates"] if c != out["name"]]
    out["verdict"] = (
        f"{out['name']} — confirmed by circular {out['confirming_circular']}, which quotes "
        f"trigger {tn}" if out["name"] else
        "NO NAME CONFIRMED — no circular quotes this trigger number. Same-day namesakes "
        f"found and NOT adopted: {out['candidates'] or 'none'}")
    return out


# #45: the status every step-0 tool records for a burst's NAME. Only RESOLVED carries one; under
# the other two a name-form query cannot be run, so its zero is never "no literature".
RESOLVED, UNRESOLVED, INOPERATIVE = "RESOLVED", "UNRESOLVED", "INOPERATIVE"


def name_tokens(name):
    """The spellings a resolved name takes in text: GRB 171013B -> [GRB 171013B, GRB171013B, 171013B]."""
    m = re.fullmatch(r"GRB\s*(\d{6}[A-Z]?)", str(name or "").strip())
    if not m:
        return []
    if m.group(1)[-1].isdigit():   # unlettered (PI 2026-11-13): the bare six digits are a date, never a token
        return [f"GRB {m.group(1)}", f"GRB{m.group(1)}"]
    return [f"GRB {m.group(1)}", f"GRB{m.group(1)}", m.group(1)]


def identify(trig, trigger_number=None, suffixes=SUFFIXES, timeout=30):
    """THE answer to "what is this burst called?" for every step-0 tool (#45, #40).

    fetch_gcn, corpus_scan and vizier_membership each built `GRB{yymmdd}A` by hand, so the B
    burst bn171013350 (GRB 171013B, whose A namesake is a retracted Swift trigger) was searched
    under the wrong name and would have returned a clean-looking zero. They call this instead.

      RESOLVED     name, suffix and tokens set: a circular under the name quotes our trigger
      UNRESOLVED   the archive answered; no circular confirms a name; tokens empty
      INOPERATIVE  no trigger number, or the archive / recipe failed; tokens empty
    """
    trig = str(trig)
    tn = None if trigger_number in (None, "") else str(trigger_number)
    out = {"trigger": trig, "trigger_number": tn, "status": INOPERATIVE, "name": None,
           "suffix": None, "tokens": [], "suffixes_searched": "".join(suffixes),
           "reason": "", "resolution": None}
    if not re.fullmatch(r"bn\d{9}", trig):
        out["reason"] = f"{trig!r} is not bn + nine digits: no date to search under"
        return out
    if tn is None:
        out["reason"] = ("no trigger number: a name is adopted only when a circular quotes it, "
                         "so without one there is no evidence and no name (G4)")
        return out
    yymmdd = trig[2:8]
    try:
        r = resolve(tn, yymmdd, suffixes=suffixes, timeout=timeout)
    except Exception as e:                  # RecipeBroken, or the archive is unreachable
        out["reason"] = f"name lookup failed, {type(e).__name__}: {e}"
        return out
    out["resolution"] = r
    name = r.get("name")
    if name and name.replace(" ", "")[3:9] != yymmdd:
        out.update(status=UNRESOLVED, reason=(
            f"circular {r.get('confirming_circular')} quotes the trigger but names {name}, "
            f"not a {yymmdd} burst; not adopted"))
    elif name:
        out.update(status=RESOLVED, name=name, suffix=(name[-1] if name[-1].isalpha() else ""), tokens=name_tokens(name),
                   reason=r["verdict"])
    else:
        out.update(status=UNRESOLVED, reason=r["verdict"])
    return out


def channel_status(identity, n_hits):
    """("RUN", "") or ("INOPERATIVE", why) for a channel that searched this burst's name (#45).

    A zero is a negative only when the name was RESOLVED. Otherwise the channel could not
    search the designation, so its zero is INOPERATIVE -- never "no literature" (G4, G5).
    """
    if n_hits or identity.get("status") == RESOLVED:
        return "RUN", ""
    return INOPERATIVE, (f"name {identity.get('status')}: {identity.get('reason')}. The "
                         "designation could not be searched, so this zero is NOT 'no literature'")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--trigger-number", required=True)
    ap.add_argument("--yymmdd", help="resolve() only; superseded by --trig")
    ap.add_argument("--trig", help="bn#########: print identify(), the record every step-0 tool uses")
    a = ap.parse_args()
    if a.trig:
        print(json.dumps(identify(a.trig, a.trigger_number), indent=1))
    elif a.yymmdd:
        print(json.dumps(resolve(a.trigger_number, a.yymmdd), indent=1))
    else:
        ap.error("give --trig (or --yymmdd for the bare resolver)")
