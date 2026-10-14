"""Minimal IEC 61131-3 Structured Text subset: tokenizer + recursive-descent
parser producing a small AST the interpreter (runtime.py) executes.

Supported:
    assignments, arithmetic (+ - * / MOD), comparisons (= <> < <= > >=),
    logic (AND OR XOR NOT), IF/ELSIF/ELSE, boolean/numeric literals,
    variables (case-insensitive), comments (* ... *) and // ...
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


class STSyntaxError(Exception):
    pass


TOKEN_RE = re.compile(r"""
    (?P<comment>\(\*.*?\*\)|//[^\n]*)
  | (?P<num>\d+\.\d+|\d+)
  | (?P<ident>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op><>|<=|>=|:=|[-+*/()<>=;])
  | (?P<ws>\s+)
""", re.VERBOSE | re.DOTALL)

KEYWORDS = {"IF", "THEN", "ELSIF", "ELSE", "END_IF", "AND", "OR", "XOR",
            "NOT", "MOD", "TRUE", "FALSE"}


def tokenize(src: str) -> list[tuple[str, str]]:
    tokens, pos = [], 0
    while pos < len(src):
        m = TOKEN_RE.match(src, pos)
        if not m:
            raise STSyntaxError(f"illegal character at {pos}: {src[pos:pos+10]!r}")
        pos = m.end()
        if m.lastgroup in ("ws", "comment"):
            continue
        tokens.append((m.lastgroup, m.group()))
    return tokens


@dataclass
class Node:
    kind: str
    value: object = None
    children: list = field(default_factory=list)


class Parser:
    """Pratt-style expression parser with statement-level constructs."""

    def __init__(self, tokens: list[tuple[str, str]]):
        self.toks = tokens
        self.i = 0

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def next(self):
        tok = self.peek()
        self.i += 1
        return tok

    def expect(self, val: str):
        tok = self.next()
        if tok[1].upper() != val.upper():
            raise STSyntaxError(f"expected {val!r}, got {tok[1]!r}")
        return tok

    def parse_program(self) -> list[Node]:
        stmts = []
        while self.peek()[0] is not None:
            stmts.append(self.parse_statement())
        return stmts

    def parse_statement(self) -> Node:
        tok = self.peek()
        if tok[0] == "ident" and tok[1].upper() == "IF":
            return self.parse_if()
        if tok[0] != "ident":
            raise STSyntaxError(f"unexpected token {tok[1]!r}")
        name = self.next()[1]
        op = self.next()
        if op[1] != ":=":
            raise STSyntaxError(f"expected ':=', got {op[1]!r}")
        node = Node("assign", value=name,
                    children=[self.parse_expr()])
        if self.peek()[1] == ";":
            self.next()
        return node

    def parse_if(self) -> Node:
        self.expect("IF")
        cond = self.parse_expr()
        self.expect("THEN")
        then_body: list[Node] = []
        while not self._at_block_end():
            then_body.append(self.parse_statement())
        branches = [(cond, then_body)]
        while self.peek()[1] and self.peek()[1].upper() == "ELSIF":
            self.next()
            c = self.parse_expr()
            self.expect("THEN")
            body = []
            while not self._at_block_end():
                body.append(self.parse_statement())
            branches.append((c, body))
        else_body = []
        if self.peek()[1] and self.peek()[1].upper() == "ELSE":
            self.next()
            while not self._at_block_end():
                else_body.append(self.parse_statement())
        self.expect("END_IF")
        if self.peek()[1] == ";":
            self.next()
        return Node("if", children=[Node("branches", children=
                                         [Node("branch", children=[c, *b])
                                          for c, b in branches]),
                                    Node("else", children=else_body)])

    def _at_block_end(self) -> bool:
        v = self.peek()[1]
        return v is None or v.upper() in ("ELSIF", "ELSE", "END_IF")

    # ---- expressions (precedence climbing) ----
    def parse_expr(self):
        return self.parse_or()

    def parse_or(self):
        left = self.parse_xor()
        while self.peek()[1] and self.peek()[1].upper() in ("OR", "XOR"):
            op = self.next()[1].upper()
            left = Node("logic", value=op, children=[left, self.parse_xor()])
        return left

    def parse_xor(self):
        left = self.parse_and()
        while self.peek()[1] and self.peek()[1].upper() == "XOR":
            self.next()
            left = Node("logic", value="XOR", children=[left, self.parse_and()])
        return left

    def parse_and(self):
        left = self.parse_cmp()
        while self.peek()[1] and self.peek()[1].upper() == "AND":
            self.next()
            left = Node("logic", value="AND", children=[left, self.parse_cmp()])
        return left

    def parse_cmp(self):
        left = self.parse_add()
        while self.peek()[1] in ("<", "<=", ">", ">=", "=", "<>"):
            op = self.next()[1]
            left = Node("cmp", value=op, children=[left, self.parse_add()])
        return left

    def parse_add(self):
        left = self.parse_mul()
        while self.peek()[1] in ("+", "-"):
            op = self.next()[1]
            left = Node("arith", value=op, children=[left, self.parse_mul()])
        return left

    def parse_mul(self):
        left = self.parse_unary()
        while self.peek()[1] in ("*", "/") or \
                (self.peek()[1] and self.peek()[1].upper() == "MOD"):
            op = self.next()[1].upper()
            left = Node("arith", value=op, children=[left, self.parse_unary()])
        return left

    def parse_unary(self):
        if self.peek()[1] == "-":
            self.next()
            return Node("neg", children=[self.parse_unary()])
        if self.peek()[1] and self.peek()[1].upper() == "NOT":
            self.next()
            return Node("not", children=[self.parse_unary()])
        return self.parse_primary()

    def parse_primary(self):
        tok = self.next()
        if tok[0] == "num":
            return Node("const", value=float(tok[1])
                        if "." in tok[1] else int(tok[1]))
        if tok[0] == "ident":
            up = tok[1].upper()
            if up == "TRUE":
                return Node("const", value=True)
            if up == "FALSE":
                return Node("const", value=False)
            return Node("var", value=tok[1])
        if tok[1] == "(":
            expr = self.parse_expr()
            self.expect(")")
            return expr
        raise STSyntaxError(f"unexpected token {tok[1]!r}")


def parse_st(src: str) -> list[Node]:
    return Parser(tokenize(src)).parse_program()
