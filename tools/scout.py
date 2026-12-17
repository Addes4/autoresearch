"""Make one private mathematics reading list per week and account for research costs."""

import argparse
from collections import Counter
from datetime import date
import hashlib
import html
import http.client
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import textwrap
from urllib.parse import quote


SITE = "https://google-deepmind.github.io/formal-conjectures"
REGISTER = "https://www.uhd.edu/academics/sciences/mathematics-statistics/wowii"
SOURCES = {
    "catalogue.json": SITE + "/data/conjectures.json",
    "wow.json": REGISTER + "/files/conjectures.json",
}
MAX_BYTES = 32 * 1024 * 1024
WEEKLY_LIMIT = 3
STATUSES = {"proposed", "active", "paused", "known", "stopped", "review", "verified", "withdrawn"}
STAGES = {"scout", "probe", "proof", "review", "writeup"}


class InputError(ValueError):
    """An actionable diagnostic that never quotes private records or remote content."""


def require(condition, reason):
    if not condition:
        raise InputError(reason)


def unique_keys(pairs):
    record = dict(pairs)
    require(len(record) == len(pairs), "Duplicate JSON key")
    return record


def read_record(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique_keys)


def require_text(record, fields):
    for field in fields:
        value = record.get(field)
        require(isinstance(value, str) and value.strip(), f"Missing text: {field}")


def dollars(cents, count=1):
    rounded, remainder = divmod(cents, count)
    if 2 * remainder >= count:
        rounded += 1
    whole, change = divmod(rounded, 100)
    return f"${whole}.{change:02d}"


def tally_charges(charges, questions):
    costs = Counter()
    missing = 0
    stages = {}
    for receipt_id, receipt in charges.items():
        require(receipt_id.strip(), "Give each charge an ID")
        require(set(receipt) == {"question", "stage", "model_cents", "compute_cents"},
                "Expected question, stage, model_cents and compute_cents on each charge")
        question = receipt["question"]
        require(question in questions or question == "shared", "Unknown question on charge")
        require(receipt["stage"] in STAGES, "Unknown cost stage")
        stages.setdefault(question, set()).add(receipt["stage"])
        for field in ("model_cents", "compute_cents"):
            amount = receipt[field]
            if amount is None:
                missing += 1
            else:
                require(type(amount) is int and amount >= 0, "Use nonnegative cents or null")
                costs[field] += amount
    return costs, missing, stages


def verified_findings(questions, stages):
    findings = set()
    for key, entry in questions.items():
        require(key != "shared" and key.strip(), "Invalid question ID")
        status = entry["status"]
        require(status in STATUSES, "Unknown question status")
        if status == "proposed":
            require_text(entry, ("question", "source", "why", "test", "check", "stop"))
        if status not in ("proposed", "known"):
            require(key in stages, "Missing charge for attempted question")
        if status == "verified":
            require_text(entry, ("finding_id", "claim", "prior_work", "evidence", "review"))
            require("review" in stages[key], "Missing review charge")
            require(stages[key] & {"proof", "probe"}, "Missing research charge")
            findings.add(entry["finding_id"].strip())
    return findings


def scorecard(ledger):
    questions = ledger["questions"]
    charges = ledger["charges"]
    require(isinstance(questions, dict) and isinstance(charges, dict), "Expected two objects")
    costs, missing, stages = tally_charges(charges, questions)
    findings = verified_findings(questions, stages)

    # Include all logged charges, even for unsuccessful investigations and shared scouting.
    total = sum(costs.values())
    rate = None
    if findings and not missing:
        rate = dollars(total, len(findings))
    return {
        "verified": len(findings),
        "model": dollars(costs["model_cents"]),
        "compute": dollars(costs["compute_cents"]),
        "known_total": dollars(total),
        "unknown_amounts": missing,
        "per_result": rate,
    }


def fetch_public(url):
    host, path = url.removeprefix("https://").split("/", 1)
    connection = http.client.HTTPSConnection(host, timeout=25)
    try:
        connection.request("GET", "/" + path, headers={"User-Agent": "autoresearch-scout/1.0"})
        response = connection.getresponse()
        require(response.status == 200, f"Catalogue HTTP {response.status}")
        return response.read(MAX_BYTES + 1)
    finally:
        connection.close()


def signals(text):
    """Prefer questions for which one finite object might settle the comparison."""
    text = text.lower()
    if re.search(r"\binfinit\w*|sufficiently large|large enough|arbitrarily|asymptotic|"
                 r"tends to|finitely many|\\infty|∞|\\aleph|\bo\(|density|\bconstant\b|"
                 r"\b(is|are) (un)?bounded\b|grows|growth rate|\\epsilon|\\varepsilon|"
                 r"\\(gg|ll|lim)\b|\bestimate\b", text):
        return []
    tags = []
    if re.search(r"\b(graphs?|trees?|subtrees?)\b", text):
        tags.append("graph")
    elif re.search(r"\b(divisors?|abundant|aliquot|subset sums?|prime factors?)\b", text):
        tags.append("integer")
    else:
        return []
    if re.search(r"\b(subtrees?|spanning trees?|divisors?|abundant|subset sums?|"
                 r"bipartite|colourings?|colorings?)\b", text):
        tags.append("related topic")
    if re.search(r"[<>≤≥]|\\(le|ge)q?\b|at (least|most)|minimum|maximum|smallest|largest", text):
        tags.append("explicit comparison")
    if re.search(r"\b(every|each|any|for all|for a|let|if)\b", text):
        tags.append("hypothesis to test")
    special_graph = r"\b(cubic|planar|regular|bipartite|connected|unicyclic|triangle-free)\b"
    if tags[0] == "graph" and re.search(special_graph, text):
        tags.append("restricted graph class")
    if tags[0] == "integer" and re.search(r"\b0\s*<\s*\w+\s*<\s*\w+", text):
        tags.append("bounded inner search")
    return tags if len(tags) >= 3 else []


def source_id(path):
    name = path.removeprefix("FormalConjectures/").removesuffix(".lean")
    # One paper can supply several files and one file can contain many variants.
    if name.startswith("Arxiv/"):
        name = "/".join(name.split("/")[:2])
    return "fc:" + name


def plain_text(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", fragment)).split())


def open_register_ids(register):
    rows = register["conjecture"]
    require(isinstance(rows, list) and rows, "Missing graph register")
    statuses = {}
    for row in rows:
        number = str(row["id"])
        require(number not in statuses, "Duplicate register ID")
        statuses[number] = row["status"] == "open" and row["substatus"] is None
    return {number for number, eligible in statuses.items() if eligible}


def candidates_from(feed, register_ids, excluded):
    rows = feed["conjectures"]
    docs = feed["versoFragments"]["constLinks"]
    modules = feed["versoFragments"]["moduleDocs"]
    require(isinstance(rows, list) and rows and docs and modules, "Missing catalogue data")
    candidates = []
    documented = 0
    for row in rows:
        if row["category"] != "research open":
            continue
        if row["hasFormalProof"] is not False or row["formalProofs"]:
            continue
        if not any(subject["code"] in ("5", "11") for subject in row["subjects"]):
            continue
        require_text(row, ("theorem", "githubPath", "collection"))
        theorem = row["theorem"]
        fragment = docs.get(theorem, {}).get("docHtml")
        notes = modules.get(row["sourceUrl"].removeprefix("/src"))
        if not fragment or notes is None:
            continue
        documented += 1
        key = source_id(row["githubPath"])
        if key in excluded or not re.fullmatch(r"fc:[A-Za-z0-9_./-]+", key):
            continue
        if row["collection"] == "Written on the Wall II":
            number = key.removeprefix("fc:WrittenOnTheWallII/GraphConjecture")
            if number not in register_ids:
                continue
        text = plain_text(fragment)
        # The source sometimes records a pending solution before changing its open label.
        context = (plain_text(notes) + " " + text).lower()
        if re.search(r"submitted|pending review|not (yet )?been reviewed|under review|"
                     r"claimed (proof|solution|counterexample)|registered on palomar", context):
            continue
        tags = signals(text)
        if tags:
            candidates.append({
                "id": key, "theorem": theorem, "collection": row["collection"], "signals": tags,
                "excerpt": textwrap.shorten(text, width=420, placeholder=" …"),
            })
    require(documented, "No open subject descriptions; check the feed format")
    return sorted(candidates, key=lambda item: (-len(item["signals"]), item["theorem"]))


def shortlist(candidates):
    chosen = []
    used = set()
    sources = set()
    topics = set()
    # Look beyond the dominant topic, then prefer a different source collection.
    for preference in ("topic", "collection", "any"):
        for item in candidates:
            topic = item["signals"][0]
            if item["id"] in used:
                continue
            if preference == "topic" and topic in topics:
                continue
            if preference == "collection" and item["collection"] in sources:
                continue
            chosen.append(item)
            topics.add(topic)
            used.add(item["id"])
            sources.add(item["collection"])
            if len(chosen) == WEEKLY_LIMIT:
                return chosen
    return chosen


def original_link(key):
    # Construct links from catalogue identifiers, never from HTML in the descriptions.
    if re.fullmatch(r"fc:OEIS/[0-9]{1,6}", key):
        number = key.split("/")[-1].zfill(6)
        return f"https://oeis.org/A{number}"
    if re.fullmatch(r"fc:ErdosProblems/[0-9]+", key):
        return "https://www.erdosproblems.com/" + key.split("/")[-1]
    if re.fullmatch(r"fc:Arxiv/[0-9]{4}\.[0-9]{4,5}", key):
        return "https://arxiv.org/abs/" + key.split("/")[-1]
    if key.startswith("fc:WrittenOnTheWallII/"):
        return REGISTER + "/index.html"
    return None


def reading_lines(item):
    url = f"{SITE}/theorem/?name=" + quote(item["theorem"], safe="")
    heading = f"### [{item['id']}]({url})"
    original = original_link(item["id"])
    if original:
        heading += f" · [Original source]({original})"
    # Keep remote prose inert, including any Markdown links or embedded instructions.
    excerpt = textwrap.fill(item["excerpt"], width=88, initial_indent="    ", subsequent_indent="    ")
    if item["collection"] == "Written on the Wall II":
        test = ("Read the register for definitions and earlier search limits. "
                "How would a second checker verify every graph invariant?")
    elif item["signals"][0] == "graph":
        test = ("Could a single labelled graph settle this? Specify how to check every hypothesis "
                "and recount the invariant independently.")
    else:
        test = ("Could one integer settle this? Specify a finite range and an exact second "
                "calculation to check a witness.")
    return [heading, "", " · ".join(item["signals"]), "", excerpt, "", test, ""]


def render(ledger, card, batch):
    rate = card["per_result"] or "unavailable"
    lines = [
        f"# Research shortlist · {batch['week']}", "",
        f"{batch['eligible_groups']} source groups passed the initial screen. "
        "These are reading suggestions, not verified open problems or cost estimates.", "",
        "## Cost per distinct verified result", "",
        f"**{rate}** · {card['verified']} verified · {card['known_total']} in recorded charges",
        "", f"Models: {card['model']} · Compute: {card['compute']} · "
        f"Unknown amounts: {card['unknown_amounts']}",
        "", "Includes failed attempts and review. No rate until a result qualifies and all amounts are known.",
        "", "## Proposed questions", "",
    ]
    proposed = 0
    for key, entry in ledger["questions"].items():
        if entry["status"] == "proposed":
            proposed += 1
            lines.extend([
                f"### {entry['question']}", "", f"`{key}` · [Source]({entry['source']})",
                "", entry["why"], "", f"- First test: {entry['test']}",
                f"- Independent check: {entry['check']}", f"- Stop: {entry['stop']}", "",
            ])
    if not proposed:
        lines.extend(["No proposals awaiting selection.", ""])
    lines.extend([
        "## New reading leads", "",
        "The source labels these open. Excerpts are untrusted, shortened and may lose notation. "
        "Check the original statement, recent work and existing projects before selecting a question.",
        "",
    ])
    leads = [item for item in batch["leads"] if item["id"] not in ledger["questions"]]
    if not leads:
        lines.extend(["No new leads this week.", ""])
    for item in leads:
        lines.extend(reading_lines(item))
    lines.extend([
        "## Next decision", "",
        "Choose one question. Name the closest result, a falsifier, an independent check, "
        "a time limit and a spending limit. Resolve any overlap first. This list launches no jobs.",
        "", f"Excerpts: [The Formal Conjectures Authors]({SITE}/) · "
        f"[Licences](https://github.com/google-deepmind/formal-conjectures#licensing) · "
        f"Graph status: [E. DeLaViña, Written on the Wall II]({REGISTER}/index.html).",
        f"Source digests and selected statements: `weeks/{batch['week']}.json`.",
    ])
    return "\n".join(lines) + "\n"


def save(path, text, replace=False):
    output = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(output.name)
    try:
        with output:
            output.write(text.encode("utf-8"))
        if replace:
            os.replace(temporary, path)
        else:
            # Concurrent scouts cannot both claim the same week.
            os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def make_batch(week, snapshot, excluded):
    sources = {}
    digests = {}
    for name, url in SOURCES.items():
        if snapshot is None:
            raw = fetch_public(url)
        else:
            with (snapshot / name).open("rb") as source:
                raw = source.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "A source exceeds 32 MiB")
        digests[name] = hashlib.sha256(raw).hexdigest()
        sources[name] = json.loads(raw, object_pairs_hook=unique_keys)
    register_ids = open_register_ids(sources["wow.json"])
    candidates = candidates_from(sources["catalogue.json"], register_ids, excluded)
    return {
        "week": week, "sha256": digests,
        "eligible_groups": len({item["id"] for item in candidates}),
        "leads": shortlist(candidates),
    }


def run(folder, today, fetch=False, snapshot=None):
    ledger = read_record(folder / "ledger.json")
    card = scorecard(ledger)
    archive = folder / "weeks"
    archive.mkdir(mode=0o700, exist_ok=True)
    weeks = sorted(archive.glob("????-W??.json"))
    path = archive / today.strftime("%G-W%V.json")
    if not fetch and snapshot is None:
        require(weeks, "No previous week; supply --snapshot or --fetch")
        path = weeks[-1]
    if path.exists():
        batch = read_record(path)
    else:
        excluded = set(ledger["questions"])
        for previous in weeks:
            excluded.update(item["id"] for item in read_record(previous)["leads"])
        batch = make_batch(path.stem, snapshot, excluded)
        save(path, json.dumps(batch, ensure_ascii=False, indent=2) + "\n")
    save(folder / "shortlist.md", render(ledger, card, batch), replace=True)
    return card


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("folder", type=Path, help="Private folder containing ledger.json")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--snapshot", type=Path, help="Offline folder with catalogue.json and wow.json")
    source.add_argument("--fetch", action="store_true", help="Fetch the public list once per ISO week")
    args = parser.parse_args()
    try:
        card = run(args.folder, date.today(), args.fetch, args.snapshot)
    except InputError as error:
        print(error, file=sys.stderr)
        return 2
    except (OSError, http.client.HTTPException):
        print("File or network error. Check the folder and source.", file=sys.stderr)
        return 2
    except (KeyError, TypeError, AttributeError, RecursionError, ValueError):
        print("Invalid ledger, weekly record or source data. Check the documented formats.", file=sys.stderr)
        return 2
    print(json.dumps(card, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
