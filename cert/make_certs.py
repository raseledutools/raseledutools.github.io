#!/usr/bin/env python3
"""Build certificate PDFs (LaTeX / XeLaTeX) from the Firestore form submissions.

  python3 make_certs.py --out build [--chunk 30] [--sample N] [--input data.json]
"""
import argparse, datetime, json, os, re, shutil, subprocess, sys, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
API_KEY = "AIzaSyDGd3KAo45UuqmeGFALziz_oKm3htEASHY"          # public web key, same one the website uses
PROJECT = "mywebtools-f8d53"
DOC_PATH = "artifacts/rasel-mia-universal-sync/public/data/cert_form_submissions"

def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        msg = "HTTP %s from %s: %s" % (e.code, url.split("?")[0], e.read().decode()[:400])
        if "firestore" in url:
            print("::error::" + " ".join(msg.split()))   # shows up in the run's annotations
        raise SystemExit(msg)

def auth_headers():
    """Anonymous token if the project allows it; otherwise read without one (Firestore rules decide)."""
    try:
        tok = http("https://identitytoolkit.googleapis.com/v1/accounts:signUp?key=" + API_KEY, {"returnSecureToken": True})["idToken"]
        return {"Authorization": "Bearer " + tok}
    except SystemExit as e:
        print("Anonymous sign-in unavailable, trying without it:", e)
        return {}

def fetch_all():
    headers = auth_headers()
    rows, page = [], ""
    while True:
        url = "https://firestore.googleapis.com/v1/projects/%s/databases/(default)/documents/%s?pageSize=300%s" % (
            PROJECT, DOC_PATH, ("&pageToken=" + page) if page else "")
        d = http(url, headers=headers)
        for doc in d.get("documents", []):
            row = {}
            for k, v in doc.get("fields", {}).items():
                row[k] = next(iter(v.values())) if v else ""
            row["_id"] = doc["name"].rsplit("/", 1)[-1]
            rows.append(row)
        page = d.get("nextPageToken", "")
        if not page:
            return rows

TEX_MAP = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
           "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
def tex(s):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    s = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", s)   # control characters stop XeLaTeX
    return "".join(TEX_MAP.get(c, c) for c in s)

def pretty_date(iso):
    try:
        return datetime.datetime.strptime(iso, "%Y-%m-%d").strftime("%-d %B %Y")
    except Exception:
        return tex(iso)

def title_case(name):
    # ALL-CAPS names stay as typed; the template prints them as given.
    return name

PREAMBLE = r"""
\documentclass[a4paper,landscape]{article}
\usepackage[margin=0pt]{geometry}
\usepackage{fontspec}
\usepackage{tikz}
\usepackage{xcolor}
\usepackage{adjustbox}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\setmainfont{TeX Gyre Pagella}
\newfontfamily\namefont{TeX Gyre Chorus}
\definecolor{brgreen}{HTML}{0B4F3C}
\definecolor{brgold}{HTML}{B8912F}
\definecolor{brgoldlight}{HTML}{E4C873}
\definecolor{brink}{HTML}{1F2A2E}
\usetikzlibrary{calc}

% ---- logo slot: shows the image if the file exists, otherwise a dashed placeholder ----
\newcommand{\logoslot}[3]{% x, y, file
  \IfFileExists{#3}{\node at (#1mm,#2mm) {\includegraphics[height=30mm,width=30mm,keepaspectratio]{#3}};}
  {\draw[brgold!60,dashed,line width=0.6pt] (#1mm,#2mm) circle (14mm);
   \node[brgold!70,font=\scriptsize] at (#1mm,#2mm) {LOGO};}}
\usepackage{graphicx}

\newcommand{\diamondrule}[3]{% y, half-width, colour
  \draw[#3,line width=0.8pt] (-#2mm,#1mm) -- (-4mm,#1mm);
  \draw[#3,line width=0.8pt] (4mm,#1mm) -- (#2mm,#1mm);
  \fill[#3] (0,#1mm) ++(0,2mm) -- ++(2mm,-2mm) -- ++(-2mm,-2mm) -- ++(-2mm,2mm) -- cycle;
  \fill[#3] (-6.5mm,#1mm) circle (0.9mm);
  \fill[#3] (6.5mm,#1mm) circle (0.9mm);}

\newcommand{\cornerorn}[3]{% x, y, rotation
  \begin{scope}[shift={(#1mm,#2mm)},rotate=#3]
    \draw[brgold,line width=1.2pt] (0,0) -- (22mm,0);
    \draw[brgold,line width=1.2pt] (0,0) -- (0,22mm);
    \draw[brgold,line width=0.6pt] (3mm,3mm) -- (17mm,3mm);
    \draw[brgold,line width=0.6pt] (3mm,3mm) -- (3mm,17mm);
    \fill[brgold] (3mm,3mm) ++(0,2.2mm) -- ++(2.2mm,-2.2mm) -- ++(-2.2mm,-2.2mm) -- ++(-2.2mm,2.2mm) -- cycle;
    \fill[brgreen] (0,0) circle (1.6mm);
  \end{scope}}

\newcommand{\seal}[2]{% x, y
  \begin{scope}[shift={(#1mm,#2mm)}]
    \foreach \a in {0,15,...,345}{\fill[brgold] (\a:12.5mm) circle (1.15mm);}
    \fill[brgold] (0,0) circle (11.5mm);
    \fill[brgoldlight] (0,0) circle (10mm);
    \draw[brgreen,line width=0.8pt] (0,0) circle (8.6mm);
    \draw[brgreen,line width=0.4pt] (0,0) circle (7.6mm);
    \node[brgreen] at (0,1.6mm) {\fontsize{22}{22}\selectfont $\star$};
    \node[brgreen,font=\fontsize{4.6}{5}\selectfont\bfseries] at (0,-4.2mm) {OFFICIAL SEAL};
  \end{scope}}

\newcommand{\certpage}[8]{% serial, name, father, mother, dob, course, roll, issued
\null
\begin{tikzpicture}[remember picture,overlay,shift={(current page.center)},x=1mm,y=1mm]
  % ---------- frame ----------
  \draw[brgreen,line width=2.6pt] (-141mm,-94mm) rectangle (141mm,94mm);
  \draw[brgold,line width=0.9pt]  (-138mm,-91mm) rectangle (138mm,91mm);
  \draw[brgreen,line width=0.5pt] (-135.5mm,-88.5mm) rectangle (135.5mm,88.5mm);
  \cornerorn{-135.5}{-88.5}{0}
  \cornerorn{135.5}{-88.5}{90}
  \cornerorn{135.5}{88.5}{180}
  \cornerorn{-135.5}{88.5}{270}
  % ---------- header ----------
  \logoslot{-104}{70}{@@LOGOLEFT@@}
  \logoslot{104}{70}{@@LOGORIGHT@@}
  \node[brink,font=\fontsize{9.5}{11}\selectfont\scshape] at (0,82) {@@LINETOP@@};
  \node[brgreen,font=\fontsize{27}{30}\selectfont\bfseries] at (0,71) {@@ORGANIZATION@@};
  \node[brgold,font=\fontsize{10}{12}\selectfont\itshape] at (0,61) {@@LINESUB@@};
  \diamondrule{54}{62}{brgold}
  % ---------- title ----------
  \node[brgreen,font=\fontsize{42}{46}\selectfont\bfseries] at (0,41) {\addfontfeature{LetterSpace=14}@@TITLE@@};
  \node[brgold,font=\fontsize{13}{15}\selectfont\bfseries] at (0,28.5) {\addfontfeature{LetterSpace=22}@@SUBTITLE@@};
  \node[brink!80,font=\fontsize{12}{14}\selectfont\itshape] at (0,18.5) {@@PRESENTEDLINE@@};
  % ---------- name ----------
  \node[brgreen,inner sep=0pt] at (0,5.5) {\adjustbox{max width=205mm}{\namefont\fontsize{40}{44}\selectfont #2}};
  \draw[brgold,line width=1pt] (-92mm,-5.5mm) -- (92mm,-5.5mm);
  \draw[brgold,line width=0.4pt] (-92mm,-6.6mm) -- (92mm,-6.6mm);
  % ---------- details ----------
  \node[brink,font=\fontsize{12}{15}\selectfont,align=center,text width=230mm,anchor=north] at (0,-10) {%
    Son/Daughter of \textbf{#3} \,and\, \textbf{#4}\\[1.2mm]
    Date of Birth: \textbf{#5}\ROLLPART};
  \node[brink!80,font=\fontsize{12}{14}\selectfont\itshape] at (0,-34) {@@BODYLINE@@};
  \node[brgreen,font=\fontsize{19}{22}\selectfont\bfseries,align=center,text width=225mm] at (0,-43.5) {#6};
  % ---------- footer ----------
  \seal{0}{-68}
  \draw[brink,line width=0.6pt] (-112mm,-72mm) -- (-52mm,-72mm);
  \draw[brink,line width=0.6pt] (52mm,-72mm) -- (112mm,-72mm);
  \node[brink,font=\fontsize{10.5}{12}\selectfont\bfseries] at (-82,-77) {@@SIGLEFT@@};
  \node[brink,font=\fontsize{10.5}{12}\selectfont\bfseries] at (82,-77) {@@SIGRIGHT@@};
  \node[brink!70,font=\fontsize{8.5}{10}\selectfont] at (0,-83.5) {Certificate No: \textbf{#1} \quad$\cdot$\quad Date of Issue: \textbf{#8}};
\end{tikzpicture}
\newpage}
"""

def build_tex(rows, start_no, cfg, issued, logo_dir):
    pre = PREAMBLE
    def put(key, val): 
        nonlocal pre
        pre = pre.replace(key, val)
    ll = os.path.join(logo_dir, cfg.get("logo_left", "logo-left.png")).replace("\\", "/")
    lr = os.path.join(logo_dir, cfg.get("logo_right", "logo-right.png")).replace("\\", "/")
    for k, v in [("@@LOGOLEFT@@", ll), ("@@LOGORIGHT@@", lr), ("@@LINETOP@@", tex(cfg["line_top"])), ("@@ORGANIZATION@@", tex(cfg["organization"])),
                 ("@@LINESUB@@", tex(cfg["line_sub"])), ("@@TITLE@@", tex(cfg["title"])), ("@@SUBTITLE@@", tex(cfg["subtitle"])),
                 ("@@PRESENTEDLINE@@", tex(cfg["presented_line"])), ("@@BODYLINE@@", tex(cfg["body_line"])),
                 ("@@SIGLEFT@@", tex(cfg["signature_left"])), ("@@SIGRIGHT@@", tex(cfg["signature_right"]))]:
        put(k, v)
    out = [pre, r"\begin{document}"]
    for i, r in enumerate(rows):
        no = "%s-%06d" % (cfg.get("serial_prefix", "BR"), start_no + i)
        roll = tex(r.get("roll", ""))
        out.append(r"\def\ROLLPART{%s}" % ((r"\\[1.2mm] Roll / ID: \textbf{%s}" % roll) if roll else ""))
        out.append(r"\certpage{%s}{%s}{%s}{%s}{%s}{%s}{%s}{%s}" % (
            no, tex(r.get("nameEn") or r.get("nameBn")), tex(r.get("father")), tex(r.get("mother")),
            pretty_date(r.get("dob", "")), tex(r.get("course")), roll, tex(issued)))
    out.append(r"\end{document}")
    return "\n".join(out)

def sample(n):
    names = ["MD. RASEL MIA", "FATEMA KHATUN SULTANA AKTER", "ABDUR RAHMAN CHOWDHURY"]
    return [{"nameEn": names[i % 3], "father": "Md. Abdul Karim", "mother": "Mst. Rahima Begum", "dob": "2000-05-%02d" % (i % 27 + 1),
             "course": "Basic Railway Signalling and Telecommunication", "roll": str(100 + i), "createdMs": str(1000 + i)} for i in range(n)]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="build")
    ap.add_argument("--chunk", type=int, default=30)
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--input", default="")
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(HERE, "config.json"), encoding="utf8"))
    if a.sample: rows = sample(a.sample)
    elif a.input: rows = json.load(open(a.input, encoding="utf8"))
    else: rows = fetch_all()
    rows = [r for r in rows if (r.get("nameEn") or r.get("nameBn"))]
    rows.sort(key=lambda r: (int(r.get("createdMs", 0) or 0), r.get("_id", "")))
    if not rows: raise SystemExit("No submissions found - nothing to build.")
    out = os.path.abspath(a.out); shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    issued = datetime.date.today().strftime("%-d %B %Y")
    chunk = max(1, a.chunk)
    names = []
    for ci in range(0, len(rows), chunk):
        part = rows[ci:ci + chunk]
        first, last = ci + 1, ci + len(part)
        base = "certificates_%04d-%04d" % (first, last)
        tf = os.path.join(out, base + ".tex")
        open(tf, "w", encoding="utf8").write(build_tex(part, first, cfg, issued, HERE))
        for _ in range(2):   # 2 passes: the overlay positions settle
            p = subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", base + ".tex"], cwd=out,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            if p.returncode: print(p.stdout[-3000:]); raise SystemExit("xelatex failed on " + base)
        names.append(base + ".pdf")
        print("built", base + ".pdf", len(part), "certificates")
    json.dump({"issued": issued, "total": len(rows), "files": names}, open(os.path.join(out, "manifest.json"), "w"))

if __name__ == "__main__":
    main()
