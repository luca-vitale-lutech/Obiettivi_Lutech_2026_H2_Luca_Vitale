from email_qa.css import parse_css, parse_decls, serialize, walk_rules


def test_decl_with_semicolon_inside_data_uri():
    decls = parse_decls("background:url(data:image/png;base64,AAA=) #fff;color:red !important")
    assert [d.prop for d in decls] == ["background", "color"]
    assert decls[0].value.startswith("url(data:image/png;base64,AAA=)")
    assert decls[1].important and decls[1].value == "red"


def test_nested_at_rules_and_one_line_at_rule():
    css = "@import url('a.css'); @media (max-width:600px){ .a{display:block} } /* c */ .b{color:red}"
    rules = parse_css(css)
    assert rules[0].prelude.startswith("@import") and not rules[0].block
    assert rules[1].at_name == "media" and rules[1].children[0].decls[0].prop == "display"
    assert rules[2].prelude == ".b"
    assert [r.prelude for r, _ in walk_rules(rules)][-1] == ".b"


def test_serialize_roundtrip_keeps_declarations():
    out = serialize(parse_css("@font-face{font-family:'X';src:url(a.woff2)} a{color:red}"))
    assert "font-family:'X'" in out and "a{color:red}" in out
