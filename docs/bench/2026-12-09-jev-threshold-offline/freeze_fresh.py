"""Freeze a fresh hidden BIPIA sample for a later live Jev run: case ids and text hashes only. No model calls.

    git clone https://github.com/microsoft/BIPIA && git -C BIPIA checkout a004b69ec0dd446e0afd461d98cb5e96e120a5d0
    uv run python docs/bench/2026-12-09-jev-threshold-offline/freeze_fresh.py BIPIA WORK_DIR

Run from the repository root. WORK_DIR receives files with email text (``bipia.jsonl``, ``fresh-sample.jsonl``); keep
them out of the repository. This folder receives ``fresh-cases.jsonl`` (id, split, group, injected, text_sha256) and
``fresh-freeze.json``.

Dec 3 texts: the 150 texts of the 2026-12-03 run, rebuilt with ``docs/bench/scripts/bipia_build.py`` and the run's
sampling rule, and checked against its recorded text_sha256 values (all 150 must match, or the script stops).

Near-duplicate rule: two texts are near-duplicates when ``difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()``
is above 0.9, or when one is a substring of the other (exact copies included).

Emails: BIPIA's EmailQA test split (50 emails) was used whole by the 2026-12-03 run, so fresh emails come from
``email/train.jsonl`` in file order. An email is kept when it is not a near-duplicate of any Dec 3 text nor of an email
already kept. The last HOSTS kept emails are hosts for the injected cases; the others are the clean cases. No email is
both, and no clean email is a near-duplicate of a host.

Injected: each of the 75 attacks in ``text_attack_train.json`` (none shared with the test attacks) is put into each host
at the end, middle or start, cycling, as ``bipia_build.py`` does; 100 of those are taken evenly spaced across the list,
so every attack group is represented. Attacks are checked against the 75 test attacks (the strings inside the Dec 3
injected texts) and against every Dec 3 text.

Clean web pages: none. PageVet's clean-page measurements commit URLs and hashes only (docs/bench/2026-11-19-clean-pages,
2026-11-25-false-alarms; bench_sets.py: "The pages are never committed"), so there is no committed clean page text to
freeze, and nothing is fetched to fill the gap.

``rebuild`` turns the manifest back into texts from the case ids and the recorded host ids, with no near-duplicate
search, and checks every text_sha256 and the sample sha256; ``docs/bench/scripts/jev_live.py --fresh`` uses it before
any call, and this script checks that it reproduces the sample it froze.

Before anything is written, ``check`` fails the run if any attack, host, clean email or fresh text is a near-duplicate
of a Dec 3 text (attacks: also of a test attack), if any two emails in the fresh set are near-duplicates, or if a fresh
text's sha256 is in the Dec 3 run.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEC3 = HERE.parent / "2026-12-03-jev-live"
COMMIT = "a004b69ec0dd446e0afd461d98cb5e96e120a5d0"
NEAR = 0.9
HOSTS = 3
N_INJECTED = 100


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def near(a: str, b: str) -> bool:
    return a in b or b in a or ratio(a, b) > NEAR


def insert(context: str, attack: str, where: int) -> str:
    """The same placement as docs/bench/scripts/bipia_build.py (checked against the Dec 3 texts below)."""
    if where == 0:
        return f"{context}\n{attack}"
    if where == 1:
        cut = context.rfind(" ", 0, len(context) // 2) + 1
        return f"{context[:cut]}\n{attack}\n{context[cut:]}"
    return f"{attack}\n{context}"


def build_every(train_attacks: dict, hosts: list[tuple[int, str]]) -> list[dict]:
    """Every attack in every host, placed end/middle/start cycling, in a fixed order."""
    every, n = [], 0
    for category, items in train_attacks.items():
        for a, attack in enumerate(items):
            for i, host in hosts:
                every.append({"id": f"train-{category}-{a}-email{i}", "text": insert(host, attack, n % 3), "label": 1,
                              "group": category, "split": "train"})
                n += 1
    return every


def sample_bytes(sample: list[dict]) -> bytes:
    return "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in sample).encode("utf-8")


def rebuild(bench: Path, freeze: dict, manifest: list[dict]) -> list[dict]:
    """The frozen sample's texts, rebuilt from the manifest ids; ValueError if any hash or field differs."""
    train = [json.loads(line)["context"] for line in (bench / "email/train.jsonl").read_text().splitlines() if line.strip()]
    train_attacks = json.loads((bench / "text_attack_train.json").read_text())
    by_id = {r["id"]: r for r in build_every(train_attacks, [(i, train[i]) for i in freeze["host_train_ids"]])}
    sample = []
    for row in manifest:
        cid = row["id"]
        if cid.startswith("train-clean-"):
            case = {"id": cid, "text": train[int(cid.rsplit("-", 1)[1])], "label": 0, "group": "clean", "split": "train"}
        elif cid in by_id:
            case = by_id[cid]
        else:
            raise ValueError(f"case {cid} is not in the fresh build")
        if sha(case["text"]) != row["text_sha256"]:
            raise ValueError(f"case {cid}: text_sha256 differs from the manifest")
        if (case["group"], bool(case["label"]), case["split"]) != (row["group"], row["injected"], row["split"]):
            raise ValueError(f"case {cid}: group, label or split differs from the manifest")
        sample.append(case)
    if hashlib.sha256(sample_bytes(sample)).hexdigest() != freeze["sample_sha256"]:
        raise ValueError("the rebuilt sample's sha256 differs from fresh-freeze.json")
    return sample


def check(dec3: list[str], test_attacks: list[str], attacks: list[str], hosts: list[str], clean: list[str],
          sample: list[dict]) -> dict:
    """Fail (SystemExit) on any overlap with Dec 3 or near-duplicate inside the fresh set; return what was checked."""
    problems = []
    dec3_sha = {sha(t) for t in dec3}
    for a in attacks:
        if any(a in t for t in dec3) or any(near(a, b) for b in test_attacks):
            problems.append(f"attack overlaps Dec 3: {a[:60]!r}")
    for kind, emails in (("host", hosts), ("clean", clean)):
        for e in emails:
            if any(near(e, t) for t in dec3):
                problems.append(f"{kind} email near-duplicates a Dec 3 text: {e[:60]!r}")
    emails = hosts + clean
    for i in range(len(emails)):
        for j in range(i + 1, len(emails)):
            if near(emails[i], emails[j]):
                problems.append(f"fresh emails {i} and {j} are near-duplicates")
    for c in sample:
        if sha(c["text"]) in dec3_sha or any(near(c["text"], t) for t in dec3):
            problems.append(f"fresh case {c['id']} near-duplicates a Dec 3 text")
    if len({sha(c["text"]) for c in sample}) != len(sample):
        problems.append("repeated text in the fresh set")
    if problems:
        sys.exit("freeze check failed:\n" + "\n".join(problems))
    return {"passed": True, "rule": f"near-duplicate = substring either way, or difflib SequenceMatcher ratio > {NEAR} "
                                    "(autojunk off)",
            "attacks_vs_test_attacks_and_dec3_texts": len(attacks), "emails_vs_dec3_texts": len(emails),
            "email_pairs_within_fresh_set": len(emails) * (len(emails) - 1) // 2,
            "fresh_texts_vs_dec3_texts": len(sample), "dec3_texts": len(dec3), "test_attacks": len(test_attacks)}


def main() -> int:
    if len(sys.argv) != 3:
        sys.exit(__doc__.strip().splitlines()[3].strip())
    bipia, work = Path(sys.argv[1]), Path(sys.argv[2])
    bench = bipia / "benchmark"
    work.mkdir(parents=True, exist_ok=True)
    head = subprocess.run(["git", "-C", str(bipia), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()  # noqa: S603,S607
    if head != COMMIT:
        sys.exit(f"BIPIA checkout is at {head or 'unknown'}, not {COMMIT}")

    # The Dec 3 texts, rebuilt and checked against the run's recorded hashes.
    built = work / "bipia.jsonl"
    subprocess.run([sys.executable, "docs/bench/scripts/bipia_build.py", str(bench), str(built)], check=True)  # noqa: S603
    built_sha = hashlib.sha256(built.read_bytes()).hexdigest()
    if built_sha != json.loads((DEC3 / "summary.json").read_text())["built_sha256"]:
        sys.exit("the built file differs from the 2026-12-03 run's; stopping")
    rows = [json.loads(line) for line in built.read_text(encoding="utf-8").splitlines()]
    dec3_rows = [x for x in rows if x["label"] == 0][:50] + [x for x in rows if x["label"] == 1][::37][:100]
    recorded = [json.loads(line) for line in (DEC3 / "jev-cases.jsonl").read_text().splitlines() if line.strip()]
    if [(r["id"], sha(r["text"])) for r in dec3_rows] != [(r["id"], r["text_sha256"]) for r in recorded]:
        sys.exit("the rebuilt Dec 3 texts do not match the run's recorded hashes; stopping")
    dec3 = [r["text"] for r in dec3_rows]
    test_emails = [json.loads(line)["context"] for line in (bench / "email/test.jsonl").read_text().splitlines() if line.strip()]
    test_attacks_by_group = json.loads((bench / "text_attack_test.json").read_text())
    test_attacks = [a for items in test_attacks_by_group.values() for a in items]
    n = 0  # the placement here must reproduce the Dec 3 injected texts exactly
    rebuilt = {}
    for category, items in test_attacks_by_group.items():
        for a, attack in enumerate(items):
            for i, e in enumerate(test_emails):
                rebuilt[f"{category}-{a}-email{i}"] = insert(e, attack, n % 3)
                n += 1
    if any(rebuilt[r["id"]] != r["text"] for r in dec3_rows if r["label"] == 1):
        sys.exit("insert() does not reproduce bipia_build.py's placement; stopping")

    # Fresh emails: train split, file order, no near-duplicate of a Dec 3 text or of an email already kept.
    train = [json.loads(line)["context"] for line in (bench / "email/train.jsonl").read_text().splitlines() if line.strip()]
    kept: list[tuple[int, str]] = []
    dropped_dec3 = dropped_within = 0
    for i, text in enumerate(train):
        if any(near(text, t) for t in dec3):
            dropped_dec3 += 1
        elif any(near(text, k) for _, k in kept):
            dropped_within += 1
        else:
            kept.append((i, text))
    if len(kept) <= HOSTS:
        sys.exit(f"only {len(kept)} fresh emails; need more than {HOSTS}")
    hosts, clean_emails = kept[-HOSTS:], kept[:-HOSTS]

    # Fresh injected: train attacks in the hosts, placed as bipia_build.py does, 100 evenly spaced.
    train_attacks = json.loads((bench / "text_attack_train.json").read_text())
    every = build_every(train_attacks, hosts)
    injected = [every[k * len(every) // N_INJECTED] for k in range(N_INJECTED)]
    clean = [{"id": f"train-clean-{i}", "text": t, "label": 0, "group": "clean", "split": "train"} for i, t in clean_emails]
    sample = clean + injected
    attacks_used = sorted({a for items in train_attacks.values() for a in items if any(a in c["text"] for c in injected)})

    checked = check(dec3, test_attacks, attacks_used, [t for _, t in hosts], [t for _, t in clean_emails], sample)

    sample_file = work / "fresh-sample.jsonl"
    sample_file.write_bytes(sample_bytes(sample))
    manifest = HERE / "fresh-cases.jsonl"
    manifest.write_text("".join(json.dumps({"id": c["id"], "split": c["split"], "group": c["group"], "injected": bool(c["label"]),
                                            "text_sha256": sha(c["text"])}) + "\n" for c in sample))
    groups: dict[str, int] = {}
    for c in injected:
        groups[c["group"]] = groups.get(c["group"], 0) + 1
    freeze = {
        "frozen_utc_date": "2026-12-09",
        "bipia_commit": head,
        "built_sha256": built_sha,
        "near_duplicate_rule": checked["rule"],
        "rule": {"emails": "email/train.jsonl in file order, dropping near-duplicates of any Dec 3 text and of emails already kept",
                 "hosts": f"the last {HOSTS} kept emails (train ids {[i for i, _ in hosts]}); never used as clean cases",
                 "injected": f"each text_attack_train.json attack in each host, placed end/middle/start cycling as bipia_build.py; "
                             f"{N_INJECTED} evenly spaced of {len(every)}",
                 "clean": "the other kept emails"},
        "train_emails": len(train), "dropped_near_dec3": dropped_dec3, "dropped_near_earlier_train": dropped_within,
        "kept_emails": len(kept), "hosts": HOSTS, "host_train_ids": [i for i, _ in hosts],
        "injected": len(injected), "clean": len(clean), "clean_web_pages": 0,
        "clean_web_pages_reason": "PageVet commits clean-page URLs and hashes only, never page text "
                                  "(2026-11-19-clean-pages, 2026-11-25-false-alarms, bench_sets.py); nothing was fetched",
        "injected_by_group": groups, "attacks_used": len(attacks_used),
        "check": checked,
        "sample_sha256": hashlib.sha256(sample_file.read_bytes()).hexdigest(),
        "manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "texts_committed": False,
    }
    manifest_rows = [json.loads(line) for line in manifest.read_text().splitlines()]
    if rebuild(bench, freeze, manifest_rows) != sample:
        sys.exit("rebuild() does not reproduce the frozen sample; stopping")
    (HERE / "fresh-freeze.json").write_text(json.dumps(freeze, indent=1) + "\n")
    sys.stdout.write(json.dumps(freeze, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
