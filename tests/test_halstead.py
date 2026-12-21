from ccrisk.halstead import analyze_source, decision_count, default_parameters, tokens


def test_javascript_halstead_counts():
    src = "function add(a, b) {\n  // sum\n  return a + b;\n}"
    lex = analyze_source(src, "JavaScript")
    # operators: function ( , { return + ;   operands: add a b a b
    assert (lex.n1, lex.N1) == (7, 7)
    assert (lex.n2, lex.N2) == (3, 5)
    assert lex.comment_lines == 1
    assert "// sum" not in lex.code
    assert lex.volume > 0


def test_php_comments_variables_and_decisions():
    src = "function f($x) { # note\n if ($x > 1 && $x < 5) { return $x; } return 0; }"
    lex = analyze_source(src, "PHP")
    assert lex.comment_lines == 1
    assert "$x" in lex.code and "# note" not in lex.code
    assert decision_count(lex.code, "PHP") == 2          # if, &&


def test_ternary_is_not_confused_with_other_question_marks():
    assert decision_count("function f(?Foo $a) { return $a ? 1 : 2; }", "PHP") == 1
    assert decision_count("function f($a) { return $a ?: ($a ?? 2); }", "PHP") == 0   # ?: and ?? are not
    # JavaScript: ?. is not a decision; ?? is, as in Lizard
    assert decision_count("const f = (a) => (a?.b ?? c) ? 1 : 2;", "JavaScript") == 2


def test_strings_do_not_count_as_decisions():
    assert decision_count("const s = 'if (a && b)';", "JavaScript") == 0


def test_tokens_reproduce_the_source():
    for src, lang in [("x = /a\\/b/g.test(s) ? `${a}` : 'q'; // c\n", "JavaScript"),
                      ("<p>hi</p><?php if ($a) { ?> <b><?= $a ?></b> <?php } $s = <<<EOT\nx\nEOT;\n", "PHP")]:
        assert "".join(t for _, t in tokens(src, lang, html_first=True)) == src


def test_javascript_regex_literals_are_not_comments():
    lex = analyze_source("function f(u) { return /^\\//.test(u) && u.length > 3; }", "JavaScript")
    assert lex.comment_lines == 0 and lex.decisions == 1                 # the && after the regex
    assert decision_count("function f(u) { return /https?:/.test(u); }", "JavaScript") == 0
    assert decision_count("function f(a, b) { return a / b / 2; }", "JavaScript") == 0


def test_decisions_inside_template_literals_count():
    assert decision_count("function f(a) { return `x ${a ? `y${a && 1}` : 'z'} w`; }", "JavaScript") == 2
    assert decision_count("function f(a) { return `if ${a} or`; }", "JavaScript") == 0


def test_member_names_are_not_decisions():
    js = analyze_source("function f(p) { return p.then(g).catch(h); }", "JavaScript")
    assert (js.decisions, js.lizard_extra) == (0, 0)                  # Lizard ignores JS members too
    php = analyze_source("function f($r) { return $r->match('x') . Str::match('y'); }", "PHP")
    assert (php.decisions, php.lizard_extra) == (0, 2)                # Lizard counts these


def test_php_nullable_types_match_heredoc_and_inline_html():
    lex = analyze_source("function f(?int $a): ?string { return match($a) { 1 => 'a', default => 'b' }; }", "PHP")
    assert (lex.decisions, lex.lizard_extra) == (1, 2)
    heredoc = "function f($a) {\n $s = <<<EOT\n if ($a && $b) { }\n EOT;\n return $s; }"
    assert decision_count(heredoc, "PHP") == 0
    html = "function f($a) { ?> <p>Click here if you want or not</p> <?php if ($a) { return 1; } }"
    assert decision_count(html, "PHP") == 1
    comment = "function f($a) { // note ?> <b>if</b> <?php\n if ($a) { return 1; } }"
    assert analyze_source(comment, "PHP").decisions == 1


def test_default_parameters():
    assert default_parameters("function f(a = 1, {b = 2} = {}) { return a; }") == 3
    assert default_parameters("const g = (x, y = 3) => x + y") == 1
    assert default_parameters("items.forEach(function (x) { total = total + x; });") == 0
    assert default_parameters("for (let i = 0; i < n; i++) {") == 0
