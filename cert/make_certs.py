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

def department(course):
    """'Mechanical' -> 'Mechanical Technology'; full names are left as typed."""
    c = str(course or "").strip()
    if c and not re.search(r"technology|engineering|department", c, re.I):
        c += " Technology"
    return c

def title_case(name):
    """'FARIDA BEGUM' / 'jakir vuiyan' -> 'Farida Begum' / 'Jakir Vuiyan' (non-English text is left as is)."""
    return re.sub(r"[A-Za-z]+(?:['\u2019][A-Za-z]+)*", lambda m: m.group(0).capitalize(), str(name or ""))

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
\newfontfamily\sansb{TeX Gyre Adventor}
\newfontfamily\chancery{TeX Gyre Chorus}
\definecolor{brgreen}{HTML}{0B4F3C}
\definecolor{brgold}{HTML}{B8912F}
\definecolor{brink}{HTML}{1F2A2E}
\definecolor{lace}{HTML}{8C8872}
\definecolor{lacefill}{HTML}{F1EEE2}
\usetikzlibrary{calc}

% ---- logo slot: shows the image if the file exists, otherwise a dashed placeholder ----
\newcommand{\logoslot}[3]{% x, y, file
  \IfFileExists{#3}{\node at (#1mm,#2mm) {\includegraphics[height=26mm,width=26mm,keepaspectratio]{#3}};}
  {\draw[brgold!60,dashed,line width=0.6pt] (#1mm,#2mm) circle (12mm);
   \node[brgold!70,font=\scriptsize] at (#1mm,#2mm) {LOGO};}}

\newcommand{\diamondrule}[3]{% y, half-width, colour
  \draw[#3,line width=0.8pt] (-#2mm,#1mm) -- (-4mm,#1mm);
  \draw[#3,line width=0.8pt] (4mm,#1mm) -- (#2mm,#1mm);
  \fill[#3] (0,#1mm) ++(0,2mm) -- ++(2mm,-2mm) -- ++(-2mm,-2mm) -- ++(-2mm,2mm) -- cycle;
  \fill[#3] (-6.5mm,#1mm) circle (0.9mm);
  \fill[#3] (6.5mm,#1mm) circle (0.9mm);}

% lace flower
\newcommand{\flower}[2]{% x, y (mm)
  \begin{scope}[shift={(#1mm,#2mm)}]
    \foreach \a in {0,60,...,300}{\draw[lace,line width=0.35pt,rotate=\a] (1.5mm,0) ellipse (1.35mm and 0.62mm);}
    \draw[lace,line width=0.35pt] (0,0) circle (0.55mm);
    \fill[lace] (0,0) circle (0.22mm);
  \end{scope}}

% corner rosette
\newcommand{\rosette}[2]{% x, y
  \begin{scope}[shift={(#1mm,#2mm)}]
    \foreach \a in {0,45,...,315}{\draw[lace,line width=0.6pt] (\a:1.5mm) .. controls (\a+20:5mm) and (\a-20:5mm) .. (\a:1.5mm);}
    \foreach \a in {0,45,...,315}{\fill[lace] (\a:5.2mm) circle (0.45mm);}
    \fill[lacefill] (0,0) circle (1.9mm);\draw[lace,line width=0.5pt] (0,0) circle (1.9mm);
    \fill[lace] (0,0) circle (0.7mm);
  \end{scope}}

\newcommand{\certpage}[4]{% serial, name, course, issued
\null
\begin{tikzpicture}[remember picture,overlay]
% scale of the whole design: leaves about 9mm unprinted paper on every side
\node[inner sep=0pt,outer sep=0pt,scale=0.958] at (current page.center) {%
\begin{tikzpicture}[x=1mm,y=1mm]
  % ---------- lace border (cream band with flower lace), 6mm from every page edge ----------
  \begin{scope}[xscale=1.0025,yscale=1.02062]
  \fill[lacefill] (-144mm,-97mm) rectangle (144mm,97mm);
  \fill[white] (-135mm,-88mm) rectangle (135mm,88mm);
  \draw[lace,line width=0.9pt] (-144mm,-97mm) rectangle (144mm,97mm);
  \draw[lace,line width=0.5pt] (-135mm,-88mm) rectangle (135mm,88mm);
  \draw[lace,line width=0.3pt] (-133.6mm,-86.6mm) rectangle (133.6mm,86.6mm);
  % scalloped edges, outer and inner
  \foreach \x in {-141,-138,...,138}{
    \draw[lace,line width=0.35pt] (\x mm,97mm) arc[start angle=180,end angle=360,radius=1.5mm];
    \draw[lace,line width=0.35pt] (\x mm,-97mm) arc[start angle=180,end angle=0,radius=1.5mm];}
  \foreach \y in {94,91,...,-91}{
    \draw[lace,line width=0.35pt] (-144mm,\y mm) arc[start angle=90,end angle=-90,radius=1.5mm];
    \draw[lace,line width=0.35pt] (144mm,\y mm) arc[start angle=90,end angle=270,radius=1.5mm];}
  \foreach \x in {-132,-129,...,132}{
    \draw[lace,line width=0.35pt] (\x mm,-88mm) arc[start angle=180,end angle=360,radius=1.5mm];
    \draw[lace,line width=0.35pt] (\x mm,88mm) arc[start angle=180,end angle=0,radius=1.5mm];}
  \foreach \y in {85,82,...,-82}{
    \draw[lace,line width=0.35pt] (-135mm,\y mm) arc[start angle=90,end angle=270,radius=1.5mm];
    \draw[lace,line width=0.35pt] (135mm,\y mm) arc[start angle=90,end angle=-90,radius=1.5mm];}
  % flower row on the band
  \foreach \x in {-132,-126,...,132}{\flower{\x}{92.5}\flower{\x}{-92.5}}
  \foreach \y in {-84,-78,...,84}{\flower{-139.5}{\y}\flower{139.5}{\y}}
  \foreach \x in {-129,-123,...,129}{\fill[lace] (\x mm,92.5mm) circle (0.28mm);\fill[lace] (\x mm,-92.5mm) circle (0.28mm);}
  \foreach \y in {-81,-75,...,81}{\fill[lace] (-139.5mm,\y mm) circle (0.28mm);\fill[lace] (139.5mm,\y mm) circle (0.28mm);}
  \rosette{-139.5}{-92.5}
  \rosette{139.5}{-92.5}
  \rosette{139.5}{92.5}
  \rosette{-139.5}{92.5}
  \end{scope}
  % ---------- very light watermark (railway emblem, centred) ----------
  \IfFileExists{@@LOGORIGHT@@}{\node[opacity=0.08] at (0,-4mm) {\includegraphics[height=100mm,keepaspectratio]{@@LOGORIGHT@@}};}{}
  % ---------- header: workshop, then railway ----------
  \logoslot{-111}{68}{@@LOGOLEFT@@}
  \logoslot{111}{68}{@@LOGORIGHT@@}
  \node[brgreen,inner sep=0pt] at (0,78.5) {\adjustbox{max width=176mm}{\sansb\fontsize{30}{36}\selectfont\bfseries @@WORKSHOP@@}};
  \node[brgold!85!black,font=\sansb\fontsize{18}{22}\selectfont\bfseries] at (0,66.5) {@@ORGANIZATION@@};
  \node[brink!80,font=\fontsize{12}{14}\selectfont\itshape] at (0,58.5) {@@LINESUB@@};
  \diamondrule{51.5}{66}{brgold}
  % ---------- title ----------
  \node[brgreen,font=\sansb\fontsize{29}{36}\selectfont\bfseries] at (0,38) {\addfontfeature{LetterSpace=22}@@TITLE@@};
  \draw[brgold,line width=0.8pt] (-88mm,38mm) -- (-70mm,38mm); \fill[brgold] (-92mm,38mm) -- (-90mm,40mm) -- (-88mm,38mm) -- (-90mm,36mm) -- cycle;
  \draw[brgold,line width=0.8pt] (88mm,38mm) -- (70mm,38mm); \fill[brgold] (92mm,38mm) -- (90mm,40mm) -- (88mm,38mm) -- (90mm,36mm) -- cycle;
  \diamondrule{27.5}{40}{brgold}
  % ---------- body ----------
  \node[brink,font=\chancery\fontsize{20}{31}\selectfont,anchor=north,inner sep=0pt] at (0,23) {%
    % long names/institutes: scale the whole text down so it never reaches the footer
    \adjustbox{max totalheight=82mm}{\begin{minipage}{228mm}\centering%
    \hyphenpenalty=10000 \exhyphenpenalty=10000 \tolerance=3000 This certificate is proudly presented to\par
    \vspace{3mm}{\adjustbox{max width=200mm}{\rmfamily\fontsize{28}{34}\selectfont\bfseries\itshape\color{brgreen}#2}}\par
    \vspace{1mm}{\color{brgold}\rule{130mm}{0.7pt}}\par
    \vspace{3mm}\DETAILS a student of #3\INSTPART, has successfully completed Industrial Training Programme in this workshop from @@TSTART@@ to @@TEND@@.\par
    \vspace{5mm}I wish his/her every success in life.\par\end{minipage}}};
  % ---------- footer: certificate no. left, signature right ----------
  \node[brink!80,font=\fontsize{11}{13}\selectfont] at (-88,-76.5) {Certificate No: \textbf{#1}};
  \node[brink!80,font=\fontsize{11}{13}\selectfont] at (-88,-81.5) {Date of Issue: \textbf{#4}};
  \draw[brink,line width=0.6pt] (58mm,-66mm) -- (118mm,-66mm);
  \node[brink,font=\sansb\fontsize{12}{15}\selectfont\bfseries] at (88,-71) {(@@SIGRIGHTNAME@@)};
  \node[brink,font=\fontsize{11.5}{14}\selectfont] at (88,-76.5) {@@SIGRIGHTTITLE@@};
  \node[brink!80,font=\fontsize{10}{12}\selectfont\itshape] at (88,-81.5) {@@SIGPLACE@@};
\end{tikzpicture}};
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
                 ("@@SIGPLACE@@", tex(cfg["signature_place"])),
                 ("@@SIGRIGHTNAME@@", tex(cfg["signature_right_name"])), ("@@SIGRIGHTTITLE@@", tex(cfg["signature_right_title"]))]:
        put(k, v)
    out = [pre, r"\begin{document}"]
    for i, r in enumerate(rows):
        no = "%s/%s/%03d" % (cfg.get("serial_prefix", "BR/DLW/DA"), cfg["training_end"][2:4], start_no + i)
        roll, reg, inst = tex(r.get("roll", "")), tex(r.get("registration", "")), tex(cfg.get("institute") or r.get("institute", ""))
        father, mother = tex(title_case(r.get("father", ""))), tex(title_case(r.get("mother", "")))
        details = [t for t in (father and "Father's Name:~" + father, mother and "Mother's Name:~" + mother,
                               roll and "Board Roll:~" + roll, reg and "Registration No:~" + reg) if t]
        out.append(r"\def\DETAILS{%s}" % ((", ".join(details) + ", ") if details else ""))
        out.append(r"\def\INSTPART{%s}" % ((r", %s" % inst) if inst else ""))
        out.append(r"\certpage{%s}{%s}{%s}{%s}" % (no, tex(r.get("nameEn") or r.get("nameBn")), tex(department(cfg.get("course") or r.get("course"))), tex(issued)))
    out.append(r"\end{document}")
    return "\n".join(out)

def sample(n):
    names = ["MD. RASEL MIA", "FATEMA KHATUN SULTANA AKTER", "ABDUR RAHMAN CHOWDHURY"]
    return [{"nameEn": names[i % 3], "father": "Md. Abdul Karim", "mother": "Mst. Rahima Begum", "dob": "2000-05-%02d" % (i % 27 + 1),
             "course": "Diploma in Engineering (Electrical and Electronic) Department", "institute": "Dhaka Government Polytechnic Institute", "roll": str(168366 + i), "registration": str(1500978390 + i), "createdMs": str(1000 + i)} for i in range(n)]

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
