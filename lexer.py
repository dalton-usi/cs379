# PA 2: The USILang Lexer (final-project version: adds the CONST keyword).
#
# tokenize(source) turns USILang source text into a flat list of Token
# objects, ending in an EOF token with an empty lexeme.
#
# Design:
# - ONE compiled master regex built from named groups. The scanner walks
#   the source once with Pattern.match(source, pos), advancing pos by the
#   length of each match (no character-by-character state machine, no
#   second pass).
# - Whitespace and '#' comments are matched and discarded inline; no
#   Token object is ever created for them.
# - Keywords: the broad IDENT pattern matches first (maximal munch takes
#   the longest identifier-shaped run, e.g. all of "letter"), and only
#   then is the lexeme checked against the reserved-word table. So "let"
#   becomes LET while "letter" stays one IDENT.
# - Any character no pattern accepts falls through to the MISMATCH group
#   and raises LexError with the character and its 1-indexed line.

import re
from dataclasses import dataclass


@dataclass
class Token:
    type: str
    lexeme: str
    line: int


class LexError(Exception):
    pass


# Reserved words: an IDENT-shaped lexeme found here gets the keyword type.
KEYWORDS = {
    "let": "LET",
    "const": "CONST",  # Final project extension: constant declarations
}

# Order matters only between alternatives that can match at the same
# position. NEWLINE/SKIP/COMMENT come first so they are never tokens;
# MISMATCH is last so it only fires when nothing else matched.
_TOKEN_SPEC = [
    ("NEWLINE", r"\n"),
    ("SKIP", r"[ \t\r\f\v]+"),
    ("COMMENT", r"\#[^\n]*"),
    ("NUMBER", r"\d+"),
    ("IDENT", r"[A-Za-z_][A-Za-z0-9_]*"),
    ("PLUS", r"\+"),
    ("MINUS", r"-"),
    ("STAR", r"\*"),
    ("SLASH", r"/"),
    ("LPAREN", r"\("),
    ("RPAREN", r"\)"),
    ("ASSIGN", r"="),
    ("SEMI", r";"),
    ("MISMATCH", r"."),
]

_MASTER_RE = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in _TOKEN_SPEC))

_DISCARD = {"SKIP", "COMMENT"}


def tokenize(source):
    tokens = []
    line = 1
    pos = 0
    end = len(source)
    match = _MASTER_RE.match
    while pos < end:
        m = match(source, pos)
        kind = m.lastgroup
        lexeme = m.group()
        pos = m.end()
        if kind == "NEWLINE":
            line += 1
        elif kind in _DISCARD:
            continue
        elif kind == "MISMATCH":
            raise LexError(f"Line {line}: unexpected character {lexeme!r}.")
        elif kind == "IDENT":
            tokens.append(Token(KEYWORDS.get(lexeme, "IDENT"), lexeme, line))
        else:
            tokens.append(Token(kind, lexeme, line))
    tokens.append(Token("EOF", "", line))
    return tokens
