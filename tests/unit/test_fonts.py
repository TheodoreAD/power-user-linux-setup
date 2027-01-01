"""Unit tests for the parts of tasks/fonts.py that don't shell out to gsettings/fc-list or touch
the network: _load_jsonc (and _load_vscode_settings, which delegates to it), the values derived
from [settings.fonts], and the renderer that writes the font into the repo-side configs.

The last of those includes the check that matters most — that the four committed config files
already say what [settings.fonts] declares, so a font change that skips `inv fonts.render-configs`
fails here rather than leaving one application on the old font. See tests/README.md.
"""

import pytest

from tasks import fonts, util
from tasks.fonts import _load_jsonc, _load_vscode_settings


@pytest.fixture
def downloads(monkeypatch, tmp_path):
    """A Linux host with an empty font folder, and a download that writes the address it was given."""
    fetched: list[str] = []

    def fetch(url, target):
        fetched.append(url)
        target.write_text(url, encoding="utf-8")

    monkeypatch.setattr(fonts, "FONTS_DIR", tmp_path / "fonts")
    monkeypatch.setattr(fonts, "_on_windows", lambda: False)
    monkeypatch.setattr(fonts.urllib.request, "urlretrieve", fetch)
    monkeypatch.setattr(util, "DRY_RUN", False)
    return fetched


_DOWNLOAD: util.FontDownload = {"family": "A Font", "url": "https://example.com/pin", "files": ["A[wght].ttf"]}


def test_a_download_is_fetched_once(downloads):
    assert fonts._install_downloads(_DOWNLOAD) == 1
    assert fonts._install_downloads(_DOWNLOAD) == 0
    assert downloads == ["https://example.com/pin/A%5Bwght%5D.ttf"]
    assert [p.name for p in fonts.FONTS_DIR.iterdir()] == ["A[wght].ttf"]


def test_windows_registers_a_file_that_is_there_and_unregistered(downloads, monkeypatch, tmp_path):
    registered: list[str] = []
    monkeypatch.setattr(fonts, "_on_windows", lambda: True)
    monkeypatch.setattr(fonts.windows, "user_fonts_dir", lambda: tmp_path)
    monkeypatch.setattr(fonts.windows, "font_registered", lambda path: path.name in registered)
    monkeypatch.setattr(fonts.windows, "register_font", lambda path: registered.append(path.name))
    (tmp_path / "A[wght].ttf").write_text("there", encoding="utf-8")

    assert fonts._install_downloads(_DOWNLOAD) == 1
    assert registered == ["A[wght].ttf"]
    assert downloads == []


def test_load_jsonc_plain_json():
    assert _load_jsonc('{"a": 1, "b": 2}') == {"a": 1, "b": 2}


def test_load_jsonc_strips_line_comment():
    text = '{\n  // a leading comment\n  "a": 1\n}'
    assert _load_jsonc(text) == {"a": 1}


def test_load_jsonc_strips_trailing_same_line_comment():
    text = '{\n  "a": 1 // trailing comment\n}'
    assert _load_jsonc(text) == {"a": 1}


def test_load_jsonc_ignores_double_slash_inside_string_value():
    assert _load_jsonc('{"url": "https://example.com"}') == {"url": "https://example.com"}


def test_load_jsonc_strips_trailing_comma_before_brace():
    assert _load_jsonc('{"a": 1, "b": 2,}') == {"a": 1, "b": 2}


def test_load_jsonc_strips_trailing_comma_before_bracket():
    assert _load_jsonc('{"a": [1, 2,]}') == {"a": [1, 2]}


def test_load_vscode_settings_missing_file_returns_empty(tmp_path):
    assert _load_vscode_settings(tmp_path / "does-not-exist.json") == {}


def test_load_vscode_settings_empty_file_returns_empty(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("", encoding="utf-8", newline="\n")
    assert _load_vscode_settings(path) == {}


def test_load_vscode_settings_parses_jsonc_with_trailing_comment(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{\n  "editor.fontFamily": "JetBrains Mono" // set by pulse\n}', encoding="utf-8", newline="\n")
    assert _load_vscode_settings(path) == {"editor.fontFamily": "JetBrains Mono"}


# ---------------------------------------------------------------------------
# One place names the font
# ---------------------------------------------------------------------------


def _stub_fonts(monkeypatch, cfg: util.FontsSettings) -> None:
    monkeypatch.setattr(fonts, "_cfg", lambda: cfg)


def test_monospace_is_the_mono_variant_with_the_size_appended(monkeypatch):
    _stub_fonts(
        monkeypatch,
        {
            "family": "Fam",
            "family_mono": "Fam Mono",
            "family_short": "FM",
            "family_mono_short": "FMM",
            "size": 14,
        },
    )

    assert fonts.monospace_font() == "Fam Mono 14"


def test_vscode_font_keys_are_derived_from_the_two_families(monkeypatch):
    _stub_fonts(
        monkeypatch,
        {
            "family": "Fam",
            "family_mono": "Fam Mono",
            "family_short": "FM",
            "family_mono_short": "FMM",
            "size": 14,
        },
    )

    assert fonts.vscode_settings() == {
        "editor.fontFamily": "'Fam', monospace",
        "editor.fontSize": 14,
        "terminal.integrated.fontFamily": "Fam Mono",
        "terminal.integrated.fontSize": 14,
    }


def test_vscode_passthrough_keys_survive_alongside_the_derived_ones(monkeypatch):
    _stub_fonts(
        monkeypatch,
        {
            "family": "Fam",
            "family_mono": "Fam Mono",
            "family_short": "FM",
            "family_mono_short": "FMM",
            "vscode": {"editor.fontLigatures": True},
        },
    )

    assert fonts.vscode_settings()["editor.fontLigatures"] is True
    assert fonts.vscode_settings()["editor.fontSize"] == 12  # the default size, still derived


def test_a_missing_family_raises_rather_than_configuring_an_empty_font(monkeypatch):
    """An empty family renders as the system fallback, which looks exactly like the Nerd Font
    failing to install — a loud failure is the only way to tell those apart."""
    _stub_fonts(monkeypatch, {"size": 12})

    with pytest.raises(RuntimeError, match="family"):
        fonts.monospace_font()


# ---------------------------------------------------------------------------
# Rendering it into the repo-side configs
# ---------------------------------------------------------------------------


def test_render_rewrites_every_rule_it_is_given(monkeypatch):
    _stub_fonts(
        monkeypatch,
        {
            "family": "Fam",
            "family_mono": "Fam Mono",
            "family_short": "FM",
            "family_mono_short": "FMM",
            "size": 14,
        },
    )
    rules = (
        (r'^(config\.font\s*=\s*wezterm\.font\s*")[^"]*(")', r"\g<1>{family_mono}\g<2>"),
        (r"^(config\.font_size\s*=\s*).*$", r"\g<1>{size}.0"),
    )

    out = fonts.render_text('config.font = wezterm.font "Old"\nconfig.font_size = 9.0\n', rules)

    assert out == 'config.font = wezterm.font "Fam Mono"\nconfig.font_size = 14.0\n'


def test_a_rule_matching_nothing_raises(monkeypatch):
    """A silently-skipped substitution leaves the old font in a file this claims to have updated —
    which is how an upstream option rename would slip through unnoticed."""
    _stub_fonts(
        monkeypatch,
        {"family": "Fam", "family_mono": "Fam Mono", "family_short": "FM", "family_mono_short": "FMM"},
    )

    with pytest.raises(RuntimeError, match="matched nothing"):
        fonts.render_text("nothing here\n", ((r"^font = .*$", r"font = {family_mono}"),))


def test_the_committed_configs_match_what_settings_fonts_declares():
    """The whole point of the mechanism: `[settings.fonts]` is the one place the font is named, so
    every repo-side file that names it must already agree. A change to that block without a
    `inv fonts.render-configs` run fails here."""
    stale = [path.name for path, text in fonts.rendered().items() if path.read_text(encoding="utf-8") != text]

    assert not stale, f"run `inv fonts.render-configs` — these no longer match: {stale}"


def test_pycharm_takes_the_abbreviated_family_and_everything_else_the_long_one():
    """The one asymmetry in the render rules, pinned so it is not "simplified" back.

    Every fontconfig consumer (terminator, wezterm) resolves the long family name; the JVM does
    not. Measured 2026-08-30 with PyCharm's own bundled JBR: `new Font("CaskaydiaCove Nerd Font
    Mono", …).getFamily()` returns "Dialog" — the silent fallback — while "CaskaydiaCove NFM"
    returns itself. So the two PyCharm files must render `family_short`/`family_mono_short`, and a
    rule that sends them the long form renders a font PyCharm cannot find and never reports.
    """
    by_file = dict(fonts._RENDERS)
    family_rule = r'(<option name="FONT_FAMILY" value=")[^"]*(")'

    for rel in ("config/pycharm/editor-font.xml", "config/pycharm/terminal-font.xml"):
        templates = [tpl for pat, tpl in by_file[rel] if pat == family_rule]
        assert templates, f"{rel} no longer has a FONT_FAMILY rule"
        assert all("_short}" in tpl for tpl in templates), f"{rel} must render an abbreviated family name"

    for rel in ("config/terminator.conf", "config/wezterm.lua"):
        assert all("_short}" not in tpl for _, tpl in by_file[rel]), f"{rel} is fontconfig — long form"
