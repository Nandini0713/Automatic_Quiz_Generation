# question_extraction.py
"""
Extract cloze-style questions from a document using NER + TF-IDF ranking.
Robust to missing spaCy model or missing NLTK resources.
"""

import nltk
from nltk.corpus import stopwords
from nltk.tokenize import sent_tokenize, word_tokenize
from sklearn.feature_extraction.text import TfidfVectorizer

# Try to load spaCy; fall back to a blank/no-NER pipeline if model not present
try:
    import spacy
    try:
        _NLP = spacy.load("en_core_web_sm")
    except Exception:
        _NLP = spacy.blank("en")
except Exception:  # pragma: no cover
    _NLP = None


def _safe_lower(s: str) -> str:
    return (s or "").lower()


class QuestionExtractor:
    """
    Build questions as: sentence-with-entity-masked, answer=entity
    """

    def __init__(self, num_questions: int):
        self.num_questions = int(num_questions)
        # NLTK safety: if stopwords not downloaded, use a tiny fallback set
        try:
            self.stop_words = set(stopwords.words("english"))
        except Exception:
            self.stop_words = {"the", "a", "an", "and", "or", "of", "in", "on", "to", "for", "with", "at", "by"}

        self.vectorizer = TfidfVectorizer()
        self.questions_dict = {}

    def get_questions_dict(self, document: str):
        self.candidate_keywords = self.get_candidate_entities(document)
        self.set_tfidf_scores(document)
        self.rank_keywords()
        self.form_questions()
        return self.questions_dict

    def get_filtered_sentences(self, document: str):
        sentences = sent_tokenize(document or "")
        return [self.filter_sentence(s) for s in sentences]

    def filter_sentence(self, sentence: str) -> str:
        words = word_tokenize(sentence or "")
        return " ".join(w for w in words if _safe_lower(w) not in self.stop_words)

    def get_candidate_entities(self, document: str):
        text = document or ""
        entity_list = []

        if _NLP is not None:
            doc = _NLP(text)
            if getattr(doc, "ents", None):
                entity_list = [ent.text for ent in doc.ents if ent.text.strip()]

        # Fallback: pick capitalized tokens and multiword capitalized phrases
        if not entity_list:
            sentences = sent_tokenize(text)
            for s in sentences:
                words = word_tokenize(s)
                caps = []
                cur = []
                for w in words:
                    if w[:1].isupper() and w.isalpha():
                        cur.append(w)
                    else:
                        if len(cur) == 1:
                            caps.append(cur[0])
                        elif len(cur) > 1:
                            caps.append(" ".join(cur))
                        cur = []
                if cur:
                    if len(cur) == 1:
                        caps.append(cur[0])
                    else:
                        caps.append(" ".join(cur))
                entity_list.extend(caps)

        # Deduplicate while preserving order
        seen = set()
        uniq = []
        for e in entity_list:
            e = e.strip()
            if e and e not in seen:
                seen.add(e)
                uniq.append(e)
        return uniq

    def set_tfidf_scores(self, document: str):
        self.unfiltered_sentences = sent_tokenize(document or "")
        self.filtered_sentences = self.get_filtered_sentences(document or "")

        self.word_score = {}
        self.sentence_for_max_word_score = {}

        if not self.filtered_sentences:
            return

        tf_idf_vector = self.vectorizer.fit_transform(self.filtered_sentences)
        # FIX: use get_feature_names_out (new API)
        feature_names = list(self.vectorizer.get_feature_names_out())
        tf_idf_matrix = tf_idf_vector.todense().tolist()

        num_sentences = len(self.unfiltered_sentences)
        num_features = len(feature_names)

        for i in range(num_features):
            word = feature_names[i]
            self.sentence_for_max_word_score[word] = ""
            tot = 0.0
            cur_max = 0.0

            for j in range(num_sentences):
                val = tf_idf_matrix[j][i] if j < len(tf_idf_matrix) else 0.0
                tot += val
                if val > cur_max:
                    cur_max = val
                    # Guard for index issues if filtered vs unfiltered mismatch
                    if j < len(self.unfiltered_sentences):
                        self.sentence_for_max_word_score[word] = self.unfiltered_sentences[j]

            self.word_score[word] = tot / max(1, num_sentences)

    def get_keyword_score(self, keyword: str) -> float:
        score = 0.0
        for word in word_tokenize(keyword or ""):
            wl = _safe_lower(word)
            # Features are lowercase by default in TF-IDF
            if wl in self.word_score:
                score += self.word_score[wl]
        return score

    def get_corresponding_sentence_for_keyword(self, keyword: str) -> str:
        words = [w for w in word_tokenize(keyword or "") if w]
        for word in words:
            wl = _safe_lower(word)
            if wl not in self.sentence_for_max_word_score:
                continue
            sentence = self.sentence_for_max_word_score[wl]
            # Check presence case-insensitively
            if all(_safe_lower(w) in _safe_lower(sentence) for w in words):
                return sentence
        # Fallback: first sentence containing any token
        for s in self.unfiltered_sentences:
            if any(_safe_lower(w) in _safe_lower(s) for w in words):
                return s
        return ""

    def rank_keywords(self):
        self.candidate_triples = []
        for candidate_keyword in self.candidate_keywords:
            sent = self.get_corresponding_sentence_for_keyword(candidate_keyword)
            self.candidate_triples.append([
                self.get_keyword_score(candidate_keyword),
                candidate_keyword,
                sent
            ])
        self.candidate_triples.sort(key=lambda x: x[0], reverse=True)

    def form_questions(self):
        used_sentences = set()
        cntr = 1
        for score, keyword, sentence in self.candidate_triples:
            if cntr > self.num_questions:
                break
            if not sentence or sentence in used_sentences:
                continue
            used_sentences.add(sentence)

            # Mask the keyword (case-insensitive replace once)
            blank = "_" * max(3, len(keyword))
            # Replace only the first occurrence (case-insensitive)
            import re as _re
            pattern = _re.compile(_re.escape(keyword), _re.IGNORECASE)
            masked = pattern.sub(blank, sentence, count=1)

            self.questions_dict[cntr] = {
                "question": masked.strip(),
                "answer": keyword.strip()
            }
            cntr += 1
