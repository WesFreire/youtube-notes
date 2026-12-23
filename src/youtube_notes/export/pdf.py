from importlib.resources import as_file, files

from fpdf import FPDF

from youtube_notes.notes.markdown import format_time
from youtube_notes.notes.models import StudyPack

FONT = "dejavu"
FALLBACKS = (
    ("noto-sc", "NotoSansSC.ttf"),
    ("noto-kr", "NotoSansKR.ttf"),
    ("noto-emoji", "NotoEmoji.ttf"),
)


class _Doc:
    def __init__(self) -> None:
        self.pdf = FPDF(orientation="P", unit="mm", format="A4")
        self.pdf.set_margins(18, 18, 18)
        self.pdf.set_auto_page_break(True, margin=18)
        fonts = files("youtube_notes.export").joinpath("fonts")
        with as_file(fonts / "DejaVuSans.ttf") as regular:
            self.pdf.add_font(FONT, "", str(regular))
        with as_file(fonts / "DejaVuSans-Bold.ttf") as bold:
            self.pdf.add_font(FONT, "B", str(bold))
        for name, file in FALLBACKS:
            with as_file(fonts / file) as path:
                self.pdf.add_font(name, "", str(path))
        self.pdf.set_fallback_fonts([name for name, _ in FALLBACKS], exact_match=False)
        self.pdf.add_page()

    def text(self, text: str, size: float = 11, bold: bool = False, link: str = "") -> None:
        self.pdf.set_font(FONT, "B" if bold else "", size)
        self.pdf.multi_cell(0, size * 0.5, text, link=link, new_x="LMARGIN", new_y="NEXT")

    def heading(self, text: str, size: float = 13) -> None:
        self.pdf.ln(3)
        self.text(text, size=size, bold=True)
        self.pdf.ln(1)

    def linked(self, text: str, url: str, size: float = 11, bold: bool = False) -> None:
        self.text(text, size=size, bold=bold)
        self.text(url, size=9, link=url)

    def output(self) -> bytes:
        return bytes(self.pdf.output())


def _url(pack: StudyPack, start: float) -> str:
    return f"https://youtu.be/{pack.video_id}?t={int(start)}"


def render_pdf(pack: StudyPack) -> bytes:
    doc = _Doc()
    doc.text(pack.title, size=16, bold=True)
    doc.text(pack.source_url, size=9, link=pack.source_url)
    doc.heading("Summary")
    doc.text(pack.summary)
    doc.heading("Key Takeaways")
    for takeaway in pack.takeaways:
        doc.text(f"- {takeaway}")
    for topic in pack.topics:
        doc.heading(f"{topic.title} {format_time(topic.start)}")
        doc.text(_url(pack, topic.start), size=9, link=_url(pack, topic.start))
        doc.text(topic.explanation)
        for sub in topic.subtopics:
            doc.text(sub.title, size=12, bold=True)
            doc.text(sub.explanation)
        if topic.definitions:
            doc.text("Definitions", bold=True)
            for d in topic.definitions:
                doc.text(f"- {d.term}: {d.definition}")
        if topic.key_concepts:
            doc.text("Key concepts", bold=True)
            for concept in topic.key_concepts:
                doc.text(f"- {concept}")
        if topic.examples:
            doc.text("Examples", bold=True)
            for example in topic.examples:
                doc.text(f"- {example}")
    doc.heading("Flashcards", size=16)
    for i, c in enumerate(pack.flashcards, 1):
        doc.linked(f"{i}. {c.prompt} {format_time(c.start)}", _url(pack, c.start))
    doc.heading("Quiz", size=16)
    for i, q in enumerate(pack.quizzes, 1):
        doc.linked(f"{i}. {q.stem} {format_time(q.start)}", _url(pack, q.start))
        for n, choice in enumerate(q.choices):
            doc.text(f"- {chr(ord('A') + n)}. {choice}")
    doc.heading("Answers", size=16)
    doc.text("Flashcards", size=12, bold=True)
    for i, c in enumerate(pack.flashcards, 1):
        doc.text(f"{i}. {c.answer}")
    doc.text("Quiz", size=12, bold=True)
    for i, q in enumerate(pack.quizzes, 1):
        letter = chr(ord("A") + q.correct_index)
        doc.text(f"{i}. {letter}. {q.choices[q.correct_index]} — {q.explanation}")
    return doc.output()
