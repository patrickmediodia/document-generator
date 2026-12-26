"""The content types of Word documents and templates."""

_WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml."
# What a client sends a .docx or .dotx file as.
FILES = (f"{_WORD}document", f"{_WORD}template")
# What a package declares its main part as.
MAIN_PARTS = (f"{_WORD}document.main+xml", f"{_WORD}template.main+xml")
