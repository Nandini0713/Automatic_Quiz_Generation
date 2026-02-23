# question_generation_main.py
"""
Tie together question extraction and incorrect answer generation.
"""

import re
from nltk import sent_tokenize
from question_extraction import QuestionExtractor
from incorrect_answer_generation import IncorrectAnswerGenerator


class QuestionGeneration:
    def __init__(self, num_questions: int, num_options: int):
        self.num_questions = int(num_questions)
        self.num_options = int(num_options)
        self.question_extractor = QuestionExtractor(self.num_questions)

    def clean_text(self, text: str) -> str:
        text = (text or "").replace("\n", " ")
        sentences = sent_tokenize(text)
        cleaned_parts = []
        for sentence in sentences:
            # remove non-alphanumeric (keep space)
            cleaned_sentence = re.sub(r"([^\s\w]|_)+", "", sentence)
            # collapse spaces
            cleaned_sentence = re.sub(r"\s+", " ", cleaned_sentence).strip()
            if cleaned_sentence:
                # ensure terminal period
                if not cleaned_sentence.endswith("."):
                    cleaned_sentence += "."
                cleaned_parts.append(cleaned_sentence)
        return " ".join(cleaned_parts).strip()

    def generate_questions_dict(self, document: str):
        document = self.clean_text(document)
        questions_dict = self.question_extractor.get_questions_dict(document)
        iag = IncorrectAnswerGenerator(document)

        for idx, qa in list(questions_dict.items()):
            ans = qa.get("answer", "").strip()
            if not ans:
                # Drop question if we cannot determine an answer
                questions_dict.pop(idx, None)
                continue
            options = iag.get_all_options_dict(ans, self.num_options)
            questions_dict[idx]["options"] = options

        return questions_dict
