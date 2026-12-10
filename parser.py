# PA 3: The USILang Parser (final-project version: adds const declarations).
#
# A recursive-descent parser whose functions mirror usilang.bnf one-to-one:
#
#   <program>     ::= <statement> <program> | epsilon        -> parse_program
#   <statement>   ::= <declaration> | <assignment> | <const_declaration>  -> parse_statement
#   <declaration> ::= "let" IDENT "=" <expr> ";"              -> parse_declaration
#   <const_declaration> ::= "const" IDENT "=" <expr> ";"      -> parse_const_declaration  (extension)
#   <assignment>  ::= IDENT "=" <expr> ";"                    -> parse_assignment
#   <expr>        ::= <term> { ("+" | "-") <term> }           -> parse_expr
#   <term>        ::= <factor> { ("*" | "/") <factor> }       -> parse_term
#   <factor>      ::= NUMBER | IDENT | "-" <factor> | "(" <expr> ")"  -> parse_factor
#
# The BNF's right-recursive <expr_tail>/<term_tail> helpers become while
# loops here. Each loop iteration folds the new operand into the tree
# built so far (left = BinOp(op, left, right)), which is what makes
# 1 - 2 - 3 come out as ((1 - 2) - 3).
#
# Unary minus is represented as BinOp("neg", operand, None, line). That is
# the shape PA 7's provided evaluate() already understands.

from dataclasses import dataclass, field

from lexer import Token, tokenize


@dataclass
class Program:
    statements: list


@dataclass
class Declaration:
    name: str
    expr: object
    line: int


@dataclass
class ConstDeclaration:
    # Extension: `const NAME = expr;` declares a name that can never be reassigned.
    name: str
    expr: object
    line: int


@dataclass
class Assignment:
    name: str
    expr: object
    line: int


@dataclass
class BinOp:
    op: str
    left: object
    right: object
    line: int


@dataclass
class Number:
    value: int
    line: int


@dataclass
class Variable:
    name: str
    line: int


class ParseError(Exception):
    pass


def _describe(tok):
    return "end of input" if tok.type == "EOF" else f"{tok.type} ({tok.lexeme!r})"


class _ParserState:
    # A small cursor over the token list with one token of lookahead.

    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        tok = self.tokens[self.pos]
        if tok.type != "EOF":
            self.pos += 1
        return tok

    def expect(self, type_, what=None):
        tok = self.peek()
        if tok.type != type_:
            wanted = what or type_
            raise ParseError(f"Line {tok.line}: expected {wanted}, found {_describe(tok)}.")
        return self.advance()


def parse_factor(state):
    tok = state.peek()
    if tok.type == "NUMBER":
        state.advance()
        return Number(int(tok.lexeme), tok.line)
    if tok.type == "IDENT":
        state.advance()
        return Variable(tok.lexeme, tok.line)
    if tok.type == "MINUS":
        state.advance()
        operand = parse_factor(state)
        return BinOp("neg", operand, None, tok.line)
    if tok.type == "LPAREN":
        state.advance()
        inner = parse_expr(state)
        state.expect("RPAREN", "RPAREN (')') to close the '(' opened on line " + str(tok.line))
        return inner
    raise ParseError(
        f"Line {tok.line}: expected an expression (NUMBER, IDENT, '-', or '('), found {_describe(tok)}."
    )


def parse_term(state):
    left = parse_factor(state)
    while state.peek().type in ("STAR", "SLASH"):
        op_tok = state.advance()
        right = parse_factor(state)
        left = BinOp(op_tok.lexeme, left, right, op_tok.line)
    return left


def parse_expr(state):
    left = parse_term(state)
    while state.peek().type in ("PLUS", "MINUS"):
        op_tok = state.advance()
        right = parse_term(state)
        left = BinOp(op_tok.lexeme, left, right, op_tok.line)
    return left


def parse_declaration(state):
    let_tok = state.expect("LET")
    name_tok = state.expect("IDENT", "an identifier after 'let'")
    state.expect("ASSIGN", "'=' after the declared name")
    expr = parse_expr(state)
    state.expect("SEMI", "';' to end the declaration")
    return Declaration(name_tok.lexeme, expr, let_tok.line)


def parse_const_declaration(state):
    const_tok = state.expect("CONST")
    name_tok = state.expect("IDENT", "an identifier after 'const'")
    state.expect("ASSIGN", "'=' after the constant's name (a const must be initialized)")
    expr = parse_expr(state)
    state.expect("SEMI", "';' to end the const declaration")
    return ConstDeclaration(name_tok.lexeme, expr, const_tok.line)


def parse_assignment(state):
    name_tok = state.expect("IDENT")
    state.expect("ASSIGN", "'=' after the assigned name")
    expr = parse_expr(state)
    state.expect("SEMI", "';' to end the assignment")
    return Assignment(name_tok.lexeme, expr, name_tok.line)


def parse_statement(state):
    # One token of lookahead: LET starts a declaration, CONST a constant
    # declaration, IDENT an assignment.
    tok = state.peek()
    if tok.type == "LET":
        return parse_declaration(state)
    if tok.type == "CONST":
        return parse_const_declaration(state)
    if tok.type == "IDENT":
        return parse_assignment(state)
    raise ParseError(f"Line {tok.line}: expected a statement (LET, CONST, or IDENT), found {_describe(tok)}.")


def parse_program(state):
    statements = []
    while state.peek().type != "EOF":
        statements.append(parse_statement(state))
    return Program(statements)


def parse(tokens):
    state = _ParserState(tokens)
    return parse_program(state)
