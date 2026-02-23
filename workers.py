# workers.py
from question_generation_main import QuestionGeneration
from pypdf import PdfReader
from pdf2image import convert_from_path
from PIL import Image
import pytesseract
import random

def parse_datetime_local(value: str):
    """
    Parse HTML datetime-local: 'YYYY-MM-DDTHH:MM' → naive datetime.
    """
    if not value:
        return None
    from datetime import datetime as _dt
    try:
        return _dt.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError:
        return None

def pdf2text(file_path: str, file_exten: str) -> str:
    content = ""
    if (file_exten or "").lower() == "pdf":
        try:
            reader = PdfReader(file_path)
            for page in reader.pages:
                text = page.extract_text() or ""
                content += text + "\n"
            if not content.strip():
                # Fallback to OCR
                pages = convert_from_path(file_path)
                for page in pages:
                    content += pytesseract.image_to_string(page) + "\n"
        except Exception:
            pages = convert_from_path(file_path)
            for page in pages:
                content += pytesseract.image_to_string(page) + "\n"
    elif (file_exten or "").lower() == "txt":
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
    return content or ""


def txt2questions(doc: str, num_questions, o=4) -> dict:
    """
    Build questions from text and return:
    {
      1: { "question": str, "answer": str, "options": [opt1, opt2, ...] },
      ...
    }
    Options include the correct answer (position randomized).
    """
    qgen = QuestionGeneration(num_questions, o)
    qdict = qgen.generate_questions_dict(doc or "")

    # Convert options dict → list in randomized order, preserving inclusion of answer
    for key in sorted(list(qdict.keys())):
        entry = qdict[key]
        opts_dict = entry.get("options", {})
        # Keep deterministic order before shuffle to avoid flaky tests
        opts_list = [opts_dict[i] for i in sorted(opts_dict.keys()) if i in opts_dict]
        # Shuffle for variety
        random.shuffle(opts_list)

        # Ensure the correct answer is present
        ans = entry.get("answer", "")
        if ans and ans not in opts_list:
            # Replace a random slot to include the correct one
            if opts_list:
                opts_list[random.randrange(len(opts_list))] = ans
            else:
                opts_list = [ans]

        # Deduplicate while preserving order
        seen = set()
        dedup = []
        for x in opts_list:
            if x not in seen:
                seen.add(x)
                dedup.append(x)

        # Ensure we have exactly o options (pad or trim)
        while len(dedup) < o:
            filler = f"Option {len(dedup) + 1}"
            if filler not in seen:
                dedup.append(filler)
                seen.add(filler)
        if len(dedup) > o:
            # Keep the first occurrence of answer and trim others
            if ans in dedup:
                # Move answer to a random index
                dedup.remove(ans)
                insert_at = random.randrange(min(o, max(1, len(dedup))))
                dedup = dedup[:o-1]
                dedup.insert(insert_at, ans)
            dedup = dedup[:o]

        entry["options"] = dedup

    return qdict
