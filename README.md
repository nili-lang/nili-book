# The Nili Programming Language

A book that teaches [Nili](https://github.com/nili-lang/nili), from the first program to a small kernel.
Nine chapters, a reference manual, the standard library, and solutions to most of the exercises.

**[Download the PDF](https://github.com/nili-lang/nili-book/releases/latest/download/The-Nili-Programming-Language.pdf)**

## Building it

You need XeLaTeX, latexmk, and the TeX Gyre Termes and DejaVu Sans Mono fonts.

```
latexmk -xelatex -outdir=out nili.tex
```

## Checking the examples

`check.py` takes the programs out of the `.tex` files, builds and runs them, and compares what they print with
what the book says.

```
python3 check.py path/to/nili
python3 check.py path/to/nili ch5.tex
```

The examples need Nili 0.4.0 or newer, and the kernel in chapter 9 also needs `ld.lld` and `qemu-system-aarch64`.
Threads, packages, recordings, warnings, `-g` and `nili caps` need a Nili built from the main branch until the
next release.

Found a mistake? Open an issue.
