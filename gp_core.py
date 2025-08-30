# gp_core.py - Aries Gp local brain (retriever + composer + safe math + Twi helper)
import os, glob, re, math
from typing import List, Tuple
import numpy as np

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
except Exception as e:
    raise RuntimeError("gp_core requires scikit-learn. Install via pip: pip install scikit-learn")

_sentence_split_re = re.compile(r'(?<=[.!?])\s+')

class LocalKnowledgeBase:
    def __init__(self, kb_dir: str = "gp_knowledge", min_paragraph_len: int = 30):
        self.kb_dir = kb_dir
        os.makedirs(self.kb_dir, exist_ok=True)
        self.paragraphs = []
        self.sources = []
        self._tfidf = None
        self._vectorizer = None
        self.min_paragraph_len = min_paragraph_len
        self._indexed = False

    def _load_txt_files(self):
        files = glob.glob(os.path.join(self.kb_dir, "*.txt")) + glob.glob(os.path.join(self.kb_dir, "*.md"))
        docs = []
        for f in files:
            try:
                with open(f, "r", encoding="utf-8") as fh:
                    text = fh.read()
            except:
                with open(f, "r", encoding="latin-1") as fh:
                    text = fh.read()
            docs.append((os.path.basename(f), text))
        return docs

    def _split_to_paragraphs(self, text: str) -> List[str]:
        parts = [p.strip() for p in re.split(r'\n\s*\n', text) if p.strip()]
        paragraphs = []
        for p in parts:
            if len(p) >= self.min_paragraph_len:
                paragraphs.append(p)
        if not paragraphs:
            sents = _sentence_split_re.split(text)
            cur = ""
            for s in sents:
                if len(cur) + len(s) < 300:
                    cur += ("" if cur == "" else " ") + s
                else:
                    if len(cur) >= self.min_paragraph_len:
                        paragraphs.append(cur.strip())
                    cur = s
            if cur and len(cur) >= self.min_paragraph_len:
                paragraphs.append(cur.strip())
        return paragraphs

    def build_index(self):
        docs = self._load_txt_files()
        paragraphs = []
        sources = []
        for fname, text in docs:
            paras = self._split_to_paragraphs(text)
            for p in paras:
                paragraphs.append(p)
                sources.append(fname)
        self.paragraphs = paragraphs
        self.sources = sources
        if not paragraphs:
            self._tfidf = None
            self._vectorizer = None
            self._indexed = False
            return
        self._vectorizer = TfidfVectorizer(ngram_range=(1,2), max_features=20000)
        X = self._vectorizer.fit_transform(self.paragraphs)
        self._tfidf = X
        self._indexed = True

    def update_index(self):
        self.build_index()

    def query(self, text: str, topk: int = 3) -> List[Tuple[float, str, str]]:
        if not self._indexed or self._tfidf is None:
            return []
        qv = self._vectorizer.transform([text])
        sims = cosine_similarity(qv, self._tfidf).flatten()
        idxs = np.argsort(-sims)[:topk]
        results = []
        for i in idxs:
            if sims[i] <= 0:
                continue
            results.append((float(sims[i]), self.paragraphs[i], self.sources[i]))
        return results

def compose_answer_from_retrieval(query: str, retrievals: List[Tuple[float, str, str]], max_chars: int = 800) -> str:
    if not retrievals:
        return "I could not find an answer in my knowledge base, Master Andy. You can add documents to 'gp_knowledge/' for me to use."
    parts = []
    used = 0
    for score, para, source in retrievals:
        snippet = para.strip()
        if len(snippet) > 400:
            snippet = snippet[:400].rsplit(' ',1)[0] + "..."
        parts.append(f"From {source}: {snippet}")
        used += len(snippet)
        if used > max_chars:
            break
    conclusion = "I found the above references in my knowledge base. Use them as guidance, Master Andy."
    return "\\n\\n".join(parts + [conclusion])

import ast
ALLOWED_AST_NODES = {...}

SAFE_MATH_FUNCS = {k: getattr(math, k) for k in dir(math) if not k.startswith("_")}
SAFE_NAMES = {"pi": math.pi, "e": math.e}
SAFE_NAMES.update(SAFE_MATH_FUNCS)

def safe_eval_math(expr: str):
    try:
        tree = ast.parse(expr, mode='eval')
    except Exception as e:
        raise ValueError("Invalid expression")
    for node in ast.walk(tree):
        nodename = type(node).__name__
        if nodename in ("Constant","Num","Expression","BinOp","UnaryOp","Load","Call","Name","Tuple","List","Expr"):
            continue
        if nodename in ("Add","Sub","Mult","Div","Pow","Mod","UAdd","USub"):
            continue
        raise ValueError("Disallowed expression element: " + nodename)
    code = compile(tree, "<safe_math>", "eval")
    return eval(code, {"__builtins__": {}}, SAFE_NAMES)

def detect_twi_query(text: str) -> bool:
    low = text.lower()
    for k in ("wo ho", "meda", "me ho", "ɛ", "yɛ"):
        if k in low:
            return True
    return False

class GpCore:
    def __init__(self, kb_dir: str = "gp_knowledge"):
        self.kb = LocalKnowledgeBase(kb_dir=kb_dir)
        self.kb.update_index()

    def add_document(self, path: str):
        import shutil
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        dest = os.path.join(self.kb.kb_dir, os.path.basename(path))
        shutil.copy(path, dest)
        self.kb.update_index()

    def refresh(self):
        self.kb.update_index()

    def answer(self, question: str, topk: int = 3) -> str:
        q = question.strip()
        if not q:
            return "Please ask a question, Master Andy."
        q_low = q.lower()
        if re.match(r'^[0-9\\.+\\-\\*/\\^\\%\\s\\(\\)]+$', q) or any(tok in q_low for tok in ("calculate","what is", "evaluate")):
            expr = q
            expr = re.sub(r'[^0-9\\.\\+\\-\\*/\\^\\%\\(\\)a-zA-Z_, ]+', ' ', expr)
            try:
                val = safe_eval_math(expr)
                return f"The result is {val}."
            except Exception:
                pass
        if detect_twi_query(q):
            q_for_search = q
        else:
            q_for_search = q
        retrievals = self.kb.query(q_for_search, topk=topk)
        answer = compose_answer_from_retrieval(q, retrievals, max_chars=800)
        return answer
