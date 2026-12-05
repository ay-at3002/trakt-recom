"""Build vibe_synonyms.json: map extra vibe words to an existing lexicon alias with a small local embedding model.

BUILD TIME ONLY. Never imported by server.py, engine.py or vibes.py, and not run by bin/check or the tests. The app reads
only the JSON this writes (stdlib json). Needs a Python with torch and transformers (versions recorded in the PR) and
the model already in the local Hugging Face cache: it runs fully offline and never downloads anything.

    HF_HUB_OFFLINE=1 /opt/anaconda3/bin/python3 tools/build_vibe_synonyms.py [--report]

Method: embed every lexicon alias and every candidate word from tools/vibe_words.txt (CLS pooling, L2-normalised, as
the model card says). A word maps to its nearest alias when the cosine similarity is at least MIN_SIM and beats the
best alias of any OTHER mood by at least MARGIN; otherwise it is left out. Words the lexicon or the tag vocabulary
already understand are skipped.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"  # forced, not defaulted: the build never touches the network
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import vibes  # noqa: E402

MODEL = "BAAI/bge-small-en-v1.5"
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"  # pinned commit
WEIGHTS_SHA256 = "3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad"  # model.safetensors
FILES = ["config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json",
         "vocab.txt"]  # allow-list: never pytorch_model.bin or remote code
MIN_SIM = 0.80
MARGIN = 0.03
WORDS = ROOT / "tools" / "vibe_words.txt"
OUT = ROOT / "vibe_synonyms.json"


def read_words():
    out = []
    for line in WORDS.read_text().splitlines():
        out += line.split("#", 1)[0].split()
    return list(dict.fromkeys(out))


def load_model():
    from huggingface_hub import snapshot_download
    path = Path(snapshot_download(MODEL, revision=REVISION, local_files_only=True, allow_patterns=FILES))
    digest = hashlib.sha256((path / "model.safetensors").resolve().read_bytes()).hexdigest()
    if digest != WEIGHTS_SHA256:
        sys.exit(f"model.safetensors sha256 {digest} != pinned {WEIGHTS_SHA256}")
    from transformers import AutoModel, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(path, local_files_only=True, trust_remote_code=False)
    model = AutoModel.from_pretrained(path, local_files_only=True, trust_remote_code=False, use_safetensors=True)
    return tok, model.eval()


def embed(tok, model, texts):
    import torch
    with torch.no_grad():
        batch = tok(texts, padding=True, truncation=True, return_tensors="pt")
        return torch.nn.functional.normalize(model(**batch).last_hidden_state[:, 0], dim=-1)


def main():
    vocab = set(json.loads((ROOT / "tests" / "data" / "vibe_eval.json").read_text())["vocab"]) | vibes.KNOWN_TAGS
    aliases = sorted(vibes.BASE_ALIASES)  # hand-written aliases only: a rebuild ignores the current table
    mood_of = {a: id(vibes.LEXICON[a]) for a in aliases}  # aliases of one mood share one entry
    def known(w):  # what the hand-written lexicon and the tags already understand (not the current synonym table)
        forms = vibes._singulars(w)
        return any(f in vocab or f in vibes.BASE_ALIASES for f in (w, *forms)) or (
            len(forms[0]) > 2 and any(f in t.split("-") for f in forms for t in vocab))
    words = [w for w in read_words() if w.replace("-", "").isalpha() and not known(w)]
    tok, model = load_model()
    sims = embed(tok, model, [w.replace("-", " ") for w in words]) @ embed(tok, model, [a.replace("-", " ") for a in aliases]).T
    out, report = {}, []
    for i, w in enumerate(words):
        order = sims[i].argsort(descending=True).tolist()
        best = order[0]
        other = next(j for j in order if mood_of[aliases[j]] != mood_of[aliases[best]])
        s1, s2 = float(sims[i][best]), float(sims[i][other])
        ok = s1 >= MIN_SIM and s1 - s2 >= MARGIN
        report.append(f"{'MAP ' if ok else 'skip'} {w:20} -> {aliases[best]:18} {s1:.3f}   next mood: {aliases[other]:16} {s2:.3f}")
        if ok:
            out[w] = {"alias": aliases[best], "score": round(s1, 3)}
    doc = {"version": 1, "model": MODEL, "revision": REVISION, "min_sim": MIN_SIM, "margin": MARGIN,
           "words": dict(sorted(out.items()))}
    OUT.write_text(json.dumps(doc, indent=1) + "\n")
    print(f"{len(words)} candidate words, {len(out)} mapped, {len(words) - len(out)} left out -> {OUT.name}")
    if "--report" in sys.argv:
        print("\n".join(report))


if __name__ == "__main__":
    main()
