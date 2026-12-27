"""The incremental-rebuild cache: what counts as "this page is still current".

A build that decides wrongly here fails silently and stays wrong. It writes nothing, reports
"0 days built, 120 unchanged", exits 0, and leaves the site serving the old markup. That is
how a gate checkbox once shipped to the home page and to none of the 120 day pages: the
freshness hash covered the payload only, and editing a template changes no payload at all.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from newsvault import build
from tests.make_fixture import build as make_fixture
from tests.test_substack import _make_db as make_substack_db

PAYLOAD: dict[str, object] = {"day": "2026-08-06", "articles": [{"t": "x"}]}


@pytest.fixture(autouse=True)
def _clear_shell_cache() -> None:
    """`_shell_digest` is cached for the process; a test that repoints it must start clean."""
    build._shell_digest.cache_clear()
    yield
    build._shell_digest.cache_clear()


def test_shell_digest_reads_the_templates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "templates"
    root.mkdir()
    (root / "page.html.j2").write_text("<p>one</p>", encoding="utf-8")
    monkeypatch.setattr(build, "_templates_root", lambda: root)

    first = build._shell_digest()
    build._shell_digest.cache_clear()
    (root / "page.html.j2").write_text("<p>two</p>", encoding="utf-8")

    assert build._shell_digest() != first


def test_shell_digest_notices_a_new_template(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "templates"
    root.mkdir()
    (root / "page.html.j2").write_text("<p>one</p>", encoding="utf-8")
    monkeypatch.setattr(build, "_templates_root", lambda: root)

    first = build._shell_digest()
    build._shell_digest.cache_clear()
    (root / "extra.html.j2").write_text("<p>two</p>", encoding="utf-8")

    assert build._shell_digest() != first


def test_shell_digest_covers_the_version_stamped_into_every_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A release must not leave pages claiming the old version next to a new manifest."""
    root = tmp_path / "templates"
    root.mkdir()
    (root / "page.html.j2").write_text("<p>one</p>", encoding="utf-8")
    monkeypatch.setattr(build, "_templates_root", lambda: root)

    first = build._shell_digest()
    build._shell_digest.cache_clear()
    monkeypatch.setattr(build, "__version__", "99.99.99")

    assert build._shell_digest() != first


def test_digest_is_stable_for_the_same_payload_and_shell() -> None:
    assert build._digest(PAYLOAD) == build._digest(PAYLOAD)
    assert build._digest(PAYLOAD, with_shell=True) == build._digest(PAYLOAD, with_shell=True)


def test_pages_with_html_hash_differently_from_bare_payloads() -> None:
    assert build._digest(PAYLOAD) != build._digest(PAYLOAD, with_shell=True)


def test_a_template_edit_invalidates_pages_that_render_html(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The regression: day, week and entity pages must rebuild when the shell changes."""
    before = build._digest(PAYLOAD, with_shell=True)
    monkeypatch.setattr(build, "_shell_digest", lambda: "deadbeefdeadbeef")

    assert build._digest(PAYLOAD, with_shell=True) != before


def test_a_template_edit_does_not_churn_the_search_shards(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Shards are encrypted JSON with no page around them.

    Rebuilding them on a template edit would rewrite every `.enc` byte in `docs/idx` for a
    change that cannot affect them, turning a markup tweak into a repository-wide diff.
    """
    before = build._digest(PAYLOAD)
    monkeypatch.setattr(build, "_shell_digest", lambda: "deadbeefdeadbeef")

    assert build._digest(PAYLOAD) == before


def _build(out: Path, db: Path) -> build.BuildReport:
    return build.build_site(
        build.BuildOptions(
            db_path=db,
            out_dir=out,
            password="test-password",
            backfill=True,
            use_brief=False,
        )
    )


def test_second_build_skips_everything_then_a_template_edit_rebuilds_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """End to end, against a real fixture database and a real output tree."""
    db = tmp_path / "sample.db"
    make_fixture(db)
    out = tmp_path / "site"

    first = _build(out, db)
    assert first.days_built, "the first build must write something"

    second = _build(out, db)
    assert second.days_built == [], "an unchanged rebuild must write no day pages"
    assert second.days_skipped, "...and must report them as skipped"

    # Now the shell changes, exactly as editing page.html.j2 would.
    build._shell_digest.cache_clear()
    monkeypatch.setattr(build, "_shell_digest", lambda: "0123456789abcdef")
    third = _build(out, db)

    assert sorted(third.days_built) == sorted(second.days_skipped), (
        "every day page must be rewritten when the HTML shell changes"
    )


def test_summary_reports_substack_total_even_when_nothing_is_rewritten(tmp_path: Path) -> None:
    """07/12/2026: dòng tổng kết in số trang vừa ghi, nên các lượt 15:00/17:30/21:15 báo
    "0 bài Substack" dù kho đang có bài và job thu thập vẫn chạy tốt."""
    db = tmp_path / "sample.db"
    make_fixture(db)
    essays = make_substack_db(tmp_path, rows=({}, {}))
    options = build.BuildOptions(
        db_path=db,
        out_dir=tmp_path / "site",
        password="test-password",
        backfill=True,
        use_brief=False,
        substack_db_path=essays,
    )

    assert "2 bài Substack (+2 mới)" in build.build_site(options).summary()
    assert "2 bài Substack (+0 mới)" in build.build_site(options).summary()


def test_summary_flags_days_whose_brief_fell_back() -> None:
    """Brief tụt xuống fallback là sự cố CHẤT LƯỢNG, không phải lỗi build — trước đây
    `brief_source` được ghi lại nhưng không in ra đâu nên dòng tổng kết vẫn đẹp."""
    from newsvault.build import BuildReport

    report = BuildReport()
    report.brief_source = {"2026-08-07": "fallback", "2026-08-08": "fallback"}
    line = report.summary()
    assert "brief fallback 2 ngày" in line
    assert "2026-08-07, 2026-08-08" in line


def test_summary_stays_quiet_when_every_brief_came_from_the_hub() -> None:
    from newsvault.build import BuildReport

    report = BuildReport()
    report.brief_source = {"2026-08-08": "aihub"}
    assert "fallback" not in report.summary()


def test_summary_stays_quiet_when_a_brief_came_from_legacy_gemini() -> None:
    """Cached Gemini briefs were real LLM output, not deterministic fallbacks."""
    from newsvault.build import BuildReport

    report = BuildReport()
    report.brief_source = {"2026-08-08": "gemini"}
    assert "fallback" not in report.summary()


def test_summary_reports_a_provider_issue() -> None:
    from newsvault.build import BuildReport

    report = BuildReport(provider_issues=["AI Hub không trả được brief — đã dùng bản tự sinh thay thế"])
    line = report.summary()

    assert line.startswith("0 ngày dựng, 0 bỏ qua (không đổi)")
    assert "⚠️ AI Hub không trả được brief — đã dùng bản tự sinh thay thế" in line


def test_summary_without_issues_keeps_its_exact_previous_text() -> None:
    from newsvault.build import BuildReport

    assert BuildReport().summary() == (
        "0 ngày dựng, 0 bỏ qua (không đổi), 0 trang thực thể, 0 trang tuần, "
        "0 shard tìm kiếm, 0 video, 0 bài phân tích sâu (+0 mới), 0 báo cáo, "
        "0 bài X, 0 bài Substack (+0 mới), 0 bài indie, 0 bài Facebook, 0 bài Threads"
    )
