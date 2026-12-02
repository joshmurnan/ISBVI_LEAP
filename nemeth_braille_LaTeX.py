#!/usr/bin/env python3
"""
nemeth_to_latex.py - convert Nemeth Braille (Unicode braille patterns) to LaTeX.

Usage:
    python nemeth_to_latex.py "⠹⠁⠌⠃⠼"           # -> $\\frac{a}{b}$
    python nemeth_to_latex.py --no-wrap "⠭⠘⠆"    # -> x^{2}
    echo "⠜⠭⠬⠂⠻" | python nemeth_to_latex.py     # reads stdin if no argument
    python nemeth_to_latex.py --demo              # run built-in examples

As a library:
    from nemeth_to_latex import nemeth_to_latex
    nemeth_to_latex("⠹⠁⠌⠃⠼")

Design: (1) a tokenizer using longest-match against a symbol table, with a few
context rules for cells that are ambiguous in Nemeth; (2) a small recursive
parser that turns fractions, radicals and superscript/subscript levels into
nested LaTeX groups.

Known simplifications are listed at the bottom of this docstring's sibling
section, "LIMITATIONS", near the end of the file.
"""

import re
import sys
import argparse

BLANK = "\u2800"  # empty braille cell, treated as a space

# --------------------------------------------------------------------------
# Basic alphabets
# --------------------------------------------------------------------------
DIGITS = {
    "⠴": "0", "⠂": "1", "⠆": "2", "⠒": "3", "⠲": "4",
    "⠢": "5", "⠖": "6", "⠶": "7", "⠦": "8", "⠔": "9",
}

LETTERS = {
    "⠁": "a", "⠃": "b", "⠉": "c", "⠙": "d", "⠑": "e", "⠋": "f", "⠛": "g",
    "⠓": "h", "⠊": "i", "⠚": "j", "⠅": "k", "⠇": "l", "⠍": "m", "⠝": "n",
    "⠕": "o", "⠏": "p", "⠟": "q", "⠗": "r", "⠎": "s", "⠞": "t", "⠥": "u",
    "⠧": "v", "⠺": "w", "⠭": "x", "⠽": "y", "⠵": "z",
}

# Greek letters are written as  ⠨ + (Greek letter's braille cell)
GREEK = {
    "⠁": "alpha", "⠃": "beta", "⠛": "gamma", "⠙": "delta", "⠑": "epsilon",
    "⠵": "zeta", "⠱": "eta", "⠹": "theta", "⠊": "iota", "⠅": "kappa",
    "⠇": "lambda", "⠍": "mu", "⠝": "nu", "⠭": "xi", "⠕": "omicron",
    "⠏": "pi", "⠗": "rho", "⠎": "sigma", "⠞": "tau", "⠥": "upsilon",
    "⠋": "phi", "⠯": "chi", "⠽": "psi", "⠺": "omega",
}

# LaTeX has no dedicated command for some capital Greek letters.
GREEK_CAPITAL_LATEX = {
    "alpha": "A", "beta": "B", "gamma": r"\Gamma ", "delta": r"\Delta ",
    "epsilon": "E", "zeta": "Z", "eta": "H", "theta": r"\Theta ", "iota": "I",
    "kappa": "K", "lambda": r"\Lambda ", "mu": "M", "nu": "N", "xi": r"\Xi ",
    "omicron": "O", "pi": r"\Pi ", "rho": "P", "sigma": r"\Sigma ", "tau": "T",
    "upsilon": r"\Upsilon ", "phi": r"\Phi ", "chi": "X", "psi": r"\Psi ",
    "omega": r"\Omega ",
}


def _is_space(ch):
    return ch in (" ", BLANK, "\t", "\n", "")


# --------------------------------------------------------------------------
# Context conditions for ambiguous cells.  Each takes (text, start, end) where
# text[start:end] is the braille being matched.
# --------------------------------------------------------------------------
def _spaced(s, i, j):
    """Comparison signs are set off by spaces; otherwise the cells mean
    something else (e.g. ⠨⠅ is '=' when spaced but Greek kappa when not,
    ⠨⠂ is '>' when spaced but a decimal point + 1 when not)."""
    prev = s[i - 1] if i > 0 else " "
    nxt = s[j] if j < len(s) else " "
    return _is_space(prev) and _is_space(nxt)


def _next_is_digit(s, i, j):
    return j < len(s) and s[j] in DIGITS


def _function_boundary(s, i, j):
    """Function names (sin, log, ...) are letters in Nemeth, so require that
    they stand alone: not preceded by a letter, and followed by a space,
    an opening parenthesis, or a level indicator."""
    prev = s[i - 1] if i > 0 else " "
    nxt = s[j] if j < len(s) else " "
    if prev in LETTERS:
        return False
    return _is_space(nxt) or nxt in "⠷⠘⠰⠐"


# --------------------------------------------------------------------------
# Symbol table:  (braille, kind, latex, optional condition)
# Kinds: atom (no spacing), op (spaced operator), plus structural kinds.
# --------------------------------------------------------------------------
SYMBOLS = [
    # arithmetic
    ("⠬", "op", " + "),
    ("⠤", "op", " - "),
    ("⠈⠡", "op", r" \times "),
    ("⠡", "op", r" \cdot "),
    ("⠨⠌", "op", r" \div "),
    ("⠬⠤", "op", r" \pm "),
    ("⠤⠬", "op", r" \mp "),

    # comparison
    ("⠨⠅", "op", " = ", _spaced),
    ("⠌⠨⠅", "op", r" \neq "),
    ("⠨⠂", "op", " > ", _spaced),
    ("⠐⠅", "op", " < ", _spaced),
    ("⠨⠂⠱", "op", r" \geq ", _spaced),
    ("⠐⠅⠱", "op", r" \leq ", _spaced),
    ("⠌⠨⠂", "op", r" \ngtr "),
    ("⠌⠐⠅", "op", r" \nless "),
    ("⠈⠱", "op", r" \sim "),

    # brackets
    ("⠷", "atom", "("),
    ("⠾", "atom", ")"),
    ("⠈⠷", "atom", "["),
    ("⠈⠾", "atom", "]"),
    ("⠨⠷", "atom", r"\{"),
    ("⠨⠾", "atom", r"\}"),
    ("⠳", "atom", "|"),

    # misc symbols
    ("⠠⠿", "atom", r"\infty "),
    ("⠮", "atom", r"\int "),
    ("⠈⠙", "atom", r"\partial "),
    ("⠘⠨⠡", "atom", r"^\circ "),  # degree sign (includes its own level shift)
    ("⠈⠴", "atom", r"\%"),
    ("⠄⠄⠄", "atom", r"\ldots "),
    ("⠄⠄", "atom", "''"),
    ("⠄", "atom", "'"),
    ("⠠⠡", "op", r" \therefore "),
    ("⠈⠌", "op", r" \because "),

    # sets
    ("⠈⠑", "op", r" \in "),
    ("⠈⠢", "op", r" \ni "),
    ("⠨⠬", "op", r" \cup "),
    ("⠨⠩", "op", r" \cap "),
    ("⠸⠦", "atom", r"\emptyset "),
    ("⠸⠐⠅", "op", r" \subset "),
    ("⠸⠨⠂", "op", r" \supset "),

    # geometry (shape indicator ⠫ + cell)
    ("⠫⠪", "atom", r"\angle "),
    ("⠫⠇", "op", r" \parallel "),
    ("⠫⠏", "op", r" \perp "),
    ("⠫⠞", "atom", r"\triangle "),
    ("⠫⠉", "atom", r"\bigcirc "),
    ("⠫⠲", "atom", r"\square "),

    # arrows
    ("⠫⠕", "op", r" \to "),
    ("⠫⠶⠕", "op", r" \Rightarrow "),
    ("⠫⠒⠕", "op", r" \longrightarrow "),

    # function names (spelled with letters in Nemeth)
    ("⠎⠊⠝", "atom", r"\sin ", _function_boundary),
    ("⠉⠕⠎", "atom", r"\cos ", _function_boundary),
    ("⠞⠁⠝", "atom", r"\tan ", _function_boundary),
    ("⠎⠑⠉", "atom", r"\sec ", _function_boundary),
    ("⠉⠎⠉", "atom", r"\csc ", _function_boundary),
    ("⠉⠕⠞", "atom", r"\cot ", _function_boundary),
    ("⠇⠕⠛", "atom", r"\log ", _function_boundary),
    ("⠇⠝", "atom", r"\ln ", _function_boundary),
    ("⠇⠊⠍", "atom", r"\lim ", _function_boundary),

    # fractions (simple, complex and hypercomplex share one shape here)
    ("⠹", "fopen", ""),
    ("⠌", "fline", ""),
    ("⠼", "fclose", ""),
    ("⠠⠹", "fopen", ""),
    ("⠠⠌", "fline", ""),
    ("⠠⠼", "fclose", ""),

    # radicals:  ⠣index⠜ radicand ⠻
    ("⠣", "iopen", ""),
    ("⠜", "ropen", ""),
    ("⠻", "rclose", ""),
    ("⠨⠻", "rclose", ""),

    # level indicators
    ("⠘", "sup", ""),
    ("⠰", "sub_or_eli", ""),   # subscript, or English-letter indicator
    ("⠐", "base", ""),

    # numbers / punctuation
    ("⠨", "atom", ".", _next_is_digit),   # decimal point
    ("⠨", "skip", ""),                     # stray italic indicator
    ("⠸", "skip", ""),                     # stray bold/punctuation indicator
]


def _build_rules():
    rules = list(SYMBOLS)
    for cell, d in DIGITS.items():
        rules.append((cell, "atom", d))
    for cell, ch in LETTERS.items():
        rules.append((cell, "atom", ch))
        rules.append(("⠠" + cell, "atom", ch.upper()))
    for cell, name in GREEK.items():
        latex = "o" if name == "omicron" else "\\" + name + " "
        rules.append(("⠨" + cell, "atom", latex, _greek_ok))
        rules.append(("⠠⠨" + cell, "atom", GREEK_CAPITAL_LATEX[name]))
    rules.append(("⠠", "atom", ","))  # comma / thousands separator (fallback)
    # longest braille first so multi-cell symbols win over their prefixes
    rules.sort(key=lambda r: -len(r[0]))
    return rules


def _greek_ok(s, i, j):
    return True


RULES = _build_rules()


# --------------------------------------------------------------------------
# Tokenizer
# --------------------------------------------------------------------------
def tokenize(s, warnings):
    toks = []
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c in (" ", BLANK, "\t"):
            toks.append(("space", " "))
            i += 1
            continue

        matched = False
        for rule in RULES:
            braille, kind, latex = rule[0], rule[1], rule[2]
            cond = rule[3] if len(rule) > 3 else None
            j = i + len(braille)
            if s[i:j] != braille:
                continue
            if cond is not None and not cond(s, i, j):
                continue
            toks.append((kind, latex))
            i = j
            matched = True
            break

        if not matched:
            if 0x2800 <= ord(c) <= 0x28FF:
                warnings.append(f"unrecognised braille cell {c!r} at index {i}")
                toks.append(("atom", r"\text{?}"))
            else:
                toks.append(("atom", c))  # pass non-braille through unchanged
            i += 1

    return _resolve_subscripts(toks)


_OPENERS = {"(", "[", r"\{", ".", ",", "'", "''"}


def _resolve_subscripts(toks):
    """⠰ is a subscript indicator after an operand, otherwise it is the
    English-letter indicator (which has no LaTeX equivalent and is dropped)."""
    out = []
    for kind, val in toks:
        if kind == "sub_or_eli":
            prev = out[-1] if out else None
            if prev and prev[0] == "atom" and prev[1] not in _OPENERS:
                out.append(("sub", ""))
            # else: English letter indicator -> dropped
        elif kind == "skip":
            continue
        else:
            out.append((kind, val))
    return out


# --------------------------------------------------------------------------
# Parser: builds nested LaTeX groups
# --------------------------------------------------------------------------
# After these, a ⠼ means "numeric indicator" (skip) rather than "close fraction"
_NUMIND_AFTER = {None, "space", "op", "fline", "sup", "sub", "base", "fopen"}


def _parse(toks, pos, stops):
    out = []
    frames = []  # open script groups: "^" or "_"
    last = None

    def close_all():
        out.append("}" * len(frames))
        frames.clear()

    while pos < len(toks):
        kind, val = toks[pos]

        if kind == "fclose" and last in _NUMIND_AFTER:
            pos += 1  # numeric indicator
            continue
        if kind in stops:
            break

        if kind in ("atom", "op"):
            out.append(val)
            last = kind
            pos += 1

        elif kind == "space":
            close_all()
            out.append(" ")
            last = "space"
            pos += 1

        elif kind in ("sup", "sub"):
            mark = "^" if kind == "sup" else "_"
            # sub -> sup is a sibling script (x_i^2, \int_a^b); everything
            # else nests (x^{y_i})
            if kind == "sup" and frames and frames[-1] == "_":
                out.append("}")
                frames.pop()
            out.append(mark + "{")
            frames.append(mark)
            last = kind
            pos += 1

        elif kind == "base":
            close_all()
            last = "base"
            pos += 1

        elif kind == "fopen":
            num, pos = _parse(toks, pos + 1, {"fline", "fclose"})
            den = ""
            if pos < len(toks) and toks[pos][0] == "fline":
                den, pos = _parse(toks, pos + 1, {"fclose"})
            if pos < len(toks) and toks[pos][0] == "fclose":
                pos += 1
            out.append(r"\frac{%s}{%s}" % (num.strip(), den.strip()))
            last = "atom"

        elif kind == "iopen":
            idx, pos = _parse(toks, pos + 1, {"ropen"})
            if pos < len(toks) and toks[pos][0] == "ropen":
                pos += 1
            rad, pos = _parse(toks, pos, {"rclose"})
            if pos < len(toks) and toks[pos][0] == "rclose":
                pos += 1
            out.append(r"\sqrt[%s]{%s}" % (idx.strip(), rad.strip()))
            last = "atom"

        elif kind == "ropen":
            rad, pos = _parse(toks, pos + 1, {"rclose"})
            if pos < len(toks) and toks[pos][0] == "rclose":
                pos += 1
            out.append(r"\sqrt{%s}" % rad.strip())
            last = "atom"

        elif kind == "fline":      # stray ⠌ outside a fraction: a slash
            out.append("/")
            last = "atom"
            pos += 1

        else:                      # stray fclose / rclose: ignore
            pos += 1

    close_all()
    return "".join(out), pos


def _tidy(latex):
    latex = re.sub(r"[ ]+", " ", latex)
    latex = re.sub(r" +([\^_])", r"\1", latex)
    latex = re.sub(r"\{ +", "{", latex)
    latex = re.sub(r" +\}", "}", latex)
    return latex.strip()


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------
def nemeth_to_latex(text, wrap=True, display=False, warnings=None):
    """Convert Nemeth braille (Unicode) to LaTeX.

    wrap     - surround each non-empty line with $...$ (or \\[...\\] if display)
    display  - use display math delimiters when wrapping
    warnings - optional list; unrecognised cells are appended to it
    """
    if warnings is None:
        warnings = []
    lines = []
    for line in text.split("\n"):
        if not line.strip(" " + BLANK):
            lines.append("")
            continue
        toks = tokenize(line, warnings)
        latex, _ = _parse(toks, 0, set())
        latex = _tidy(latex)
        if wrap:
            latex = (r"\[" + latex + r"\]") if display else ("$" + latex + "$")
        lines.append(latex)
    return "\n".join(lines)


DEMOS = [
    ("⠹⠁⠌⠃⠼", r"\frac{a}{b}"),
    ("⠭⠘⠆", "x^{2}"),
    ("⠜⠭⠬⠂⠻", r"\sqrt{x + 1}"),
    ("⠣⠒⠜⠭⠻", r"\sqrt[3]{x}"),
    ("⠨⠁ ⠬ ⠨⠃", r"\alpha + \beta"),
    ("⠠⠨⠎ ⠨⠅ ⠂", r"\Sigma = 1"),
    ("⠎⠊⠝ ⠭", r"\sin x"),
    ("⠭ ⠨⠅ ⠆", "x = 2"),
    ("⠂⠆⠨⠢", "12.5"),
    ("⠹⠭⠘⠆⠐⠬⠂⠌⠆⠼", r"\frac{x^{2} + 1}{2}"),
    ("⠮⠰⠴⠘⠂⠐⠭ ⠙⠭", r"\int_{0}^{1}x dx"),
    ("⠭⠰⠊⠘⠆", "x_{i}^{2}"),
    ("⠷⠁⠬⠃⠾⠘⠆", "(a + b)^{2}"),
    ("⠹⠹⠁⠌⠃⠼⠌⠉⠼", r"\frac{\frac{a}{b}}{c}"),
]


def _run_demo():
    ok = True
    for braille, expected in DEMOS:
        got = nemeth_to_latex(braille, wrap=False)
        flag = "ok " if got == expected else "DIFF"
        if got != expected:
            ok = False
        print(f"[{flag}] {braille:<16} -> {got}" +
              ("" if got == expected else f"   (expected {expected})"))
    return ok


def main():
    ap = argparse.ArgumentParser(description="Convert Nemeth Braille to LaTeX")
    ap.add_argument("text", nargs="?", help="braille text (default: read stdin)")
    ap.add_argument("--no-wrap", action="store_true", help="omit $...$ delimiters")
    ap.add_argument("--display", action="store_true", help=r"use \[...\] delimiters")
    ap.add_argument("--demo", action="store_true", help="run built-in examples")
    args = ap.parse_args()

    if args.demo:
        sys.exit(0 if _run_demo() else 1)

    text = args.text if args.text is not None else sys.stdin.read()
    warnings = []
    print(nemeth_to_latex(text.rstrip("\n"), wrap=not args.no_wrap,
                          display=args.display, warnings=warnings))
    for w in warnings:
        print("warning:", w, file=sys.stderr)


if __name__ == "__main__":
    main()


# --------------------------------------------------------------------------
# LIMITATIONS
# --------------------------------------------------------------------------
# * Covers the common core of the code (numbers, letters, Greek, operators,
#   comparisons, brackets, fractions, radicals, scripts, basic functions,
#   a few set/geometry symbols). Many Nemeth symbols are not in the table.
# * Level indicators are simplified: ⠘ = superscript, ⠰ = subscript (after an
#   operand), ⠐ = back to baseline. A sub followed by a sup is treated as
#   siblings (x_i^2); sup followed by sub nests (x^{y_i}). Real Nemeth has
#   more detailed multi-level rules.
# * Ambiguous cells are resolved by spacing (see _spaced): ⠨⠅ is "=" only
#   when spaced, otherwise Greek kappa; likewise ⠨⠂ (">" vs decimal point 1).
# * Mixed numbers, matrices, chemistry, modifiers (bars/hats), multi-line
#   alignment, and contracted literary braille are not handled.