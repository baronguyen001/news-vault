"""Home-screen icons: iOS ignores the SVG favicon, so the PNGs must ship and be linked."""

import json

from newsvault import render

META = render.SiteMeta(site="Kho tin", version="0", kdf_iterations=1, site_url="")


def _page(kind: str, base: str) -> str:
    return render.render_page(kind=kind, base=base, title="Kho tin", config={}, meta=META)


def test_only_home_shell_links_the_touch_icon() -> None:
    link = '<link rel="apple-touch-icon" sizes="180x180" href="assets/apple-touch-icon.png">'
    assert link in _page("home", "")
    assert "apple-touch-icon" not in _page("day", "../../")


def test_manifest_icons_and_touch_icon_are_copied(tmp_path) -> None:
    render.copy_assets(tmp_path)
    render.write_static(tmp_path, META)
    manifest = json.loads((tmp_path / "manifest.webmanifest").read_text(encoding="utf-8"))
    assert [icon["sizes"] for icon in manifest["icons"]] == ["192x192", "512x512"]
    for name in ["assets/apple-touch-icon.png", *(icon["src"] for icon in manifest["icons"])]:
        assert (tmp_path / name).read_bytes().startswith(b"\x89PNG")
