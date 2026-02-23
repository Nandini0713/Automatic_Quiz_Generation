# incorrect_answer_generation.py
"""
Generate incorrect alternative answers (distractors) for a given correct answer.
This version avoids heavyweight model downloads and falls back to document-aware heuristics.
"""

import re
import random
from collections import Counter
from nltk.tokenize import sent_tokenize, word_tokenize


def _normalize_token(w: str) -> str:
    return re.sub(r"[^\w\-']", "", w).strip().lower()


class IncorrectAnswerGenerator:
    """
    Generate incorrect options for a given answer based on:
     - Other named-like tokens and noun-ish tokens in the document
     - Frequency-based sampling (avoids stopwords via simple heuristics)
     - Type-aware tweaks for numbers/dates/case forms
    """

    def __init__(self, document: str):
        self.raw_doc = document or ""
        self.tokens = [t for t in map(_normalize_token, word_tokenize(self.raw_doc)) if t]
        self.vocab = [t for t in self.tokens if len(t) > 1 and not t.isnumeric()]
        self.freq = Counter(self.vocab)

        # Candidate pool: mid-frequency tokens (avoid top stop-like & bottom rare noise)
        most_common = [w for (w, c) in self.freq.most_common(200)]
        tail = [w for (w, c) in self.freq.items() if c == 1]
        self.candidates = [w for w in most_common if w not in tail]

        # If document is tiny, just fall back to all unique tokens
        if len(self.candidates) < 10:
            self.candidates = list({t for t in self.vocab})

    def _number_distractors(self, answer_num: float, k: int):
        wiggles = [-2, -1, 1, 2, -5, 5, -10, 10]
        base = set()
        random.shuffle(wiggles)
        for w in wiggles:
            base.add(str(int(answer_num + w)))
            if len(base) >= k:
                break
        # If still short, pad with nearby randoms
        while len(base) < k:
            base.add(str(int(answer_num + random.randint(-20, 20))))
        return list(base)

    def _case_variants(self, s: str):
        return list({s, s.title(), s.upper(), s.lower()})

    def _pick_doc_distractors(self, answer_norm: str, k: int):
        # Prefer tokens with similar shape/length
        length = len(answer_norm)
        near_len = [w for w in self.candidates if abs(len(w) - length) <= max(2, length // 3)]
        pool = near_len or self.candidates
        pool = [w for w in pool if w != answer_norm]
        random.shuffle(pool)
        out = []
        for w in pool:
            if w not in out and w != answer_norm:
                out.append(w)
            if len(out) >= k:
                break
        return out

    def get_all_options_dict(self, answer: str, num_options: int):
        """
        Returns:
            dict[int,str]: indices 1..num_options, exactly one is the correct answer.
        """
        num_options = max(2, int(num_options))
        options = set()

        answer = (answer or "").strip()
        if not answer:
            # If no answer, just sample anything from candidates
            sampled = random.sample(self.candidates, min(num_options, max(1, len(self.candidates))))
            while len(sampled) < num_options:
                sampled.append(f"Option {len(sampled)+1}")
            # Force one placeholder as "correct"
            correct_idx = random.randint(1, num_options)
            return {i + 1: (answer if (i + 1) == correct_idx else sampled[i]) for i in range(num_options)}

        answer_norm = _normalize_token(answer)

        # Type-aware distractors
        distractors = []
        # Numeric answers
        if answer_norm.replace(".", "", 1).isdigit():
            try:
                ans_num = float(answer_norm)
                distractors = self._number_distractors(ans_num, num_options - 1)
            except Exception:
                distractors = self._pick_doc_distractors(answer_norm, num_options - 1)
        else:
            # Mix document-based and case-variants to avoid duplicates
            doc_ds = self._pick_doc_distractors(answer_norm, max(2, num_options))
            var_ds = [v for v in self._case_variants(answer_norm) if v != answer]
            distractors = doc_ds + var_ds

        # Deduplicate and trim
        final_ds = []
        seen = set([answer.strip()])
        for d in distractors:
            d = d.strip()
            if not d or d in seen:
                continue
            seen.add(d)
            final_ds.append(d)
            if len(final_ds) >= num_options - 1:
                break

        # If still short, pad with generic fillers
        fillers = ["None of these", "Not applicable", "Cannot be determined", "All of the above"]
        for f in fillers:
            if len(final_ds) >= num_options - 1:
                break
            if f not in seen:
                final_ds.append(f)
                seen.add(f)

        # Ensure size
        while len(final_ds) < num_options - 1:
            filler = f"Option {len(final_ds) + 1}"
            if filler not in seen:
                final_ds.append(filler)
                seen.add(filler)

        # Inject the correct answer at a random position
        correct_idx = random.randint(1, num_options)
        out = {}
        di = 0
        for i in range(1, num_options + 1):
            if i == correct_idx:
                out[i] = answer
            else:
                out[i] = final_ds[di]
                di += 1

        return out
