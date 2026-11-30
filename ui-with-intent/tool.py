#!/usr/bin/env python3
"""ui-with-intent tool: one script for every mechanical step. Python 3, no installs, works offline.

  python3 tool.py checklist "what the wireframe is for"   Wireframe review checks that apply
  python3 tool.py check page.html [--wireframe] [--plan design-plan.md]
                                                          Audit a page (PASS / REVIEW, no score)
  python3 tool.py directions "what you are building"     Three design directions to choose from
  python3 tool.py plan "Project name" <direction> [form flow data page]
                                                          Write design-plan.md
  python3 tool.py check-plan design-plan.md               Contrast and gaps in the plan, with fixes
  python3 tool.py css design-plan.md                      Base CSS from the plan

Beta. Results help review; they are not an accessibility, legal or security certification.
"""
import datetime
import hashlib
import os
import re
import sys
from html.parser import HTMLParser

MAX_BYTES = 2_000_000  # files larger than this are read only up to this size


def safe(text, limit=40):
    """Show untrusted page text briefly and inertly: one line, truncated, quoted."""
    text = re.sub(r"\s+", " ", str(text)).strip()
    text = re.sub(r"[^\w .,'#:/()\[\]-]", "", text)
    return '"' + (text[:limit] + "..." if len(text) > limit else text) + '"'


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read(MAX_BYTES)

# ---------------------------------------------------------------- helpers

def hex_to_rgb(h):
    h = h.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h[:3])
    elif len(h) == 8:
        h = h[:6]
    if len(h) != 6:
        return None
    try:
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def norm_hex(h):
    rgb = hex_to_rgb(h)
    return None if rgb is None else "#%02x%02x%02x" % rgb


def parse_color(value, variables, depth=0):
    if value is None or depth > 5:
        return None
    value = value.strip().lower()
    value = re.sub(r"\s*!important\s*$", "", value)
    m = re.match(r"var\(\s*(--[\w-]+)\s*(?:,\s*(.+))?\)$", value)
    if m:
        if m.group(1) in variables:
            return parse_color(variables[m.group(1)], variables, depth + 1)
        return parse_color(m.group(2), variables, depth + 1) if m.group(2) else None
    m = re.search(r"#[0-9a-f]{3,8}\b", value)
    if m:
        return hex_to_rgb(m.group(0))
    m = re.search(r"rgba?\(\s*(\d+)[,\s]+(\d+)[,\s]+(\d+)", value)
    if m:
        return tuple(int(m.group(i)) for i in (1, 2, 3))
    named = {"white": (255, 255, 255), "black": (0, 0, 0)}
    return named.get(value)


def luminance(rgb):
    def chan(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (chan(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def parse_css_rules(css):
    """Linear-time CSS rule reader (no backtracking regex), safe on huge or malformed input."""
    css = css[:MAX_BYTES]
    out, i = [], 0
    while True:
        j = css.find("/*", i)
        if j < 0:
            break
        k = css.find("*/", j + 2)
        css = css[:j] + (css[k + 2:] if k >= 0 else "")
        i = j
    rules = []
    for chunk in css.split("}"):
        if "{" not in chunk:
            continue
        selector, _, body = chunk.rpartition("{")
        selector = selector.rpartition("{")[2].strip()
        decls = {}
        for d in body.split(";"):
            if ":" in d:
                k, v = d.split(":", 1)
                decls[k.strip().lower()] = v.strip()
        rules.append((selector, decls))
    return rules


# ---------------------------------------------------------------- HTML model

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "source", "track", "wbr"}


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.html_lang = None
        self.title = ""
        self.in_title = False
        self.viewport = False
        self.styles = []
        self.stylesheets = []
        self.inline_styles = []
        self.headings = []
        self.landmarks = set()
        self.images = []
        self.controls = []          # buttons and links with collected text
        self.inputs = []
        self.label_for = set()
        self.ids = set()
        self.text_chunks = []
        self.hrefs = []
        self.live_region = False
        self.has_form = False
        self.has_table_or_list_data = False
        self.class_id_words = []
        self.in_style = False
        self.in_script = False
        self.open_controls = []
        self.label_depth = 0
        self.p_lengths = []
        self.in_p = False
        self.cur_p = 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if a.get("id"):
            self.ids.add(a["id"])
        for key in ("class", "id"):
            if a.get(key):
                self.class_id_words.append(a[key].lower())
        if a.get("style"):
            self.inline_styles.append(a["style"])
        if a.get("aria-live") or a.get("role") in ("status", "alert", "log"):
            self.live_region = True
        role = a.get("role", "")
        if tag == "html":
            self.html_lang = a.get("lang")
        elif tag == "title":
            self.in_title = True
        elif tag == "meta" and a.get("name", "").lower() == "viewport":
            self.viewport = True
        elif tag == "style":
            self.in_style = True
        elif tag == "script":
            self.in_script = True
        elif tag == "link" and "stylesheet" in a.get("rel", "").lower():
            self.stylesheets.append(a.get("href", ""))
        if tag in ("header", "nav", "main", "footer", "aside") or role in (
                "banner", "navigation", "main", "contentinfo"):
            self.landmarks.add({"banner": "header", "navigation": "nav", "main": "main",
                                "contentinfo": "footer"}.get(role, tag))
        if re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))
        if tag == "img":
            self.images.append(a)
            for c in self.open_controls:
                c["text"] += " " + a.get("alt", "")
        if tag == "form":
            self.has_form = True
        if tag in ("table", "ul", "ol") and ("data" in a.get("class", "") or tag == "table"):
            self.has_table_or_list_data = True
        if tag == "label":
            self.label_depth += 1
            if a.get("for"):
                self.label_for.add(a["for"])
        if tag in ("input", "select", "textarea"):
            self.has_form = True
            itype = a.get("type", "text").lower()
            if itype not in ("hidden", "submit", "button", "reset", "image"):
                a["_wrapped"] = self.label_depth > 0
                a["_tag"] = tag
                self.inputs.append(a)
            if itype in ("submit", "button", "reset"):
                self.controls.append({"tag": "input", "attrs": a, "text": a.get("value", "")})
        if tag in ("a", "button") or role == "button":
            c = {"tag": tag, "attrs": a, "text": ""}
            self.controls.append(c)
            if tag not in VOID:
                self.open_controls.append(c)
            if tag == "a" and "href" in a:
                self.hrefs.append(a["href"])
        if tag == "p":
            self.in_p, self.cur_p = True, 0
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "style":
            self.in_style = False
        elif tag == "script":
            self.in_script = False
        elif tag == "label":
            self.label_depth = max(0, self.label_depth - 1)
        elif tag == "p" and self.in_p:
            self.p_lengths.append(self.cur_p)
            self.in_p = False
        if tag in ("a", "button") and self.open_controls:
            for i in range(len(self.open_controls) - 1, -1, -1):
                if self.open_controls[i]["tag"] == tag:
                    self.open_controls.pop(i)
                    break
        if tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass

    def handle_data(self, data):
        if self.in_style:
            self.styles.append(data)
            return
        if self.in_script:
            self.text_chunks.append(("script", data))
            return
        if self.in_title:
            self.title += data
        self.text_chunks.append(("text", data))
        for c in self.open_controls:
            c["text"] += data
        if self.in_p:
            self.cur_p += len(data.strip())


# ---------------------------------------------------------------- checks

GENERIC_LABELS = {"click here", "here", "read more", "learn more", "more", "submit",
                  "button", "link", "go", "click", "details", "this"}
GENERIC_ALT = re.compile(r"^(image|img|photo|picture|graphic|icon|logo|banner|placeholder)?\s*\d*$|\.(png|jpe?g|gif|webp|svg)$", re.I)
PLACEHOLDER_TEXT = [
    (re.compile(r"lorem ipsum|dolor sit amet", re.I), "lorem ipsum"),
    (re.compile(r"\b(TODO|FIXME|TBD|XXX)\b"), "TODO/FIXME/TBD markers"),
    (re.compile(r"\b(John|Jane) Doe\b|\bYour Name\b|\bAcme\b", re.I), "stock placeholder names"),
    (re.compile(r"example\.(com|org)", re.I), "example.com addresses"),
]
BRACKET_PLACEHOLDER = re.compile(r"\[(?:[A-Z][A-Z0-9 _-]{0,30})\]")
SECRET_PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9_-]{20,}"), "API key (sk-...)"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"), "GitHub token"),
    (re.compile(r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"), "private key"),
    (re.compile(r"(?:api[_-]?key|secret|password|token)\s*[:=]\s*['\"][^'\"\s]{12,}['\"]", re.I), "hard-coded credential"),
    (re.compile(r"service_role", re.I), "database service-role key reference"),
]


class Report:
    def __init__(self, name):
        self.name = name
        self.items = []

    def add(self, status, cid, msg, ref):
        self.items.append({"status": status, "id": cid, "message": msg, "ref": ref})

    def ok(self, cid, msg, ref):
        self.add("PASS", cid, msg, ref)

    def review(self, cid, msg, ref):
        self.add("REVIEW", cid, msg, ref)


def accessible_name(c):
    a = c["attrs"]
    return (c["text"] or a.get("aria-label") or a.get("title") or
            ("[labelledby]" if a.get("aria-labelledby") else "")).strip()


def audit_page(path, extra_css, plan):
    raw = read_text(path)
    p = Page()
    p.feed(raw)
    r = Report(path)
    base = os.path.dirname(os.path.abspath(path))

    css_parts = list(p.styles)
    for href in p.stylesheets:
        rel = href.split("?")[0].split("#")[0]
        if not rel or re.match(r"^([a-z]+:)?//|^/|^[a-z]+:", rel, re.I) or not rel.lower().endswith(".css"):
            continue  # remote, absolute or non-CSS: never opened
        fp = os.path.realpath(os.path.join(base, rel))
        if fp.startswith(os.path.realpath(base) + os.sep) and os.path.isfile(fp):
            css_parts.append(read_text(fp))
    css_parts += extra_css
    css = "\n".join(css_parts)
    rules = parse_css_rules(css)
    for s in p.inline_styles:
        rules.append(("[inline]", {k.strip().lower(): v.strip() for k, v in
                                   (d.split(":", 1) for d in s.split(";") if ":" in d)}))
    variables = {}
    for _, decls in rules:
        for k, v in decls.items():
            if k.startswith("--"):
                variables[k] = v
    visible = " ".join(t for kind, t in p.text_chunks if kind == "text")

    # 1. language, title, viewport
    if p.html_lang:
        r.ok("lang", "html lang is set (%s)" % p.html_lang, "WCAG 3.1.1")
    else:
        r.review("lang", "html element has no lang attribute", "WCAG 3.1.1")
    if p.title.strip():
        r.ok("title", "page has a title", "WCAG 2.4.2")
    else:
        r.review("title", "page has no <title>", "WCAG 2.4.2")
    if p.viewport:
        r.ok("viewport", "viewport meta present", "WCAG 1.4.10")
    else:
        r.review("viewport", "no viewport meta tag; phone layout may break", "WCAG 1.4.10")

    # 2. structure
    h1 = p.headings.count(1)
    if h1 == 1:
        r.ok("h1", "exactly one h1", "WCAG 1.3.1")
    else:
        r.review("h1", "%d h1 elements (expected one)" % h1, "WCAG 1.3.1")
    skips = [(a, b) for a, b in zip(p.headings, p.headings[1:]) if b > a + 1]
    if skips:
        r.review("heading-order", "heading levels skip: " +
                 ", ".join("h%d to h%d" % s for s in skips[:5]), "WCAG 1.3.1")
    elif p.headings:
        r.ok("heading-order", "heading levels do not skip", "WCAG 1.3.1")
    if "main" in p.landmarks:
        r.ok("landmarks", "landmarks found: " + ", ".join(sorted(p.landmarks)), "WCAG 1.3.1")
    else:
        r.review("landmarks", "no <main> landmark", "WCAG 1.3.1")
    skip = any("skip" in (c["text"] or "").lower() and c["attrs"].get("href", "").startswith("#")
               for c in p.controls[:5])
    if skip or len(p.controls) < 8:
        r.ok("skip-link", "skip link present or page has little repeated navigation", "WCAG 2.4.1")
    else:
        r.review("skip-link", "no skip link among the first links", "WCAG 2.4.1")

    # 3. images
    missing = [i.get("src", "?") for i in p.images if "alt" not in i]
    generic = [i.get("alt") for i in p.images if "alt" in i and i.get("alt").strip()
               and GENERIC_ALT.search(i.get("alt").strip())]
    if missing:
        r.review("img-alt", "%d image(s) without alt: %s" % (len(missing), ", ".join(safe(m) for m in missing[:4])), "WCAG 1.1.1")
    if generic:
        r.review("img-alt-generic", "alt text looks generic: %s" % ", ".join(safe(g) for g in generic[:4]),
                 "WCAG 1.1.1")
    if p.images and not missing and not generic:
        r.ok("img-alt", "all %d images have non-generic alt (still read them)" % len(p.images), "WCAG 1.1.1")

    # 4. buttons and links
    unnamed, vague = [], []
    for c in p.controls:
        name = accessible_name(c)
        if not name:
            unnamed.append(c["tag"])
        elif re.sub(r"[^\w\s]", "", name.lower()).strip() in GENERIC_LABELS:
            vague.append(name.strip())
    if unnamed:
        r.review("control-name", "%d button/link(s) with no accessible name" % len(unnamed), "WCAG 4.1.2, 2.4.4")
    if vague:
        r.review("control-vague", "vague button/link text: %s" % ", ".join(safe(v) for v in sorted(set(vague))[:6]),
                 "WCAG 2.4.4")
    if p.controls and not unnamed and not vague:
        r.ok("control-name", "%d buttons/links all have specific names" % len(p.controls), "WCAG 4.1.2")
    dead = sum(1 for h in p.hrefs if h.strip() in ("#", "", "javascript:void(0)", "javascript:;"))
    if dead:
        r.review("dead-links", "%d link(s) go nowhere (href=\"#\" or empty)" % dead, "hygiene")

    # 5. form labels
    unlabeled = []
    for i in p.inputs:
        if i.get("_wrapped") or i.get("id") in p.label_for or i.get("aria-label") \
                or i.get("aria-labelledby") or i.get("title"):
            continue
        unlabeled.append(i.get("name") or i.get("id") or (("placeholder " + safe(i["placeholder"], 25)) if i.get("placeholder") else i.get("_tag")))
    if unlabeled:
        r.review("input-label", "%d input(s) without a label: %s" % (len(unlabeled), ", ".join(safe(u, 30) if not u.startswith("placeholder ") else u for u in unlabeled[:5])),
                 "WCAG 3.3.2, 1.3.1")
    elif p.inputs:
        r.ok("input-label", "all %d inputs are labelled" % len(p.inputs), "WCAG 3.3.2")

    # 6. status messages and states
    if p.has_form or p.has_table_or_list_data:
        if p.live_region:
            r.ok("live-region", "live region present for status messages", "WCAG 4.1.3")
        else:
            r.review("live-region", "forms or data views but no aria-live/role=status/alert", "WCAG 4.1.3")
        hay = (visible + " " + " ".join(p.class_id_words) + " " +
               " ".join(t for k, t in p.text_chunks if k == "script")).lower()
        wanted = {"error": r"error|invalid|couldn.t|could not|failed",
                  "empty": r"empty|no results|nothing (here|yet)|no \w+ yet",
                  "loading": r"loading|aria-busy|skeleton|spinner|saving|sending"}
        absent = [k for k, pat in wanted.items() if not re.search(pat, hay)]
        if absent:
            r.review("states", "no sign of these states: %s" % ", ".join(absent), "guide.md")
        else:
            r.ok("states", "error, empty and loading states appear to exist", "guide.md")

    # 7. contrast (rule-level estimate)
    low = []
    root_fg = root_bg = None
    for sel, decls in rules:
        fg = parse_color(decls.get("color"), variables)
        bg = parse_color(decls.get("background-color") or decls.get("background"), variables)
        if re.search(r"(^|,)\s*(html|body|:root)\s*($|,)", sel):
            root_fg = fg or root_fg
            root_bg = bg or root_bg
        if fg and bg:
            ratio = contrast(fg, bg)
            if ratio < 4.5:
                low.append("%s (%.2f:1)" % (safe(sel, 30), ratio))
    if root_fg and root_bg and contrast(root_fg, root_bg) < 4.5:
        low.insert(0, "page text on page background (%.2f:1)" % contrast(root_fg, root_bg))
    if low:
        r.review("contrast", "pairs under 4.5:1 (fine only for large text >= 24px or 18.66px bold, "
                 "or 3:1 UI parts): " + "; ".join(low[:6]), "WCAG 1.4.3, 1.4.11")
    elif root_fg and root_bg:
        r.ok("contrast", "declared text/background pairs reach 4.5:1 (estimate; check states and images)",
             "WCAG 1.4.3")
    else:
        r.review("contrast", "could not find a declared page text/background pair to check", "WCAG 1.4.3")

    # 8. focus visibility
    kills = [s for s, d in rules if re.match(r"(none|0)\b", d.get("outline", ""))]
    focus_style = any(":focus" in s and ("outline" in d or "box-shadow" in d or "border" in d)
                      for s, d in rules)
    if kills and not focus_style:
        r.review("focus", "outline removed (%s) with no :focus/:focus-visible style" % safe(kills[0], 30),
                 "WCAG 2.4.7")
    elif focus_style:
        r.ok("focus", "custom focus style found", "WCAG 2.4.7")
    else:
        r.ok("focus", "browser default focus kept", "WCAG 2.4.7")

    # 9. target size
    small = []
    for s, d in rules:
        if re.search(r"\b(button|a|input|select|\.btn\w*|\[role=.?button)", s):
            for prop in ("height", "min-height", "width", "min-width"):
                m = re.match(r"([\d.]+)px", d.get(prop, ""))
                if m and float(m.group(1)) < 24:
                    small.append("%s %s:%s" % (safe(s, 30), prop, safe(d[prop], 10)))
    if small:
        r.review("target-size", "controls sized under 24px: " + "; ".join(small[:4]), "WCAG 2.5.8")
    else:
        r.ok("target-size", "no controls explicitly sized under 24px (estimate)", "WCAG 2.5.8")

    # 10. motion
    moves = re.search(r"@keyframes|animation\s*:|transition\s*:|scroll-behavior\s*:\s*smooth", css)
    if moves and "prefers-reduced-motion" not in css:
        r.review("reduced-motion", "animations or transitions without a prefers-reduced-motion rule",
                 "WCAG 2.3.3, 2.2.2")
    elif moves:
        r.ok("reduced-motion", "motion respects prefers-reduced-motion", "WCAG 2.3.3")

    # 11. line length
    widths = [(s, d["max-width"]) for s, d in rules if "max-width" in d
              and re.search(r"\b(p|article|main|body|\.?prose|\.?content|\.?container)\b", s)]
    wide = [(s, w) for s, w in widths if re.match(r"([\d.]+)ch", w) and float(re.match(r"([\d.]+)", w).group(1)) > 80]
    wide += [(s, w) for s, w in widths if re.match(r"([\d.]+)px", w) and float(re.match(r"([\d.]+)", w).group(1)) > 900
             and re.search(r"\b(p|article|\.?prose)\b", s)]
    long_paras = sum(1 for n in p.p_lengths if n > 300)
    if wide:
        r.review("measure", "text containers may exceed ~80 characters: " +
                 "; ".join("%s %s" % (safe(s, 30), safe(w, 10)) for s, w in wide[:3]), "WCAG 1.4.8 (AAA, convention)")
    elif long_paras and not widths:
        r.review("measure", "long paragraphs but no max-width found on text containers",
                 "WCAG 1.4.8 (AAA, convention)")
    else:
        r.ok("measure", "no over-wide text measure found (estimate)", "WCAG 1.4.8")

    # 12. placeholder content
    found = [label for pat, label in PLACEHOLDER_TEXT if pat.search(visible)]
    if found:
        r.review("placeholder", "leftover placeholder content: " + ", ".join(found), "hygiene")
    else:
        r.ok("placeholder", "no lorem ipsum, TODO or stock names found", "hygiene")
    brackets = sorted(set(BRACKET_PLACEHOLDER.findall(visible)))
    if brackets:
        r.review("open-placeholders", "content placeholders still to fill: " + ", ".join(safe(b, 20) for b in brackets[:8]),
                 "guide.md")

    # 13. secrets
    hits = [label for pat, label in SECRET_PATTERNS if pat.search(raw + "\n" + css)]
    if hits:
        r.review("secrets", "possible secret in client code: " + ", ".join(hits) +
                 ". Move it server-side and rotate it.", "OWASP Top 10")
    else:
        r.ok("secrets", "no secret patterns found", "OWASP")

    # 14. plan vs build
    if plan:
        plan_hex = {norm_hex(h) for h in re.findall(r"#[0-9a-fA-F]{3,8}\b", plan)} - {None}
        build_hex = {norm_hex(h) for h in re.findall(r"#[0-9a-fA-F]{3,8}\b", css)} - {None}
        neutral = {"#ffffff", "#000000"}
        missing_hex = sorted(plan_hex - build_hex)
        extra_hex = sorted(build_hex - plan_hex - neutral)
        if missing_hex:
            r.review("plan-colours", "planned colours not used: " + ", ".join(missing_hex), "plan check")
        if extra_hex:
            r.review("plan-drift", "colours in build not in plan: " + ", ".join(extra_hex[:8]), "plan check")
        if plan_hex and not missing_hex and not extra_hex:
            r.ok("plan-colours", "build uses exactly the planned colours", "plan check")
        plan_fonts = set()
        for line in plan.splitlines():
            m = re.match(r"\s*-\s*(Body|Display|Heading|UI|Mono|Labels?)\s*(\(optional\))?\s*:\s*([^,\[\]]+)", line, re.I)
            if m and m.group(3).strip() and not m.group(3).strip().startswith("["):
                plan_fonts.add(m.group(3).strip().strip("'\"").lower())
        build_fonts = set()
        for _, d in rules:
            ff = d.get("font-family")
            if ff:
                first = ff.split(",")[0].strip().strip("'\"").lower()
                if first.startswith("var("):
                    v = variables.get(first[4:-1].split(",")[0].strip(), "")
                    first = v.split(",")[0].strip().strip("'\"").lower()
                if first:
                    build_fonts.add(first)
        if plan_fonts:
            nf = sorted(f for f in plan_fonts if not any(f in b or b in f for b in build_fonts))
            if nf:
                r.review("plan-fonts", "planned typefaces not found in CSS: " + ", ".join(safe(x, 30) for x in nf), "plan check")
            else:
                r.ok("plan-fonts", "planned typefaces are used", "plan check")
    return r



NOT_CHECKED = ("accuracy of labels and alt text, keyboard order, contrast over images and in hover or "
               "disabled states, 320px width and 200% zoom, error wording, fit to the subject, server-side security")

STRUCTURE_IDS = {"h1", "heading-order", "landmarks", "img-alt", "img-alt-generic", "control-name",
                 "control-vague", "input-label", "live-region", "states", "placeholder", "open-placeholders"}


def cmd_check(args):
    files = [a for a in args if not a.startswith("--") and a.lower().endswith((".html", ".htm"))]
    css_files = [a for a in args if a.lower().endswith(".css")]
    wire = "--wireframe" in args
    plan = None
    if "--plan" in args:
        plan = read_text(args[args.index("--plan") + 1])
    extra = []
    for c in css_files:
        extra.append(read_text(c))
    if not files:
        print("Give an .html file, e.g. python3 tool.py check index.html")
        return 1
    for fpath in files:
        r = audit_page(fpath, extra, plan)
        items = [it for it in r.items if it["id"] in STRUCTURE_IDS] if wire else r.items
        n = sum(1 for it in items if it["status"] == "REVIEW")
        print("== %s: %d to review, %d pass%s" % (fpath, n, len(items) - n, " (structure only)" if wire else ""))
        for it in items:
            if it["status"] == "REVIEW":
                note = " (fine in a wireframe if labelled as placeholder)" if wire and "placeholder" in it["id"] else ""
                print("REVIEW %s: %s%s [%s]" % (it["id"], it["message"], note, it["ref"]))
    print("Not checked: " + ("priority, flow logic and wording quality (read the screens)" if wire else NOT_CHECKED) + ".")
    return 0


# ---------------------------------------------------------------- wireframe checklist

CHECKS = {
    "all": [
        ("P1", "One main job per screen; one main action stands out", "practitioner"),
        ("P2", "Content order matches the job: what people need first comes first", "practitioner"),
        ("P3", "Screen title says where you are; headings describe sections", "WCAG 2.4.2, 2.4.6"),
        ("P4", "Reading and tab order follow the visual order", "WCAG 1.3.2, 2.4.3"),
        ("P5", "Phone layout drawn, or the layout plainly stacks to one column", "WCAG 1.4.10"),
        ("P6", "Clickable things look clickable without relying on colour; targets at least 24px", "WCAG 1.4.1, 2.5.8"),
        ("C1", "Buttons and links say what happens ('Book a class', not 'Submit' or 'Learn more')", "WCAG 2.4.4"),
        ("C2", "The same action keeps the same name on every screen", "practitioner"),
        ("C3", "Real content or labelled placeholders like [PRICE]; no lorem ipsum, no invented reviews", "practitioner"),
        ("S1", "Where messages and errors appear is drawn", "WCAG 4.1.3"),
    ],
    "form": [
        ("F1", "Every field has a visible label; placeholder text is not a label", "WCAG 3.3.2"),
        ("F2", "Only needed fields; optional ones marked '(optional)'", "GOV.UK patterns"),
        ("F3", "Error design drawn: summary at top plus a message by each field saying how to fix it", "WCAG 3.3.1, 3.3.3"),
        ("F4", "Nothing asked twice", "WCAG 3.3.7"),
        ("F5", "Login works without memory tests or puzzles", "WCAG 3.3.8"),
        ("F6", "Sending, success and server-error states drawn; typed answers are kept on error", "practitioner"),
    ],
    "flow": [
        ("W1", "Progress shown (step 2 of 3, or named steps)", "GOV.UK patterns"),
        ("W2", "Back works without losing answers", "GOV.UK patterns"),
        ("W3", "Check-your-answers screen before paying or anything that can't be undone", "GOV.UK patterns"),
        ("W4", "Confirmation says what happened, what happens next and how to get help", "GOV.UK patterns"),
        ("W5", "Save-and-return or a timeout warning if sessions expire", "WCAG 2.2.1"),
    ],
    "data": [
        ("D1", "States drawn: loading, empty, no results, error with retry", "practitioner"),
        ("D2", "Search and filters are visible and easy to clear", "practitioner"),
        ("D3", "Tables have headers; numbers show units", "WCAG 1.3.1"),
        ("D4", "Common actions easy to reach; delete asks to confirm or can be undone", "practitioner"),
    ],
    "landing": [
        ("L1", "Headline says what this is and who it's for, in plain words", "practitioner"),
        ("L2", "Main button is specific and comes after enough information to decide", "practitioner"),
        ("L3", "Answers: what it is, price or how to find it, what happens after acting", "practitioner"),
        ("L4", "Proof is real or left out: no placeholder logos, ratings or testimonials", "practitioner"),
    ],
}
SCREEN_WORDS = {
    "form": r"form|sign[ -]?up|register|login|log in|checkout|apply|booking|book|survey|contact|field",
    "flow": r"step|wizard|onboarding|flow|checkout|journey",
    "data": r"dashboard|table|list|admin|log\b|inventory|tracker|filter|records|report",
    "landing": r"landing|home ?page|marketing|pricing|launch|hero|website|site",
}


def cmd_checklist(args):
    text = " ".join(args).lower()
    named = [a for a in args if a in CHECKS and a != "all"]
    kinds = named or [k for k, pat in SCREEN_WORDS.items() if re.search(pat, text)] or ["landing"]
    print("Screen types: " + ", ".join(kinds))
    for group in ["all"] + kinds:
        for cid, line, ref in CHECKS[group]:
            print("%s %s [%s]" % (cid, line, ref))
    print("Severity: High = blocks the job or shuts people out; Medium = slows or confuses; Low = polish.")
    print("Report: Severity | Screen | Issue | Check | Fix. Top 3 first, at most 10. No colour or style notes.")
    return 0


# ---------------------------------------------------------------- directions

AXES = ["type", "colour", "density", "layout", "motion", "copy"]
DIRECTIONS = {
    "swiss-grid": ("Swiss grid", "International Typographic Style",
        ["sans", "neutral+signal", "regular", "grid", "none", "factual"],
        ["one grotesque sans, 2-3 weights", "neutrals plus one signal colour", "regular, generous margins",
         "visible grid, asymmetric, left-aligned", "almost none", "factual, short"]),
    "public-service-plain": ("Public-service plain", "public-sector service design",
        ["sans-large", "mono+action", "airy", "single-column", "none", "plain"],
        ["one very legible sans, large body text", "black and white, one action colour, one error colour",
         "airy, one task per screen", "single column, left-aligned, progress shown", "none",
         "plain verbs, no marketing claims"]),
    "book-page": ("Book page", "book and editorial typography",
        ["serif", "paper+ink", "airy", "reading-column", "none", "considered"],
        ["serif body text, generous line height", "near-white paper, dark ink, one muted link colour",
         "airy for text", "one reading column under 75 characters", "none", "full sentences, no slogans"]),
    "tonal-system": ("Tonal system", "tonal colour roles in open design systems",
        ["sans-scale", "tonal", "regular", "layered-surfaces", "tokens", "friendly"],
        ["one sans family on a set type scale", "tones of one colour taken from the subject",
         "regular", "layered surfaces, radius by component size", "short consistent transitions",
         "friendly, direct"]),
    "dense-tool": ("Dense tool", "data-heavy work tools",
        ["sans-compact", "grey+status", "compact", "table-first", "none", "terse"],
        ["compact sans with even-width numbers", "greys; colour only for status", "compact",
         "tables and filters first, sticky headers", "loading feedback only", "terse labels, units shown"]),
    "type-led-poster": ("Type-led poster", "poster typography (taste)",
        ["display", "two-colour", "sparse", "dominant-statement", "one-moment", "confident"],
        ["one oversized headline as the main image", "two colours, high contrast", "sparse",
         "one dominant statement, simple stack below", "one moment on load at most",
         "short, confident, specific"]),
    "subject-vernacular": ("Subject vernacular", "the subject's own materials (taste)",
        ["artefact", "material", "artefact", "artefact", "subject", "practitioner"],
        ["echoes the subject's labels, signs or packaging, kept legible", "colours of the subject's materials",
         "follows the artefact", "borrows a real artefact's layout (menu, ledger, timetable)",
         "only if the subject moves", "the subject's own vocabulary"]),
    "geometric-modernist": ("Geometric modernist", "geometric modernism (taste)",
        ["geometric", "flat-saturated", "regular", "shapes", "interaction", "upbeat"],
        ["geometric sans, strong weight contrast", "a few flat colours, no gradients", "regular",
         "circles, squares and bars as structure", "simple transitions on interaction", "upbeat, plain"]),
}
DEFAULTS = {"forms": ["public-service-plain", "tonal-system"], "reading": ["book-page", "swiss-grid"],
            "data": ["dense-tool", "tonal-system"], "craft": ["subject-vernacular", "type-led-poster"],
            "announcement": ["type-led-poster", "swiss-grid"], "product": ["swiss-grid", "geometric-modernist"],
            "playful": ["geometric-modernist", "subject-vernacular"], "unclear": ["swiss-grid", "public-service-plain"]}
SHAPE_WORDS = {
    "forms": r"sign ?-?up|register|form|apply|application|checkout|onboarding|survey|login|account|step",
    "reading": r"article|blog|essay|docs|documentation|long-read|story|history|newsletter|guide",
    "data": r"dashboard|table|admin|\blog\b|analytics|report|inventory|tracker|crm|filter|records",
    "craft": r"pottery|studio|bakery|cafe|restaurant|garden|farm|workshop|craft|brewery|florist|kiln|handmade|shop",
    "announcement": r"launch|event|festival|conference|announcement|waitlist|coming soon|concert|exhibition",
    "product": r"pricing|saas|\bapp\b|features|plans|software|platform|service",
    "playful": r"kids|children|family|school|game|community|club|toy",
}


def cmd_directions(args):
    text = " ".join(a for a in args if not a.startswith("--")).lower()
    current = None
    if "--plan" in args:
        p = args[args.index("--plan") + 1]
        if os.path.isfile(p):
            used = re.findall(r"used\s+([a-z-]+)", read_text(p))
            current = used[-1] if used else None
    scores = sorted(((len(re.findall(pat, text)), s) for s, pat in SHAPE_WORDS.items()), reverse=True)
    shapes = [s for n, s in scores if n] or ["unclear"]
    picks = [DEFAULTS[shapes[0]][0]]
    second = DEFAULTS[shapes[1]][0] if len(shapes) > 1 else DEFAULTS[shapes[0]][1]
    picks.append(second if second not in picks else DEFAULTS[shapes[0]][1])
    seed = hashlib.sha256(text.encode()).hexdigest()

    def diff(a, b):
        return sum(1 for x, y in zip(DIRECTIONS[a][2], DIRECTIONS[b][2]) if x != y)
    rest = sorted((d for d in DIRECTIONS if d not in picks),
                  key=lambda d: (-min(diff(d, c) for c in picks), hashlib.sha256((d + seed).encode()).hexdigest()))
    picks.append(rest[0])
    if current in DIRECTIONS:
        picks = [current] + [p for p in picks if p != current][:2]
        print("This project already uses %s: offered first, for consistency." % current)
    print("Content looks like: " + ", ".join(shapes[:2]))
    for i, d in enumerate(picks):
        name, source, _, decisions = DIRECTIONS[d]
        print("%d. %s (%s)%s" % (i + 1, name, d, "  <- default" if i == 0 else ""))
        print("   " + " · ".join("%s: %s" % (ax, v) for ax, v in zip(AXES, decisions)))
    return 0


# ---------------------------------------------------------------- plan

STATES = {
    "data": "loading, empty, no results (offer to clear filter), error with retry, filled",
    "form": "default, focus, error per field (name the field and the fix, summary at top), sending, success, server error (keep input)",
    "flow": "progress, back keeps answers, check answers, confirmation with what happens next",
    "page": "not found, offline or service unavailable (if there is a backend)",
}
A11Y = [
    "Text contrast at least 4.5:1; large text and UI edges at least 3:1",
    "Works at 320px wide and 200% zoom without sideways scrolling",
    "html lang set; header, nav, main, footer; one h1; headings in order",
    "Visible label on every field; errors name the field and the fix",
    "Targets at least 24x24px; visible focus; skip link",
    "Status messages announced (aria-live or role=status/alert)",
    "Motion respects prefers-reduced-motion",
    "Buttons and links say what happens; alt text says what the image is for",
]


def ratio(a, b):
    return contrast(hex_to_rgb(a), hex_to_rgb(b))


def nudge(fg, bg, target):
    rgb = hex_to_rgb(fg)
    to = (0, 0, 0) if luminance(hex_to_rgb(bg)) > 0.18 else (255, 255, 255)
    for step in range(1, 101):
        c = "#%02x%02x%02x" % tuple(round(x + (o - x) * step / 100.0) for x, o in zip(rgb, to))
        if ratio(c, bg) >= target:
            return c
    return None


def read_plan(text):
    colours = {m.group(1).lower(): m.group(2).lower() for m in
               re.finditer(r"^\s*-\s*([a-z][\w-]*)\s*:\s*(#[0-9a-fA-F]{3,6})\b", text, re.M)}
    fonts = {}
    for m in re.finditer(r"^\s*-\s*(Body|Display)\s*(?:\(optional\))?\s*:\s*([^\n]+)$", text, re.M | re.I):
        parts = [x.strip() for x in m.group(2).split(",")]
        if parts[0] and not parts[0].startswith("["):
            generic = next((x for x in parts[1:] if x in ("serif", "sans-serif", "monospace")), "sans-serif")
            lic = next((x for x in parts[1:] if x and x not in ("serif", "sans-serif", "monospace")), "")
            fonts[m.group(1).lower()] = (parts[0], lic, generic)
    return colours, fonts


def cmd_plan(args):
    if len(args) < 2 or args[1] not in DIRECTIONS:
        print('Usage: tool.py plan "Project name" <direction> [form flow data page]\nDirections: ' + ", ".join(DIRECTIONS))
        return 1
    name, d = args[0], args[1]
    comps = [c for c in args[2:] if c in STATES] or ["page"]
    out = "design-plan.md"
    if os.path.exists(out):
        with open(out, "a", encoding="utf-8") as f:
            f.write("- %s: new page used %s\n" % (datetime.date.today().isoformat(), d))
        print("design-plan.md already exists: reuse it. Logged this page in its history.")
        return 0
    title, source, _, decisions = DIRECTIONS[d]
    lines = ["# Design plan: " + name, "",
             "## Brief", "- What and who: [one line]", "- Job of this page: [one line]", "",
             "## Direction: %s (from %s)" % (title, source), "- Why it fits: [one line]"]
    lines += ["- %s: %s" % (ax.capitalize(), v) for ax, v in zip(AXES, decisions)]
    lines += ["", "## Colours (4 to 6)", "- ink: #______ (text)", "- ground: #______ (background)",
              "- surface: #______ (panels)", "- accent: #______ (main action)", "- error: #______ (errors)", "",
              "## Fonts", "- Body: [family], [licence], [serif or sans-serif]",
              "- Display (optional): [family], [licence], [serif or sans-serif]", "",
              "## Layout", "Desktop:", "[ASCII sketch]", "Phone:", "[ASCII sketch]", "",
              "## States to build"] + ["- %s: %s" % (c, STATES[c]) for c in comps]
    lines += ["", "## Accessibility"] + ["- " + a for a in A11Y]
    lines += ["", "## Content", "- Use real content. Unknown values stay [N], [DATE], [PRICE]. Never invent numbers or reviews.",
              "", "## History", "- %s: first page used %s" % (datetime.date.today().isoformat(), d), ""]
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("Wrote design-plan.md. Fill the [ ] and #______ parts, then run: python3 tool.py check-plan design-plan.md")
    return 0


def cmd_check_plan(args):
    if not args or not os.path.isfile(args[0]):
        print("Usage: tool.py check-plan design-plan.md")
        return 1
    text = read_text(args[0])
    colours, fonts = read_plan(text)
    todo = len(re.findall(r"#_{3,}|\[(?:one line|ASCII sketch|family|licence)[^\]]*\]", text))
    if todo:
        print("REVIEW %d parts still to fill" % todo)
    for fg, bg, need, use in [("ink", "ground", 4.5, "text"), ("ink", "surface", 4.5, "text on panels"),
                              ("accent", "ground", 3.0, "buttons and large text"), ("error", "ground", 4.5, "error text"),
                              ("#ffffff", "accent", 4.5, "white text on buttons")]:
        a = fg if fg.startswith("#") else colours.get(fg)
        b = colours.get(bg)
        if not a or not b:
            continue
        r = ratio(a, b)
        if r >= need:
            print("PASS   %s on %s %.1f:1 (%s)" % (fg, bg, r, use))
        else:
            fix = nudge(a, b, need) if not fg.startswith("#") else None
            tip = (" -> try %s: %s" % (fg, fix)) if fix else " -> use dark text on the accent, or darken it"
            print("REVIEW %s on %s %.1f:1, needs %.1f (%s)%s" % (fg, bg, r, need, use, tip))
    for role, (fam, lic, _) in fonts.items():
        if not lic:
            print("REVIEW %s font '%s': add its licence" % (role, fam))
    return 0


def cmd_css(args):
    if not args or not os.path.isfile(args[0]):
        print("Usage: tool.py css design-plan.md")
        return 1
    colours, fonts = read_plan(read_text(args[0]))
    if not colours:
        print("/* Fill the colours in design-plan.md first */")
        return 1
    out = [":root {"] + ["  --%s: %s;" % kv for kv in colours.items()]
    out += ['  --font-%s: "%s", %s;' % (r, f, g) for r, (f, _, g) in fonts.items()]
    out += ["}", "*, *::before, *::after { box-sizing: border-box; }",
            "body { margin: 0; color: var(--ink); background: var(--ground); font-family: %s; line-height: 1.5; }"
            % ("var(--font-body)" if "body" in fonts else "system-ui, sans-serif")]
    if "display" in fonts:
        out.append("h1, h2, h3 { font-family: var(--font-display); }")
    out += ["main p, main li { max-width: 70ch; }", "img { max-width: 100%; height: auto; }",
            "a, button, input, select, textarea { min-height: 24px; }",
            ":focus-visible { outline: 3px solid var(--accent, currentColor); outline-offset: 2px; }",
            ".skip-link { position: absolute; left: -9999px; } .skip-link:focus { left: 1rem; top: 1rem; }",
            ".error { color: var(--error, inherit); }",
            "@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; "
            "transition: none !important; scroll-behavior: auto !important; } }"]
    print("\n".join(out))
    return 0


COMMANDS = {"checklist": cmd_checklist, "check": cmd_check, "directions": cmd_directions,
            "plan": cmd_plan, "check-plan": cmd_check_plan, "css": cmd_css}


def main(argv):
    if not argv or argv[0] not in COMMANDS:
        print(__doc__)
        return 0
    try:
        return COMMANDS[argv[0]](argv[1:])
    except (OSError, IndexError, ValueError) as e:
        print("Could not run '%s': %s" % (argv[0], getattr(e, "strerror", None) or e.__class__.__name__))
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
