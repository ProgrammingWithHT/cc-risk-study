"""Lexical analysis of JavaScript and PHP source: Halstead counts, comment lines, decision
tokens and a comment-free version of the code (used by the text-based model).

Operators are reserved words plus punctuators; operands are identifiers, variables and
literals. Paired brackets count once (only the opening bracket is counted), a common Halstead
convention.

The tokenizer is regular-expression based with a few context rules that matter in practice:
JavaScript regular-expression literals are recognised from the preceding token (so `/^\\//` is
not read as the start of a comment), the expressions inside template literals (`${...}`) are
tokenized like other code, PHP heredoc and nowdoc strings are read as one string, and inline
HTML after a PHP closing tag (`?>`) is skipped until the next opening tag.

Decision tokens are the ones Lizard counts towards cyclomatic complexity: `if`, `for`, `while`,
`catch`, `case`, `&&`, `||`, the ternary `?` and, in JavaScript, `??` (also inside template
literals); in PHP also `elseif`, `foreach` and `match`. A keyword used as a member or method
name (`promise.catch()`, `$route->match()`) and the `?` of a PHP nullable type (`?int`) are not
decisions. Lizard 1.26.1 nevertheless counts the PHP ones, so they are reported separately in
`Lexical.lizard_extra` and the two counts can be reconciled.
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
  | (?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
  | (?P<number>\b0[xXbBoO][0-9a-fA-F_]+n?\b|\b\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?n?\b|\.\d+(?:[eE][+-]?\d+)?)
  | (?P<word>(?:[^\W\d]|\$)[\w$]*)
  | (?P<op>>>>=|\.\.\.|===|!==|\*\*=|<<=|>>=|>>>|\?\?=|&&=|\|\|=|=>|==|!=|<=|>=|&&|\|\||\?\?|\?\.(?!\d)
          |\+\+|--|\+=|-=|\*=|/=|%=|&=|\|=|\^=|<<|>>|\*\*|[-+*/%=<>!&|^~?:;,.@#(\[{])
  | (?P<close>[)\]}])
  | (?P<space>\s+)
  | (?P<other>.)
""", re.S | re.X)

# A regular-expression literal: no line break inside; a character class may contain `/`.
_JS_REGEX = re.compile(r"/(?![*/])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[A-Za-z]*")
# After these words an expression starts, so `/` opens a regular expression, not a division.
_JS_EXPR_KEYWORDS = {"return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw",
                     "case", "do", "else", "yield", "await"}

_PHP = re.compile(r"""
    (?P<comment>/\*.*?\*/|(?://|\#(?!\[))(?:[^\n?]|\?(?!>))*)
  | (?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
  | (?P<tag><\?php\b|<\?=|\?>)
  | (?P<number>\b0[xXbBoO][0-9a-fA-F_]+\b|\b\d[\d_]*(?:\.\d+)?(?:[eE][+-]?\d+)?\b|\.\d+)
  | (?P<variable>\$[^\W\d]\w*)
  | (?P<word>\\?[^\W\d]\w*(?:\\[^\W\d]\w*)*)
  | (?P<op>\*\*=|\?\?=|<=>|===|!==|\.\.\.|<<=|>>=|\?->|\?:|->|=>|::|==|!=|<>|<=|>=|&&|\|\||\?\?
          |\+\+|--|\+=|-=|\*=|/=|\.=|%=|&=|\|=|\^=|<<|>>|\*\*|[-+*/%=<>!&|^~?:;,.@$\\\#(\[{])
  | (?P<close>[)\]}])
  | (?P<space>\s+)
  | (?P<other>.)
""", re.S | re.X | re.I)

# PHP heredoc (<<<ID, <<<"ID") and nowdoc (<<<'ID'); since PHP 7.3 the closing marker may be indented.
_HEREDOC = re.compile(r"<<<[ \t]*([\"']?)([A-Za-z_]\w*)\1\r?\n(?:.*?\r?\n)??[ \t]*\2(?!\w)", re.S)
_PHP_OPEN = re.compile(r"<\?(?:php\b|=)", re.I)

_LITERAL_WORDS = {"true", "false", "null", "undefined", "this", "NaN", "Infinity", "TRUE", "FALSE", "NULL"}

# Tokens that Lizard 1.26.1 counts towards CC (lizard_languages/typescript.py and php.py).
_DECISION_WORDS = {"JavaScript": {"if", "for", "while", "catch", "case"},
                   "PHP": {"if", "elseif", "for", "foreach", "while", "catch", "match", "case"}}
_DECISION_OPS = {"JavaScript": {"&&", "||", "??", "?", "&&=", "||=", "??="},
                 "PHP": {"&&", "||", "?"}}
_MEMBER_ACCESS = {"JavaScript": {".", "?."}, "PHP": {"->", "?->", "::"}}


@dataclass
class Lexical:
    n1: int
    n2: int
    N1: int
    N2: int
    comment_lines: int
    code: str                 # source with comments removed
    decisions: int = 0        # decision tokens (CC is approximately decisions + 1)
    lizard_extra: int = 0     # tokens Lizard also counts: keyword-named members, PHP nullable `?`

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


# ---------------------------------------------------------------- tokenizer
def _scan_braced(src: str, j: int) -> int:
    """Index just after the `}` that closes a template interpolation whose body starts at j."""
    depth, n = 1, len(src)
    while j < n:
        c = src[j]
        if c in "'\"":
            j += 1
            while j < n and src[j] != c and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
        elif c == "`":
            j = _scan_template(src, j)[0]
            continue
        elif src.startswith("//", j):
            k = src.find("\n", j)
            j = n if k < 0 else k
            continue
        elif src.startswith("/*", j):
            k = src.find("*/", j + 2)
            j = n if k < 0 else k + 2
            continue
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return n


def _scan_template(src: str, i: int) -> tuple[int, list[tuple[int, int]]]:
    """End of the template literal that starts with the backtick at i, and the spans of its
    `${...}` expressions."""
    j, n, spans = i + 1, len(src), []
    while j < n:
        c = src[j]
        if c == "\\":
            j += 2
        elif c == "`":
            return j + 1, spans
        elif src.startswith("${", j):
            end = _scan_braced(src, j + 2)
            spans.append((j + 2, max(j + 2, end - 1)))
            j = end
        else:
            j += 1
    return n, spans


def _regex_allowed(prev: tuple[str, str] | None) -> bool:
    if prev is None:
        return True
    kind, text = prev
    if kind == "op":
        return text not in ("++", "--")
    if kind == "word":
        return text in _JS_EXPR_KEYWORDS
    return False      # after an identifier, number, string, `)`, `]` or `}`: division


def tokens(src: str, language: str, html_first: bool = False):
    """Yield (kind, text) pairs that together reproduce `src` exactly."""
    pattern = _PHP if language == "PHP" else _JS
    i, n, prev = 0, len(src), None
    if language == "PHP" and html_first:
        m = _PHP_OPEN.search(src)
        j = m.start() if m else n
        if j:
            yield "html", src[:j]
        i = j
    while i < n:
        if language == "PHP":
            if src.startswith("<<<", i):
                m = _HEREDOC.match(src, i)
                if m:
                    yield "string", m.group()
                    prev, i = ("string", m.group()), m.end()
                    continue
        else:
            c = src[i]
            if c == "`":
                j, _ = _scan_template(src, i)
                yield "template", src[i:j]
                prev, i = ("template", src[i:j]), j
                continue
            if c == "/" and not src.startswith(("//", "/*"), i) and _regex_allowed(prev):
                m = _JS_REGEX.match(src, i)
                if m:
                    yield "regex", m.group()
                    prev, i = ("regex", m.group()), m.end()
                    continue
        m = pattern.match(src, i)
        kind, text = m.lastgroup, m.group()
        yield kind, text
        i = m.end()
        if language == "PHP" and kind == "tag" and text == "?>":
            m2 = _PHP_OPEN.search(src, i)
            j = m2.start() if m2 else n
            if j > i:
                yield "html", src[i:j]
            i, prev = j, None
            continue
        if kind not in ("space", "comment"):
            prev = (kind, text)


# ---------------------------------------------------------------- counting
class _Counter:
    def __init__(self, language: str):
        self.language = language
        self.keywords = PHP_KEYWORDS if language == "PHP" else JS_KEYWORDS
        self.operators: dict[str, int] = {}
        self.operands: dict[str, int] = {}
        self.decisions = 0
        self.lizard_extra = 0
        self.prev: tuple[str, str] | None = None

    def _add(self, table: dict, key: str) -> None:
        table[key] = table.get(key, 0) + 1

    def feed(self, kind: str, text: str, nxt: str = "") -> None:
        lang = self.language
        if kind in ("space", "close", "tag", "other", "comment"):
            if kind == "close":
                self.prev = (kind, text)
            return
        after_member = self.prev is not None and self.prev[1] in _MEMBER_ACCESS[lang]
        if kind == "word":
            bare = text.lstrip("\\")
            key = bare.lower() if lang == "PHP" else bare
            if key in self.keywords and bare not in _LITERAL_WORDS and not after_member:
                self._add(self.operators, key)
            else:
                self._add(self.operands, bare)
            if key in _DECISION_WORDS[lang]:
                if not after_member:
                    self.decisions += 1
                elif lang == "PHP":
                    self.lizard_extra += 1          # Lizard counts $route->match(), Str::match()
        elif kind in ("string", "number", "variable", "regex", "html"):
            self._add(self.operands, text)
        elif kind == "template":
            self._template(text)
        elif kind == "op":
            self._add(self.operators, text)
            if text in _DECISION_OPS[lang]:
                if lang == "PHP" and text == "?" and re.match(r"[^\W\d]|\\", nxt):
                    self.lizard_extra += 1          # nullable type such as ?int, ?Foo (no space after ?)
                else:
                    self.decisions += 1
        self.prev = (kind, text)

    def _template(self, text: str) -> None:
        _, spans = _scan_template(text, 0)
        static = text
        for a, b in reversed(spans):
            static = static[:a] + static[b:]
        self._add(self.operands, static)
        for a, b in spans:
            saved, self.prev = self.prev, None
            self.feed_all(text[a:b])
            self.prev = saved

    def feed_all(self, src: str) -> None:
        toks = list(tokens(src, self.language))
        for k, (kind, text) in enumerate(toks):
            self.feed(kind, text, toks[k + 1][1] if k + 1 < len(toks) else "")


def analyze_source(source: str, language: str, html_first: bool = False) -> Lexical:
    """Tokenize one function (or, with `html_first` for PHP, a whole file that may start with
    inline HTML) and return Halstead counts, comment lines and decision tokens."""
    counter = _Counter(language)
    comment_lines: set[int] = set()
    kept: list[str] = []
    line = 0
    toks = list(tokens(source, language, html_first))
    for idx, (kind, text) in enumerate(toks):
        nl = text.count("\n")
        if kind == "comment":
            comment_lines.update(range(line, line + nl + 1))
            kept.append("\n" * nl)
            line += nl
            continue
        line += nl
        kept.append(text)
        counter.feed(kind, text, toks[idx + 1][1] if idx + 1 < len(toks) else "")
    return Lexical(n1=len(counter.operators), n2=len(counter.operands), N1=sum(counter.operators.values()),
                   N2=sum(counter.operands.values()), comment_lines=len(comment_lines), code="".join(kept),
                   decisions=counter.decisions, lizard_extra=counter.lizard_extra)


_NOT_PARAMETERS = {"if", "for", "while", "switch", "catch", "with"}


def default_parameters(function_source: str) -> int:
    """Number of default values (`a = 1`, `{b = 2} = {}`) in the parameter list of a JavaScript
    function. Lizard 1.26.1 adds one to CC for each of them; the parameter list is taken to be the
    first parenthesised group that is followed by `{` or `=>`."""
    toks = [t for k, t in tokens(function_source, "JavaScript") if k not in ("space", "comment")]
    for i, t in enumerate(toks):
        if t != "(" or (i and toks[i - 1] in _NOT_PARAMETERS):
            continue
        depth = 0
        for j in range(i, len(toks)):
            if toks[j] == "(":
                depth += 1
            elif toks[j] == ")":
                depth -= 1
                if depth == 0:
                    break
        if depth == 0 and j + 1 < len(toks) and toks[j + 1] in ("{", "=>"):
            return sum(1 for t2 in toks[i + 1:j] if t2 == "=")
    return 0


def decision_count(code: str, language: str) -> int:
    """Number of decision tokens in a piece of code; CC is approximately this plus one."""
    return analyze_source(code, language).decisions
