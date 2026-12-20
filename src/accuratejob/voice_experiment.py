"""Paired experiment with the same jobs, facts and generation budget; publishes summary metrics only."""
import json
from collections import defaultdict
from datetime import datetime
from statistics import mean

from sklearn.feature_extraction.text import TfidfVectorizer

from .checks import style_metrics as sm
from .checks.grounding import ground_sentences
from .config import load_personal
from .llm import LLMRouter, OllamaError
from .matching import evidence_units
from .tailoring.letters import assemble_body, commentary_prompt, select_bullets
from .tailoring.retrieval import original
from .tailoring.style import banned_list, load_corpus
from .tailoring.voice import _measure, learn_habits, select_exemplars, topic_leaks, voice_distance


def _queue(root, include_unwritten=False):
    seen = set()
    for path in sorted(root.glob("*/*/package.json"), reverse=True):
        if not path.resolve().is_relative_to(root.resolve()):
            continue
        pkg = json.loads(path.read_text())
        letter = pkg.get("cover_letter") or {}
        job = pkg["job"]
        eligible = letter.get("base_answer_id") == "facts"
        if include_unwritten and not letter and pkg.get("route"):
            eligible = True
        if job["id"] not in seen and eligible:
            seen.add(job["id"])
            yield job, letter.get("hook") or ""


def _rank(query, items):
    if not items:
        return []
    matrix = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit_transform([query, *items])
    scores = (matrix[1:] @ matrix[0].T).toarray().ravel()
    return [items[i] for i in sorted(range(len(items)), key=lambda i: -scores[i])]


def run_voice(settings, limit=None, *, include_unwritten=False, sample_file=None):
    if limit is not None and limit <= 0:
        raise SystemExit("--limit must be a positive integer")
    pd = load_personal(settings)
    cleaning = {}
    if sample_file:
        from .resume_parse import extract_text
        from .tailoring.voice import prepare_sample
        sample = prepare_sample(extract_text(sample_file.read_bytes(), sample_file.name))
        corpus = sample["text"]
        cleaning = sample["removed"]
    else:
        corpus = "\n\n".join(load_corpus(settings, pd))
    jobs = list(_queue(settings.output_dir / "queue", include_unwritten))[:limit]
    units = [u for u in evidence_units(pd) if u[0] in {"experience", "project", "story"}]
    if not jobs or len(sm.words(corpus.replace("[quote]", ""))) < 20 or not units:
        raise SystemExit("Needs facts-based letters, writing samples and profile facts")
    llm = LLMRouter(settings, require_local=True)
    h = learn_habits(corpus)
    stats = sm.features(corpus.replace("[quote]", ""))
    examples = "\nStyle examples only. Never copy content or claims:\n" + "\n\n".join(select_exemplars(corpus))
    variants = {"A": f"Mean sentence length {stats['sent_len_mean']}, contractions per 100 words {stats['contraction_rate']}.",
                "B": "", "C": examples}
    openings = [a["answer"] for a in pd.answers if original(a) and a["question_type"] == "letter_opening"]
    if openings:
        variants["D"] = variants["C"]
    raw = settings.output_dir / "voice_experiment" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    if not raw.resolve().is_relative_to(settings.output_dir.resolve()):
        raise ValueError("Experiment texts must be saved inside the output folder")
    raw.mkdir(parents=True, exist_ok=False)
    results = defaultdict(list)
    drafts = defaultdict(list)
    facts = [u[2] for u in units]
    used_leads = set()
    for i, (job, hook) in enumerate(jobs):
        jd = job["title"] + " " + job["company"] + " " + job["description"]
        ranked = _rank(jd, list(dict.fromkeys(line for kind, _, line in units if kind != "story")))
        selected = select_bullets(ranked, used_leads)[:2]
        if not selected:
            raise SystemExit("At least one work or project fact is needed")
        used_leads.add(selected[0])
        for key, style in variants.items():
            opening = _rank(jd, openings)[0] if key == "D" else ""
            system, prompt, anchors = commentary_prompt(jd, hook, selected, style, opening, habits=h if key != "A" else None)
            try:
                body, _ = llm.complete("voice_letter", system, prompt, temperature=.2)
            except OllamaError as exc:
                if "incomplete/empty" not in str(exc) and "overflowed" not in str(exc):
                    raise
                body, _ = llm.complete("voice_letter", system, prompt + "\nStop after the final question.",
                                       temperature=.35)
            if not body or not body.strip():
                raise RuntimeError("The local model returned no text")
            body = assemble_body(anchors, body.strip().removeprefix(opening).strip())
            text = (opening + "\n" + body).strip()
            (raw / f"{i+1}-{key}.txt").write_text(text)
            drafts[key].append(text)
            claims = [r for r in ground_sentences(body, facts, job["company"], units=units) if r["kind"] == "claim"]
            distance = voice_distance(text, h)
            m = _measure(text)
            count = len(sm.words(text))
            results[key].append(dict(voice_score=distance["score"], closer_to_writer=distance["closer_to_writer"],
                grounded_claims=sum(r["supported"] for r in claims) / max(len(claims), 1),
                topic_leaks=len(topic_leaks(text, h, " ".join([jd, opening, *facts]))),
                banned_hits=len(sm.banned_hits(text, banned_list(pd.style))), words=count,
                short_share=m["short_share"], markers=sum(m["markers"].values()), marker_rate=m["marker_rate"],
                opener_share=m["opener_share"], length_ok=150 <= count <= 230,
                density_ok=m["marker_rate"] <= 1.5*h["marker_rate"], opener_ok=m["opener_share"] <= .10))
            print(f"{i+1}/{len(jobs)} {key}", flush=True)
    out = settings.root / "reports/experiments/voice"
    out.mkdir(parents=True, exist_ok=True)
    summary = {k: {metric: round(mean(r[metric] for r in rows), 4) for metric in rows[0]} for k, rows in results.items()}
    for key, texts in drafts.items():
        summary[key]["homogeneity"] = sm.homogeneity(texts)
    sample_stats = dict(words=int(stats["words"]), removed=cleaning, topic_count=len(h["topic_terms"]),
                        signature_count=len(h["signature_phrases"]),
                        overlap=len(set(h["topic_terms"]) & set(sm.words(" ".join(h["signature_phrases"])))),
                        no_first_person=int("first_person" in h["cannot_learn"]))
    data = dict(jobs=len(jobs), sample_marker_rate=round(h["marker_rate"], 4), sample=sample_stats, groups=summary)
    (out / "results.json").write_text(json.dumps(data, indent=2) + "\n")
    lines = ["# Writing habits comparison", "", f"{len(jobs)} jobs per group. The sample has {h['marker_rate']:.2f} connectives per 100 words.",
             "A: statistics profile. B: habits card. C: habits card plus examples. D: also your own opening, if there is one.",
             "homogeneity is the word-order similarity of the two most similar letters in a group.",
             "Every group uses the same source sentences for a job; openings already used for other jobs get lower priority. The model adds the job analysis. All claims are checked.",
             "The first complete result per group and job is used, averaged over jobs on the body text before sentences are removed. Greetings and sign-offs are excluded. Your own opening is not counted as a claim to verify. No claims scores zero.",
             "length_ok, density_ok and opener_ok are the shares that meet the limits for word count, connective density and repeated openers.", "",
             "|Metric|" + "|".join(summary) + "|", "|---|" + "---:|" * len(summary)]
    lines.insert(2, "")
    if include_unwritten:
        lines.insert(2, "Includes tiered jobs without a cover letter; their letters are generated only for this experiment.")
    if cleaning:
        references = "references removed" if cleaning["references"] else "no references heading found"
        missing = "Sample has no first person, so how you introduce yourself can't be learned." if sample_stats["no_first_person"] else ""
        lines.insert(2, f"{sample_stats['words']} words after cleaning; removed {cleaning['header']} header lines, {cleaning['quotes']} quotes and {cleaning['citations']} citations; {references}; topic words overlapping signature phrases: {sample_stats['overlap']}. {missing}")
    for metric in summary["A"]:
        lines.append("|" + metric + "|" + "|".join(str(v[metric]) for v in summary.values()) + "|")
    (out / "REPORT.md").write_text("\n".join(lines) + "\n")
    return out
