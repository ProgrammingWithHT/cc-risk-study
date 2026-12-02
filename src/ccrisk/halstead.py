"""Lexical analysis of JavaScript and PHP source: Halstead counts, comment lines and a
comment-free version of the code (used by the text-based model).

Operators are reserved words plus punctuators; operands are identifiers, variables and
literals. Paired brackets count once (only the opening bracket is counted), a common Halstead
convention. The tokenizer is regular-expression based, so JavaScript regex literals and PHP
heredocs are approximated; this is documented as a limitation.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

JS_KEYWORDS = {
    "break", "case", "catch", "class", "const", "continue", "debugger", "default", "delete", "do",
    "else", "export", "extends", "finally", "for", "function", "if", "import", "in", "instanceof",
    "new", "return", "super", "switch", "throw", "try", "typeof", "var", "void", "while", "with",
    "yield", "let", "static", "await", "async", "of", "get", "set",
}
PHP_KEYWORDS = {
    "abstract", "and", "array", "as", "break", "callable", "case", "catch", "class", "clone",
    "const", "continue", "declare", "default", "do", "echo", "else", "elseif", "empty",
    "enddeclare", "endfor", "endforeach", "endif", "endswitch", "endwhile", "enum", "extends",
    "final", "finally", "fn", "for", "foreach", "function", "global", "goto", "if", "implements",
    "include", "include_once", "instanceof", "insteadof", "interface", "isset", "list", "match",
    "namespace", "new", "or", "print", "private", "protected", "public", "readonly", "require",
    "require_once", "return", "static", "switch", "throw", "trait", "try", "unset", "use", "var",
    "while", "xor", "yield",
}

_JS = re.compile(r"""
    (?P<comment>/\*.*?\*/|//[^\n]*)
  | (?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)
  | (?P<number>\b0[xXbBoO][0-9a-fA-F_]+n?\b|\b\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?n?\b|\.\d+(?:[eE][+-]?\d+)?)
  | (?P<word>[A-Za-z_$][\w$]*)
  | (?P<op>>>>=|\.\.\.|===|!==|\*\*=|<<=|>>=|>>>|\?\?=|&&=|\|\|=|=>|==|!=|<=|>=|&&|\|\||\?\?|\?\.
          |\+\+|--|\+=|-=|\*=|/=|%=|&=|\|=|\^=|<<|>>|\*\*|[-+*/%=<>!&|^~?:;,.@#(\[{])
  | (?P<close>[)\]}])
  | (?P<space>\s+)
  | (?P<other>.)
""", re.S | re.X)

_PHP = re.compile(r"""
    (?P<comment>/\*.*?\*/|//[^\n]*|\#(?!\[)[^\n]*)
  | (?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
  | (?P<tag><\?php|<\?=|\?>)
  | (?P<number>\b0[xXbBoO][0-9a-fA-F_]+\b|\b\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?\b|\.\d+)
  | (?P<variable>\$[A-Za-z_]\w*)
  | (?P<word>\\?[A-Za-z_][\w]*(?:\\[A-Za-z_]\w*)*)
  | (?P<op>\*\*=|\?\?=|<=>|===|!==|\.\.\.|<<=|>>=|\?->|->|=>|::|==|!=|<>|<=|>=|&&|\|\||\?\?
          |\+\+|--|\+=|-=|\*=|/=|\.=|%=|&=|\|=|\^=|<<|>>|\*\*|[-+*/%=<>!&|^~?:;,.@$\\\#(\[{])
  | (?P<close>[)\]}])
  | (?P<space>\s+)
  | (?P<other>.)
""", re.S | re.X)

_LITERAL_WORDS = {"true", "false", "null", "undefined", "this", "NaN", "Infinity", "TRUE", "FALSE", "NULL"}


@dataclass
class Lexical:
    n1: int
    n2: int
    N1: int
    N2: int
    comment_lines: int
    code: str  # source with comments removed

    @property
    def vocabulary(self) -> int:
        return self.n1 + self.n2

    @property
    def length(self) -> int:
        return self.N1 + self.N2

    @property
    def volume(self) -> float:
        return self.length * math.log2(self.vocabulary) if self.vocabulary > 1 else 0.0

    @property
    def difficulty(self) -> float:
        return (self.n1 / 2) * (self.N2 / self.n2) if self.n2 else 0.0

    @property
    def effort(self) -> float:
        return self.difficulty * self.volume


def analyze_source(source: str, language: str) -> Lexical:
    """Tokenize one function (or file) and return Halstead counts and comment information."""
    pattern = _PHP if language == "PHP" else _JS
    keywords = PHP_KEYWORDS if language == "PHP" else JS_KEYWORDS
    operators: dict[str, int] = {}
    operands: dict[str, int] = {}
    comment_lines: set[int] = set()
    kept: list[str] = []
    line = 0
    for m in pattern.finditer(source):
        kind, text = m.lastgroup, m.group()
        if kind == "comment":
            comment_lines.update(range(line, line + text.count("\n") + 1))
            kept.append("\n" * text.count("\n"))
            line += text.count("\n")
            continue
        line += text.count("\n")
        kept.append(text)
        if kind in ("space", "close", "tag", "other"):
            continue
        if kind == "word":
            bare = text.lstrip("\\")
            key = bare.lower() if language == "PHP" else bare
            if key in keywords and bare not in _LITERAL_WORDS:
                operators[key] = operators.get(key, 0) + 1
            else:
                operands[bare] = operands.get(bare, 0) + 1
        elif kind in ("string", "number", "variable"):
            operands[text] = operands.get(text, 0) + 1
        elif kind == "op":
            operators[text] = operators.get(text, 0) + 1
    return Lexical(n1=len(operators), n2=len(operands), N1=sum(operators.values()),
                   N2=sum(operands.values()), comment_lines=len(comment_lines), code="".join(kept))


# Decision points counted by McCabe-style tools (used only for the rule-based reference).
_DECISIONS = {
    "JavaScript": re.compile(r"\b(?:if|for|while|case|catch)\b|&&|\|\||(?<!\?)\?(?![.?])"),
    # In PHP a ternary `?` is followed by a space or `:`; `?Type` is a nullable type hint.
    "PHP": re.compile(r"\b(?:if|elseif|for|foreach|while|case|catch)\b|&&|\|\||\band\b|\bor\b|(?<!\?)\?(?=\s|:)"),
}


def decision_count(code_without_comments: str, language: str) -> int:
    """Number of decision tokens in comment-free code; CC is approximately this plus one."""
    stripped = re.sub(r"\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`", "\"\"", code_without_comments)
    return len(_DECISIONS[language].findall(stripped))
