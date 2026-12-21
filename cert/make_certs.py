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
\usepackage{graphicx}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\setmainfont{TeX Gyre Pagella}
\definecolor{brgreen}{HTML}{0B4F3C}
\definecolor{brgold}{HTML}{B8912F}
\definecolor{brink}{HTML}{1F2A2E}
\usetikzlibrary{calc}

% ---- logo slot: shows the image if the file exists, otherwise a dashed placeholder ----
\newcommand{\logoslot}[3]{% x, y, file
  \IfFileExists{#3}{\node at (#1mm,#2mm) {\includegraphics[height=30mm,width=30mm,keepaspectratio]{#3}};}
  {\draw[brgold!60,dashed,line width=0.6pt] (#1mm,#2mm) circle (14mm);
   \node[brgold!70,font=\scriptsize] at (#1mm,#2mm) {LOGO};}}

\newcommand{\diamondrule}[3]{% y, half-width, colour
  \draw[#3,line width=0.8pt] (-#2mm,#1mm) -- (-4mm,#1mm);
  \draw[#3,line width=0.8pt] (4mm,#1mm) -- (#2mm,#1mm);
  \fill[#3] (0,#1mm) ++(0,2mm) -- ++(2mm,-2mm) -- ++(-2mm,-2mm) -- ++(-2mm,2mm) -- cycle;
  \fill[#3] (-6.5mm,#1mm) circle (0.9mm);
  \fill[#3] (6.5mm,#1mm) circle (0.9mm);}

% corner rosette
\newcommand{\rosette}[2]{% x, y
  \begin{scope}[shift={(#1mm,#2mm)}]
    \foreach \a in {0,45,...,315}{\draw[brgold,line width=0.6pt] (\a:1.5mm) .. controls (\a+20:5mm) and (\a-20:5mm) .. (\a:1.5mm);}
    \foreach \a in {0,45,...,315}{\fill[brgold] (\a:5.2mm) circle (0.45mm);}
    \fill[brgreen] (0,0) circle (1.5mm);
    \fill[brgold] (0,0) circle (0.7mm);
  \end{scope}}

\newcommand{\certpage}[4]{% serial, name, course, issued
\null
\begin{tikzpicture}[remember picture,overlay,shift={(current page.center)},x=1mm,y=1mm]
  % ---------- lace border ----------
  \draw[brgreen,line width=2pt] (-143mm,-96mm) rectangle (143mm,96mm);
  \foreach \x in {-136,-132,...,132}{
    \draw[brgold,line width=0.55pt] (\x mm,96mm) arc[start angle=180,end angle=360,radius=2mm];
    \draw[brgold,line width=0.55pt] (\x mm,-96mm) arc[start angle=180,end angle=0,radius=2mm];
    \fill[brgreen] (\x mm+2mm,95.1mm) circle (0.4mm);
    \fill[brgreen] (\x mm+2mm,-95.1mm) circle (0.4mm);}
  \foreach \y in {88,84,...,-84}{
    \draw[brgold,line width=0.55pt] (-143mm,\y mm) arc[start angle=90,end angle=-90,radius=2mm];
    \draw[brgold,line width=0.55pt] (143mm,\y mm) arc[start angle=90,end angle=270,radius=2mm];
    \fill[brgreen] (-142.1mm,\y mm-2mm) circle (0.4mm);
    \fill[brgreen] (142.1mm,\y mm-2mm) circle (0.4mm);}
  \draw[brgold,line width=0.8pt]  (-138mm,-91mm) rectangle (138mm,91mm);
  \draw[brgreen,line width=0.4pt] (-136mm,-89mm) rectangle (136mm,89mm);
  \rosette{-139.5}{-92.5}
  \rosette{139.5}{-92.5}
  \rosette{139.5}{92.5}
  \rosette{-139.5}{92.5}
  % ---------- header: workshop, then railway ----------
  \logoslot{-104}{70}{@@LOGOLEFT@@}
  \logoslot{104}{70}{@@LOGORIGHT@@}
  \node[brgreen,inner sep=0pt] at (0,79) {\adjustbox{max width=168mm}{\fontsize{25}{28}\selectfont\bfseries @@WORKSHOP@@}};
  \node[brgold!85!black,font=\fontsize{17}{20}\selectfont\bfseries] at (0,68) {@@ORGANIZATION@@};
  \node[brink!80,font=\fontsize{10.5}{12}\selectfont\itshape] at (0,60.5) {@@LINESUB@@};
  \diamondrule{53}{66}{brgold}
  % ---------- title ----------
  \node[brink,font=\fontsize{38}{42}\selectfont\bfseries] at (0,39) {\addfontfeature{LetterSpace=16}@@TITLE@@};
  \diamondrule{27.5}{40}{brgold}
  % ---------- body ----------
  \node[brink,font=\fontsize{15}{29}\selectfont\itshape,text width=228mm,align=justify,anchor=north] at (0,23) {%
    \hyphenpenalty=10000 \exhyphenpenalty=10000 \tolerance=2000 \hspace*{12mm}This certificate is proudly presented to {\upshape\bfseries #2}\ROLLPART\REGPART\ {\upshape\bfseries #3}\INSTPART. Has successfully completed Industrial Training Programme in this workshop from {\upshape\bfseries @@TSTART@@} to {\upshape\bfseries @@TEND@@}. During his working period supervision \& monitoring of all the locomotive maintenance work \& troubleshooting at the different sections of this workshop.\par
    \vspace{5mm}\hspace*{12mm}We wish his/her every success in life.};
  % ---------- footer: two signatures ----------
  \draw[brink,line width=0.6pt] (-118mm,-66mm) -- (-58mm,-66mm);
  \draw[brink,line width=0.6pt] (58mm,-66mm) -- (118mm,-66mm);
  \node[brink,font=\fontsize{11}{13}\selectfont\bfseries] at (-88,-71) {@@SIGLEFTNAME@@};
  \node[brink,font=\fontsize{10}{12}\selectfont] at (-88,-76.5) {@@SIGLEFTTITLE@@};
  \node[brink!80,font=\fontsize{8.5}{10}\selectfont\itshape] at (-88,-81.5) {@@WORKSHOP@@};
  \node[brink,font=\fontsize{11}{13}\selectfont\bfseries] at (88,-71) {@@SIGRIGHTNAME@@};
  \node[brink,font=\fontsize{10}{12}\selectfont] at (88,-76.5) {@@SIGRIGHTTITLE@@};
  \node[brink!80,font=\fontsize{8.5}{10}\selectfont\itshape] at (88,-81.5) {@@WORKSHOP@@};
  \node[brink!80,font=\fontsize{9}{11}\selectfont] at (0,-72) {Certificate No: \textbf{#1}};
  \node[brink!80,font=\fontsize{9}{11}\selectfont] at (0,-77.5) {Date of Issue: \textbf{#4}};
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
    for k, v in [("@@LOGOLEFT@@", ll), ("@@LOGORIGHT@@", lr), ("@@WORKSHOP@@", tex(cfg["workshop"])),
                 ("@@ORGANIZATION@@", tex(cfg["organization"])), ("@@LINESUB@@", tex(cfg["line_sub"])),
                 ("@@TITLE@@", tex(cfg["title"])),
                 ("@@TSTART@@", pretty_date(cfg["training_start"]).replace(" ", "~")), ("@@TEND@@", pretty_date(cfg["training_end"]).replace(" ", "~")),
                 ("@@SIGLEFTNAME@@", tex(cfg["signature_left_name"])), ("@@SIGLEFTTITLE@@", tex(cfg["signature_left_title"])),
                 ("@@SIGRIGHTNAME@@", tex(cfg["signature_right_name"])), ("@@SIGRIGHTTITLE@@", tex(cfg["signature_right_title"]))]:
        put(k, v)
    out = [pre, r"\begin{document}"]
    for i, r in enumerate(rows):
        no = "%s-%06d" % (cfg.get("serial_prefix", "BR"), start_no + i)
        roll, reg, inst = tex(r.get("roll", "")), tex(r.get("registration", "")), tex(r.get("institute", ""))
        out.append(r"\def\ROLLPART{%s}" % ((r" Roll: {\upshape\bfseries %s}" % roll) if roll else ""))
        out.append(r"\def\REGPART{%s}" % ((r" Registration No: {\upshape\bfseries %s}" % reg) if reg else ""))
        out.append(r"\def\INSTPART{%s}" % ((r", {\upshape\bfseries %s}" % inst) if inst else ""))
        out.append(r"\certpage{%s}{%s}{%s}{%s}" % (no, tex(r.get("nameEn") or r.get("nameBn")), tex(r.get("course")), tex(issued)))
    out.append(r"\end{document}")
    return "\n".join(out)

def sample(n):
    names = ["MD. RASEL MIA", "FATEMA KHATUN SULTANA AKTER", "ABDUR RAHMAN CHOWDHURY"]
    return [{"nameEn": names[i % 3], "father": "Md. Abdul Karim", "mother": "Mst. Rahima Begum", "dob": "2000-05-%02d" % (i % 27 + 1),
             "course": "Diploma in Engineering (Electrical and Electronic) Department", "institute": "Dhaka Polytechnic Institute", "roll": str(168366 + i), "registration": str(1500978390 + i), "createdMs": str(1000 + i)} for i in range(n)]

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
