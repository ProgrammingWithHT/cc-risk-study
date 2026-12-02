from ccrisk.halstead import analyze_source, decision_count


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
    assert decision_count("const f = (a) => (a?.b ?? c) ? 1 : 2;", "JavaScript") == 1


def test_strings_do_not_count_as_decisions():
    assert decision_count("const s = 'if (a && b)';", "JavaScript") == 0
