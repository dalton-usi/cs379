# USILang: Build Your Programming Language (CS 379 Final Project)

USILang is a small interpreted language built across PA 1 to PA 10 and connected into one working interpreter. It reads a saved source file, runs it through **lexer, parser, name check, and evaluation**, and prints the result. Invalid programs are rejected with a clear message that names the stage that caught the problem, plus a nonzero exit status.

My added language feature is **`const` declarations** (see [Language feature: const](#language-feature-const-declarations)).

Everything runs from a plain terminal. No IDE, no third-party packages.

---

## Quick start (clean terminal)

**Requirements:** Python **3.11 or newer**. Only the standard library is used (`requirements.txt` lists nothing to install).

```
git clone <this-repository-url>
cd <repository-folder>
python --version                       # must be 3.11+  (on macOS/Linux you may need: python3)
python run_event.py examples/event.txt
```

**Expected result of the first program:**

```
attendees = 15
```

Run **every** check (PA 1-10, source files, extension tests, negative tests, measurements) and save all the output as evidence:

```
python run_all.py --user YOUR_USI_USERNAME
```

It finishes with `25/25 steps passed ... ALL_FINAL_CHECKS_PASSED` and writes `results/test_output.txt` and `results/measurements.md`. (`--user` feeds your username to the PA 1-5 checks, which ask for it. Leave it off and you will be prompted.)

> **Working folder for every command in this README: the repository root** (the folder that contains this README). All files sit flat in that one folder, so the original PA checks import the current modules, not old weekly copies. Commands also work from another folder if you give the path, e.g. `python path/to/run_event.py path/to/examples/event.txt`.

---

## Repository layout

| File / folder | Stage | What it is |
|---|---|---|
| `usilang.bnf` | PA 1 | Grammar (BNF), **+ `<const_declaration>`** |
| `lexer.py` | PA 2 | Single-regex lexer, `tokenize(source)`, **+ `CONST` keyword** |
| `parser.py` | PA 3 | Recursive-descent parser, `parse(tokens)`, **+ `ConstDeclaration` node** |
| `symtable.py` | PA 4 | `Environment` and `check_program` (duplicate and undeclared names), **+ const enforcement** |
| `scope_resolver.py` | PA 5 | `resolve_name(..., "static" / "dynamic")` |
| `frames.py` | PA 6 | `ActivationRecord`, `CallStack` |
| `parameters.py` | PA 7 | `Cell`, `evaluate`, `assign_through`, `bind_parameters` (value / reference / value-result), `commit_value_result`, `Closure` |
| `dispatcher.py` | PA 8 | `build_vtable`, `USIObject`, `dispatch` |
| `gc_heap.py` | PA 9 | Reference-counting `GCHeap` with cascading decref and interpreter hooks |
| `channels.py` | PA 10 | Bounded, synchronized `Channel` plus the producer/consumer driver |
| `interpreter.py` | final | **The connected pipeline**: `run_source` / `run_file` / `execute`, `ConstCell` |
| `run_event.py` | final | **Command-line entry point** (reads a saved source file) |
| `examples/` | final | Valid and invalid source programs (table below) |
| `validate_bnf.py`, `test_lexer.py` ... `test_channels.py` | PA 1-10 | **Original PA checks, unchanged** |
| `test_gc_integration.py` | PA 9 | Extra checks that the heap is wired into assignment, parameters, fields, and frame pop |
| `test_extended_parser.py` | final | Extension tests (5 positive, 4 negative) |
| `test_negative_cases.py` | final | Negative tests for every required error category |
| `measure.py` | final | Stage timings, heap under load, channel throughput |
| `run_all.py` | final | Runs everything and saves the evidence to `results/` |
| `results/` | final | `test_output.txt` (all commands and outputs), `measurements.md`, `measure_input.txt` |
| `docs/architecture.png` / `.svg` | final | Architecture diagram |

---

## Architecture

![USILang architecture](docs/architecture.png)

**Pipeline** (`interpreter.run_source`), the Week 14 workshop flow:

```
source text --PA 2 tokenize--> tokens --PA 3 parse--> AST
            --PA 4 check_program--> name-checked AST
            --execute (PA 6 frame, PA 7 Cells)--> runtime values --> "name = value"
```

- **Declaration metadata and runtime values are kept separate.** `check_program` builds a *metadata* `Environment` that maps each name to its declaration line and marks consts. `execute` builds a different *runtime* `Environment` that maps each name to a PA 7 `Cell`.
- **A declaration creates a Cell, and an assignment updates the existing Cell.** `let`/`const` call `define(name, Cell(value))`. `x = ...` goes through PA 7's `assign_through`, which mutates the same Cell in place.
- Every run executes inside a PA 6 `ActivationRecord("<main>")` pushed on a `CallStack`.
- `/` is **integer division that truncates toward zero**. Division by zero is a runtime error with a line number.
- **PA 5-10 runtime components** are used through their Python APIs, as the assignment allows (the USILang source grammar has no functions, classes, or threads). They share the PA 4 `Environment` and PA 7 `Cell` types. The heap hooks into frame pop, parameter binding, and field writes. Channels move PA 9 heap handles between threads.

**The extension** changes the grammar and all four pipeline stages (orange in the diagram).

---

## Running source files

```
python run_event.py <source-file>          # prints the variable written by the LAST statement
python run_event.py <source-file> --all    # prints every variable
```

| Command | Expected output | Exit |
|---|---|---|
| `python run_event.py examples/event.txt` | `attendees = 15` | 0 |
| `python run_event.py examples/event_five.txt` (groups = 5) | `attendees = 23` | 0 |
| `python run_event.py examples/const_event.txt` (extension) | `attendees = 15` | 0 |
| `python run_event.py examples/budget.txt` | `net = 215` | 0 |
| `python run_event.py examples/bad_token.txt` | `error [lexer (PA 2)]: Line 3: unexpected character '@'.` | **2** |
| `python run_event.py examples/bad_syntax.txt` | `error [parser (PA 3)]: Line 3: expected RPAREN (')') to close the '(' opened on line 3, found SEMI (';').` | **3** |
| `python run_event.py examples/bad_name.txt` | `error [name check (PA 4)]: Use of undeclared variable 'group' (line 3).` | **4** |
| `python run_event.py examples/zero_divide.txt` | `error [evaluation (PA 7 runtime)]: Line 3: division by zero (12 / 0).` | **5** |
| `python run_event.py examples/const_reassign.txt` | `error [name check (PA 4)]: Cannot assign to constant 'SEATS_PER_TABLE' (line 4; declared const on line 2).` | **4** |
| `python run_event.py examples/const_no_init.txt` | `error [parser (PA 3)]: Line 2: expected '=' after the constant's name (a const must be initialized), found SEMI (';').` | **3** |
| `python run_event.py examples/const_duplicate.txt` | `error [name check (PA 4)]: Duplicate declaration of 'tables' (line 3; originally declared line 2).` | **4** |

**Exit statuses:** `0` success, `1` usage or unreadable file, `2` lexical error, `3` syntax error, `4` name error, `5` runtime error. Errors are printed to **stderr** as `error [<stage>]: <message>`, and a rejected program prints nothing to stdout. In PowerShell, check the status with `echo $LASTEXITCODE`; in bash, `echo $?`.

`examples/event.txt` is exactly the assignment's program:

```
let groups = 3;
let attendees = 2 + groups * 4;
attendees = attendees + 1;
```

The four `bad_*.txt` / `zero_divide.txt` files are my versions of the workshop's starting examples. I wrote them from the assignment's descriptions: one invalid token, one malformed program, one undeclared name, and one division by zero.

---

## Original PA checks

Run from the repository root. Each one prints its own success marker. PA 1-5 ask for your USI username and then print a Success Token.

| PA | Command | Success marker |
|---|---|---|
| 1 Grammar | `python validate_bnf.py usilang.bnf` | `ALL CHECKS PASSED -- PA01` |
| 2 Lexer | `python test_lexer.py` | `ALL CHECKS PASSED -- PA02` |
| 3 Parser | `python test_parser.py` | `ALL CHECKS PASSED -- PA03` |
| 4 Names | `python test_symtable.py` | `ALL CHECKS PASSED -- PA04` |
| 5 Scope | `python test_scope_resolver.py` | `ALL CHECKS PASSED -- PA05` |
| 6 Frames | `python test_frames.py` | `ACTIVATION_RECORD_VERIFIED` |
| 7 Parameters and closures | `python test_parameters.py` | `PARAMETER_BINDING_VERIFIED` |
| 8 Dispatch | `python test_dispatcher.py` | `VTABLE_DISPATCH_VERIFIED` |
| 9 Heap | `python test_gc.py` | `GC_HEAP_VERIFIED` |
| 10 Channels | `python test_channels.py` | `CHANNEL_SYNC_VERIFIED` |
| 9 (extra) | `python test_gc_integration.py` | `GC_INTEGRATION_VERIFIED` |

The test files are the instructors' originals with **unchanged assertions**. They run against the current, extended modules (with `const` added), which shows the extension did not break any earlier stage. The folder layout is flat, so no import paths were changed.

---

## Language feature: `const` declarations

**Syntax**

```
const NAME = <expr>;
```

**What it does.** It declares a name exactly like `let`, but the name can never be assigned again. Any later `NAME = ...;` is rejected *before the program runs* by the name checker, with the line of the assignment and the line where the const was declared. A const must be initialized (`const k;` is a syntax error). `const` is a reserved word, so it can't be used as a variable name. A const can't redeclare an existing name in the same scope (the normal duplicate-declaration rule).

**Grammar change** (`usilang.bnf`):

```
<statement>         ::= <declaration> | <assignment> | <const_declaration>
<const_declaration> ::= "const" IDENT "=" <expr> ";"
```

**Files changed and what changed in each stage**

| File | Stage | Change |
|---|---|---|
| `usilang.bnf` | grammar | new `<const_declaration>` rule and `<statement>` alternative |
| `lexer.py` | PA 2 | `"const"` added to the reserved-word table, so it becomes a `CONST` token |
| `parser.py` | PA 3 | new `ConstDeclaration(name, expr, line)` AST node, `parse_const_declaration`, and `CONST` lookahead in `parse_statement` |
| `symtable.py` | PA 4 | `Environment.define_const`, `is_const`, and `declaring_scope`; `check_program` rejects assignment to a const |
| `interpreter.py` | evaluation | a const is stored in a `ConstCell` that refuses writes (a runtime backstop) |
| `test_extended_parser.py`, `test_negative_cases.py`, `examples/const_*.txt` | tests | positive and negative tests plus example programs |

**Example** (`examples/const_event.txt`):

```
const SEATS_PER_TABLE = 4;
const HOSTS = 2;
let tables = 3;
let attendees = HOSTS + tables * SEATS_PER_TABLE;
attendees = attendees + 1;
```

`python run_event.py examples/const_event.txt` gives **`attendees = 15`**. Adding `SEATS_PER_TABLE = 6;` makes it fail at the name check with exit status 4 (`examples/const_reassign.txt`).

**Extension tests:** `python test_extended_parser.py` (also runs under `pytest`) gives `9/9 passed (5 positive, 4 negative)` and `EXTENDED_PARSER_VERIFIED`.

- *Positive (5):* each one checks the exact AST, then runs the program through name checking and evaluation and checks the value. The cases are `const k = 7;` (7, stored in a `ConstCell`), `const k = 2 + 3 * 4;` (precedence, 14), const used by let and assignment (15), unary minus with parentheses and truncating division (3), and the saved `examples/const_event.txt` file (15).
- *Negative (4):* `const k;` (missing initializer), `const = 5;` (missing name), `const k = 5` (missing `;`), and `let const = 1;` (reserved word as a name). Each test **fails if the parser accepts the program**.

*Note on the PA 1 grammar checker:* `validate_bnf.py` has its own tiny tokenizer that only reserves `let`, so it reads `const = 2;` as an ordinary assignment to a variable named `const`. The real lexer reserves `const`, so the real parser rejects it, which is what `test_extended_parser.py` tests. The grammar still passes all 28 `validate_bnf.py` checks.

---

## Negative tests

`python test_negative_cases.py` (also runs under `pytest`) ends with `20/20 passed` and `NEGATIVE_CASES_VERIFIED`. Every case checks the **error class**, the **stage** (via `interpreter.stage_of`), and the **diagnostic text**. Each one fails if the program is accepted or rejected by the wrong stage.

| Category | Input | Expected error | Rejecting stage |
|---|---|---|---|
| Invalid token | `let x = 5 @ 2;` | `LexError: Line 1: unexpected character '@'.` | lexer (PA 2) |
| Invalid token | `let x = 1;` / `let $y = 2;` | `LexError: Line 2: unexpected character '$'.` | lexer (PA 2) |
| Malformed grammar | `let x = (2 + 3;` | `ParseError: ... expected RPAREN ...` | parser (PA 3) |
| Malformed grammar | `let x 5;` | `ParseError: ... expected '=' ...` | parser (PA 3) |
| Malformed grammar | `let x = 1 + ;` | `ParseError: ... expected an expression ...` | parser (PA 3) |
| Undeclared name | `let y = x + 1;` | `SemanticError: Use of undeclared variable 'x' (line 1).` | name check (PA 4) |
| Undeclared name | `let a = 1;` / `b = a;` | `SemanticError: ... 'b' (line 2).` | name check (PA 4) |
| Duplicate declaration | `let x = 1;` / `let x = 2;` | `SemanticError: Duplicate declaration of 'x' (line 2; originally declared line 1).` | name check (PA 4) |
| Division by zero | `let z = 0;` / `let q = 4 / z;` | `USILangRuntimeError: Line 2: division by zero (4 / 0).` | evaluation |
| Wrong-arity call | `Closure(add(a, b)).call([1])`, `.call([1,2,3])` | `ArityError: add() expects 2 argument(s), got 1` | PA 7 runtime API |
| Wrong-arity call | `bind_parameters` with 2 params, 1 arg | `ArityError: f() expects 2 argument(s), got 1` | PA 7 runtime API |
| Undefined method | `dispatch(rex, "fly", ...)` on a Dog | `MethodNotFoundError: Undefined method 'fly' on class 'Dog' ...` | PA 8 runtime API |
| **Extension** | `const k;` | `ParseError: ... a const must be initialized ...` | parser (PA 3) |
| **Extension** | `const = 3;` | `ParseError: ... an identifier after 'const' ...` | parser (PA 3) |
| **Extension** | `const k = 1;` / `k = 2;` | `SemanticError: Cannot assign to constant 'k' (line 2; declared const on line 1).` | name check (PA 4) |
| **Extension** | `let k = 1;` / `const k = 2;` | `SemanticError: Duplicate declaration of 'k' ...` | name check (PA 4) |
| **Extension** | `let a = K + 1;` / `const K = 2;` | `SemanticError: Use of undeclared variable 'K' ...` | name check (PA 4) |
| **Extension** (backstop) | `execute()` of `const k = 1; k = 2;` without the name check | `USILangRuntimeError: cannot assign to constant 'k'` | evaluation |
| CLI | the 7 invalid `examples/*.txt` files | exit statuses 2 / 3 / 4 / 5 as in the table above, `error [stage]` on stderr, nothing on stdout | `run_event.py` |
| CLI control | `event.txt`, `event_five.txt` | `attendees = 15`, `attendees = 23`, exit 0 | `run_event.py` |

Wrong-arity calls and undefined methods have no USILang source syntax (the grammar has no functions or classes), so they are tested through the PA 7 and PA 8 Python APIs, as the assignment allows.

---

## Measurements

```
python measure.py            # full workloads (a few seconds); writes results/measurements.md
python measure.py --quick    # smaller workloads
```

**The complete measurement report, with the exact numbers from the final version, is in [`results/measurements.md`](results/measurements.md)** (regenerated on every run, together with the Python version and the command). What is measured:

1. **Separate stage timings.** `time.perf_counter` times lex, parse, name check, and evaluation separately on a generated **4,006-line, 80,027-token** program (`results/measure_input.txt`) that uses const, let, assignment, all four operators, unary minus, and parentheses. Each stage runs 9 times and the median and minimum are reported in **ms**. A `cProfile` table lists the functions with the most internal time.
2. **PA 9 heap under load.** 2,000 ten-node chains of `USIObject`s plus 500 deliberate 2-node cycles (21,000 objects). **Peak `live_count()` = 21,000. After releasing every root reference, `live_count()` = 1,000.** Every chain is reclaimed by one cascading `decref`. The 1,000 objects that remain are exactly the 500 cycles (2 x 500): each node keeps a refcount of 1 from its partner's field, so pure reference counting can never free them (PA 9 Part A Q2). That is a documented limitation, not a bug. A tracing collector would reclaim them.
3. **PA 10 channel throughput.** 20,000 messages for capacity 1 / 16 / 256 with 1 and 4 consumers: elapsed seconds and messages per second. `live_count()` is 0 after every run, so no handle leaks across threads.

**Reference run** (CPython 3.13, Linux x86-64; times will differ on your machine, so the numbers in `results/measurements.md` are the ones to cite):

| Stage | Median (ms) | Share |
|---|---:|---:|
| lexer | ~51-61 | ~52-59% |
| parser | ~29-32 | ~28-34% |
| name check | ~5 | ~5% |
| evaluation | ~7 | ~7% |

| Channel capacity | Throughput (msg/s, 1 consumer) |
|---:|---:|
| 1 | ~17,000-18,000 |
| 16 | ~125,000-157,000 |
| 256 | ~350,000-390,000 |

**Largest bottleneck.** The largest measured bottleneck in the language pipeline is the **lexer**, at about half of the total time. Its Python loop runs once per regular-expression match: 138,049 matches for 80,027 tokens, because every whitespace run and newline is its own match. Each iteration does interpreted work: `m.lastgroup`, `m.group()`, a kind branch, a keyword lookup, and a `Token` dataclass allocation. The compiled regex itself is a minority of that time (see the cProfile table), so the cost is per-token Python overhead and object creation, not the matching algorithm. The parser is second (several recursive calls per operand: expr, term, factor). Name checking and evaluation are cheap single tree walks. All four stages are linear, so a fix would be constant-factor work, such as using `re.finditer`, which would drop whitespace in fewer Python steps. Outside the pipeline, the most expensive operation *per item* is a channel hand-off at capacity 1, about 55-60 microseconds per message. Almost every `put`/`get` blocks and needs a condition-variable wake-up and a thread switch, while capacity 256 brings it under 3 microseconds. Extra consumers don't help because CPython's GIL runs one thread's Python code at a time. `measure.py` writes this paragraph with the actual numbers from each run.

---

## Test results

`python run_all.py --user YOUR_USI_USERNAME` gives the following on the final version (the full commands and outputs are in [`results/test_output.txt`](results/test_output.txt)):

```
1. Original PA checks
   [PASS] PA 1 Grammar                   python validate_bnf.py usilang.bnf
   [PASS] PA 2 Lexer                     python test_lexer.py
   [PASS] PA 3 Parser                    python test_parser.py
   [PASS] PA 4 Names                     python test_symtable.py
   [PASS] PA 5 Scope                     python test_scope_resolver.py
   [PASS] PA 6 Frames                    python test_frames.py
   [PASS] PA 7 Parameters and closures   python test_parameters.py
   [PASS] PA 8 Dispatch                  python test_dispatcher.py
   [PASS] PA 9 Heap                      python test_gc.py
   [PASS] PA 10 Channels                 python test_channels.py
   [PASS] PA 9 interpreter hooks         python test_gc_integration.py

2. Source files through the CLI
   [PASS] examples/event.txt           exit 0  attendees = 15
   [PASS] examples/event_five.txt      exit 0  attendees = 23
   [PASS] examples/const_event.txt     exit 0  attendees = 15
   [PASS] examples/budget.txt          exit 0  net = 215
   [PASS] examples/bad_token.txt       exit 2  error [lexer (PA 2)]: Line 3: unexpected character '@'.
   [PASS] examples/bad_syntax.txt      exit 3  error [parser (PA 3)]: Line 3: expected RPAREN (')') to close the '(' opened on line 3, found SEMI (';').
   [PASS] examples/bad_name.txt        exit 4  error [name check (PA 4)]: Use of undeclared variable 'group' (line 3).
   [PASS] examples/zero_divide.txt     exit 5  error [evaluation (PA 7 runtime)]: Line 3: division by zero (12 / 0).
   [PASS] examples/const_reassign.txt  exit 4  error [name check (PA 4)]: Cannot assign to constant 'SEATS_PER_TABLE' (line 4; declared const on line 2).
   [PASS] examples/const_no_init.txt   exit 3  error [parser (PA 3)]: Line 2: expected '=' after the constant's name (a const must be initialized), found SEMI (';').
   [PASS] examples/const_duplicate.txt exit 4  error [name check (PA 4)]: Duplicate declaration of 'tables' (line 3; originally declared line 2).

3. Extension, negative, and measurement scripts
   [PASS] Extension tests                python test_extended_parser.py
   [PASS] Negative tests                 python test_negative_cases.py
   [PASS] Measurements                   python measure.py

25/25 steps passed. Full output saved to results/test_output.txt
ALL_FINAL_CHECKS_PASSED
```

Optional: `python -m pytest test_extended_parser.py test_negative_cases.py` (if pytest is installed) gives 16 passed.

---

## Known limitations

- The source grammar has statements and integer expressions only. Functions, classes, heap objects, and threads (PA 5-10) are used through their Python APIs, as the assignment allows.
- PA 9 reference counting does not collect cycles. This is measured and explained above.
- `/` truncates toward zero (integer arithmetic). There are no floating-point values.

---

## AI usage note

This project was developed with **Claude (Anthropic, Claude Opus model), used through the claude.ai app**. I gave it the PA 1-10 handouts, the starter repositories, and this final-project PDF. My prompts, summarized:

1. *"Here are all the assignment guidelines ... I first want the first project done."* (PA 1 grammar and theory)
2. *"Here are the other 9 out of 10. Finish these or start them. Look to the assignment documents and PDFs to know what to do and what needs to be submitted."* (PA 2-10)
3. *"I have run into an issue starting at PA5 ... can you give me updated, ready-to-use folders with all of the correct and updated files."* (import and environment fixes)
4. *"With all of the assignments I want you to now build the final project. The PDF has all of the needs for a perfect submission ... make sure the project is not capped at 50 percent."* (this project)

Claude wrote the module implementations, the `const` extension, `interpreter.py`, `run_event.py`, the tests, `measure.py`, `run_all.py`, the architecture diagram, and this README. I ran the commands in this README myself in a clean folder and reviewed the results before submitting.

**External code and resources:** the starter code, test scripts, and `validate_bnf.py` were provided by the CS 379 instructor. Only the Python standard library documentation (`re`, `threading`, `cProfile`, `time.perf_counter`) was used. No other external code was copied.
