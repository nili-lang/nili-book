#!/usr/bin/env python3
"""builds and runs the code in the book's .tex files. usage: check.py <nili> [file.tex ...]
with FIX=1 the outputs in the book are replaced by the real ones, read the diff after that"""
import os, re, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

here = os.path.dirname(os.path.abspath(__file__))
nili = os.path.abspath(sys.argv[1])
pages = sys.argv[2:] or sorted(f for f in os.listdir(here) if f.endswith(".tex"))
KINDS = "program|body|module|prints|plain"


def blocks(text):
    """(kind, notes, code, line) of every code block"""
    for m in re.finditer(rf"((?:^%% [^\n]*\n)*)^\\begin{{({KINDS})}}\n(.*?)^\\end{{\2}}", text, re.M | re.S):
        yield m[2], [n[3:] for n in m[1].splitlines()], m[3], text[:m.start(2)].count("\n") + 1


def check(job):
    where, notes, code, modules, want = job[:5]
    get = lambda word: [n[len(word):].removeprefix(" ") for n in notes if n.split(" ")[0] == word]
    with tempfile.TemporaryDirectory() as d:
        for name, text in modules + [("main.nili", code)]:
            os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
            open(os.path.join(d, name), "w").write(text)
        free = "freestanding" in notes
        built = subprocess.run([nili, "build", "main.nili", "-o", "prog.o" if free else "prog"] + ["--freestanding"] * free + ["--target", "aarch64"] * ("boot" in notes),
                               cwd=d, capture_output=True, text=True)
        if "error" in notes:
            if built.returncode == 0:
                return f"{where}: builds, but the book says it doesn't"
            got = built.stderr + built.stdout
        elif built.returncode != 0:
            return f"{where}: does not build\n{built.stderr}{built.stdout}"
        elif "boot" in notes:
            subprocess.run(["ld.lld", "-T", "kernel.ld", "prog.o", "-o", "kernel.elf"], cwd=d, check=True)
            vm = subprocess.Popen(["qemu-system-aarch64", "-M", "virt", "-cpu", "cortex-a53", "-nographic", "-kernel", "kernel.elf"],
                                  cwd=d, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            time.sleep(2)
            for line in get("stdin"):
                # the serial port only holds a few bytes
                for c in line + "\r":
                    vm.stdin.write(c)
                    vm.stdin.flush()
                    time.sleep(0.02)
            try:
                got = vm.communicate(timeout=10)[0].replace("\r\n", "\n")
            except subprocess.TimeoutExpired:
                vm.kill()
                return f"{where}: the kernel never turns itself off"
        elif free:
            return None
        else:
            stdin = "".join(n + "\n" for n in get("stdin"))
            try:
                for line in get("write"):
                    name, text = line.split(" ", 1)
                    open(os.path.join(d, name), "a").write(text + "\n")
                ran = subprocess.run(["./prog"] + " ".join(get("args")).split(), cwd=d, input=stdin, text=True,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
            except subprocess.TimeoutExpired:
                return f"{where}: never ends"
            got, code_want = ran.stdout, int((get("exit") or ["0"])[0])
            if ran.returncode != code_want:
                return f"{where}: exits with {ran.returncode}, not {code_want}\n{got}"
        if want is not None and "skip-output" not in notes:
            clean = lambda s: [line.rstrip() for line in s.rstrip("\n").split("\n")]
            if clean(got) != clean(want):
                job.append(got.rstrip("\n") + "\n")
                return f"{where}: prints\n{got}the book says\n{want}"


jobs = []
for page in pages:
    modules, last = [], None
    for kind, notes, code, line in blocks(open(os.path.join(here, page)).read()):
        if kind == "module":
            modules.append((next(n[5:] for n in notes if n.startswith("file ")), code))
        elif kind in ("program", "body"):
            if kind == "body":
                top = "".join(l + "\n" for l in code.splitlines() if l.startswith(("import ", "struct ", "enum ")))
                code = top + "func main() {\n" + "".join(l + "\n" for l in code.splitlines() if not l.startswith(("import ", "struct ", "enum "))) + "}\n"
            last = [f"{page}:{line}", notes, code, modules, None]
            jobs.append(last)
            if "keep" not in notes:
                modules = []
        elif kind == "prints":
            if last is None:
                sys.exit(f"{page}:{line}: an output with no program before it")
            last[4], last = code, None
with ThreadPoolExecutor() as pool:
    failed = [f for f in pool.map(check, jobs) if f]
if os.environ.get("FIX"):
    for job in jobs:
        if len(job) > 5:
            page = os.path.join(here, job[0].split(":")[0])
            text = open(page).read()
            # the program's own text leads to the output right after it
            lines = text.split("\n")
            at = text.index("\\begin{prints}\n", len("\n".join(lines[:int(job[0].split(":")[1])])))
            end = text.index("\\end{prints}", at)
            # later line numbers move, so start over with check.py for the rest
            open(page, "w").write(text[:at] + "\\begin{prints}\n" + job[5] + text[end:])
            break
print("\n\n".join(failed))
print(f"{len(jobs)} programs, {len(failed)} wrong")
sys.exit(bool(failed))
