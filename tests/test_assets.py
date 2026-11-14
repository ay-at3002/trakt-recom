"""Pins and static checks for the files in static/: vendored hashes, WCAG contrast of the tokens, CSS class coverage."""
import base64
import hashlib
import re
import unittest
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "static"

# Recorded when the files were vendored (docs/product/DECISIONS.md D18). Changing a vendored file means
# re-verifying it upstream and updating the value here and the integrity attribute in index.html.
SHA256 = {
    "alpine.min.js": "358d9afbb1ab5befa2f48061a30776e5bcd7707f410a606ba985f98bc3b1c034",
    "figtree-latin.woff2": "8330490a01c60c196eae00b823de8102275aaa5862e7b76a7af21b8745338928",
    "figtree-latin-ext.woff2": "f153aa07c1b16fbb12391c2512860c97819a0a9fd014f338b2b3f12496479d13",
}


class VendoredFilesTest(unittest.TestCase):
    def test_sha256_pins(self):
        for name, want in SHA256.items():
            self.assertEqual(hashlib.sha256((STATIC / name).read_bytes()).hexdigest(), want, name)

    def test_alpine_matches_the_sri_hash_in_index_html(self):
        html = (STATIC / "index.html").read_text()
        tag = re.search(r'<script[^>]*src="/static/alpine\.min\.js"[^>]*>', html).group(0)
        algo, _, b64 = re.search(r'integrity="(sha384)-([^"]+)"', tag).group(0)[len('integrity="'):-1].partition("-")
        self.assertEqual(algo, "sha384")
        actual = base64.b64encode(hashlib.sha384((STATIC / "alpine.min.js").read_bytes()).digest()).decode()
        self.assertEqual(actual, b64, "alpine.min.js no longer matches the integrity attribute the browser enforces")

    def test_alpine_is_the_pinned_version(self):
        self.assertIn(b"3.14.1", (STATIC / "alpine.min.js").read_bytes())


def luminance(hex_color):
    h = hex_color.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    chan = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in chan]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def theme_tokens():
    css = re.sub(r"/\*.*?\*/", "", (STATIC / "tokens.css").read_text(), flags=re.S)
    blocks = {}
    for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        sel = " ".join(selector.split())
        tokens = {k: v.strip() for k, v in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", body)}
        if sel == ':root, [data-theme="dark"]':
            blocks["dark"] = tokens
        elif sel == '[data-theme="light"]':
            blocks["light"] = tokens
        elif sel == ":root":
            blocks["root"] = tokens
    merged = {t: {**blocks["root"], **blocks[t]} for t in ("dark", "light")}
    return merged


class ContrastTest(unittest.TestCase):
    TEXT_ON_SURFACES = [("--text", 4.5), ("--text-2", 4.5), ("--muted", 4.5), ("--red-text", 4.5)]
    SURFACES = ["--bg", "--surface", "--surface-2"]

    def test_text_tokens_meet_wcag_aa_on_every_surface_in_both_themes(self):
        for theme, tokens in theme_tokens().items():
            for fg, need in self.TEXT_ON_SURFACES:
                for bg in self.SURFACES:
                    got = contrast(tokens[fg], tokens[bg])
                    self.assertGreaterEqual(got, need, f"{theme}: {fg} {tokens[fg]} on {bg} {tokens[bg]} is {got:.2f}:1")

    def test_form_field_borders_meet_the_3_to_1_non_text_minimum(self):
        for theme, tokens in theme_tokens().items():
            for bg in ("--bg", "--surface"):
                got = contrast(tokens["--field-border"], tokens[bg])
                self.assertGreaterEqual(got, 3.0, f"{theme}: --field-border on {bg} is {got:.2f}:1")

    def test_white_on_the_filled_red_button_meets_aa(self):
        tokens = theme_tokens()["dark"]
        self.assertGreaterEqual(contrast("#ffffff", tokens["--red-fill"]), 4.5)

    def test_the_helpers_agree_with_known_values(self):
        self.assertAlmostEqual(contrast("#000000", "#ffffff"), 21.0, places=1)
        self.assertAlmostEqual(contrast("#777777", "#ffffff"), 4.48, places=1)


class ClassCoverageTest(unittest.TestCase):
    # Added at run time by Alpine or the scripts, so they have no rule of their own in style.css.
    # Unstyled hooks found when this test was written (reported to the Frontend team). Remove an entry once the
    # class is styled or dropped; a NEW class without a rule fails the test.
    RUNTIME_ONLY = {"brand-name", "breakdown-note", "crowd", "dlg-link", "hist-x", "insights", "skeleton-bento"}

    def css_classes(self):
        css = re.sub(r"/\*.*?\*/", "", (STATIC / "style.css").read_text(), flags=re.S)
        return set(re.findall(r"\.(-?[_a-zA-Z][\w-]*)", css))

    def test_every_static_class_in_index_html_has_a_rule(self):
        html = (STATIC / "index.html").read_text()
        used = set()
        for value in re.findall(r'(?<![:@\w-])class="([^"]*)"', html):
            used |= {c for c in value.split() if "{" not in c and "$" not in c}
        missing = sorted(used - self.css_classes() - self.RUNTIME_ONLY)
        self.assertEqual(missing, [], f"classes used in index.html with no rule in style.css: {missing}")


if __name__ == "__main__":
    unittest.main()
