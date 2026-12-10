# USILang command-line runner.
#
#   python run_event.py examples/event.txt          -> attendees = 15
#   python run_event.py examples/event.txt --all    -> every variable, in declaration order
#
# Reads the saved source file, runs it through lexer -> parser -> name check
# -> evaluation, and prints `name = value` for the variable the LAST
# statement wrote.
#
# Exit status: 0 success; 1 usage / file problem; 2 lexical error;
# 3 syntax error; 4 name error; 5 runtime error. Errors go to stderr as
#   error [<stage>]: <message>

import sys

from interpreter import EXIT_CODES, run_file, stage_of


def exit_code_of(err):
    for cls, code in EXIT_CODES.items():
        if isinstance(err, cls):
            return code
    return 1

USAGE = "usage: python run_event.py <source-file> [--all]"


def main(argv):
    args = [a for a in argv if a != "--all"]
    show_all = "--all" in argv
    if len(args) != 1:
        print(USAGE, file=sys.stderr)
        return 1
    path = args[0]
    try:
        result = run_file(path)
    except FileNotFoundError:
        print(f"error [file]: cannot open source file '{path}'", file=sys.stderr)
        return 1
    except UnicodeDecodeError:
        print(f"error [file]: '{path}' is not UTF-8 text", file=sys.stderr)
        return 1
    except tuple(EXIT_CODES) as err:
        print(f"error [{stage_of(err)}]: {err}", file=sys.stderr)
        return exit_code_of(err)

    if result.last_name is None:
        print("(empty program: nothing to print)")
        return 0
    if show_all:
        for name, value in result.values().items():
            print(f"{name} = {value}")
    else:
        print(f"{result.last_name} = {result.value(result.last_name)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
