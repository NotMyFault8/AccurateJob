"""One real JD + fictional answers. No application or production DB writes."""
import json
import sys
from pathlib import Path
from dataclasses import asdict
from accuratejob.config import load_personal, load_settings, ROOT
from accuratejob.bronze import load_bronze
from accuratejob.llm import LLMRouter
from accuratejob.embeddings import Embedder
from accuratejob.tailoring import Rewriter, AnswerBank, find_hook
from accuratejob.tailoring.style import build_style_profile
from accuratejob.matching import score_job
import tempfile

cfg = load_settings(ROOT/"samples/demo_settings.yaml")
if len(sys.argv)>2:
    cfg.raw["llm"]["local"]["host"]=sys.argv[2]
jobs=load_bronze(Path(sys.argv[1]))
job=next((j for j in jobs if "sql" in j.description.lower() and "analyst" in j.title.lower()),jobs[0])
pd=load_personal(cfg)
llm=LLMRouter(cfg,require_local=True)
emb=Embedder(cfg,require_local=True)
out=ROOT/"output/voice_demo"
out.mkdir(exist_ok=True,parents=True)
cfg.raw["paths"]["output_dir"]=str(out)
with tempfile.TemporaryDirectory() as folder:
    cfg.raw["paths"]["data_dir"]=folder
    pd.style=build_style_profile(cfg,pd,llm)
print("style",pd.style["description_model"],flush=True)
match=score_job(job,pd,cfg,llm,emb)
hook=find_hook(job,llm)
print(job.title,match.score,hook,flush=True)
bank=AnswerBank([a for a in pd.answers if a["question_type"]!="cover_letter"],pd.stories,emb)
letter=Rewriter(cfg,pd,llm,bank).tailor("Cover letter","cover_letter",job,hook)
result=dict(identity="Alex Demo (fictional)",job=job.to_dict(),match=asdict(match),style=pd.style,
            letter=asdict(letter),tasks=llm.task_usage,embedding_calls=emb.calls)
(out/"smoke.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(letter.text,letter.check,flush=True)
if letter.needs_review:
    sys.exit("Review required")
