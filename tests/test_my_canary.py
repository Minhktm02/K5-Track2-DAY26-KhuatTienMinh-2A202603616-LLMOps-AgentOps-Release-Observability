"""Unit tests cho Bonus B1: StickyRouter (canary giữ nguyên bundle theo session)."""

from lab.canary import StickyRouter


def _find_session_in_range(router: StickyRouter, low: int, high: int, prefix: str = "sess") -> str:
    for i in range(10000):
        sid = f"{prefix}-{i}"
        b = router.bucket(sid)
        if low <= b < high:
            return sid
    raise AssertionError(f"Không tìm thấy session có bucket trong [{low}, {high})")


def test_sticky_session_does_not_flip_when_canary_ramps_up():
    """Session mở ở mức 5% (stable) không được đổi sang canary khi tăng tỉ lệ lên 25% hoặc 50%.
    Test này sẽ FAIL nếu assign() bốc thăm lại theo canary_percent ở mỗi lượt.
    """
    router = StickyRouter(salt="logix-test")
    sid = _find_session_in_range(router, 5, 25, prefix="ramp")

    router.set_percent(5)
    assert router.assign(sid) == "stable"

    router.set_percent(25)
    assert router.assign(sid) == "stable"

    router.set_percent(50)
    assert router.assign(sid) == "stable"


def test_abort_drains_canary_sessions_sorted_and_routes_new_to_stable():
    """Khi abort(), trả về danh sách session đang ở canary (đã sắp xếp),
    đưa canary_percent về 0 và mọi session mới đi stable; session cũ giữ nguyên cohort.
    """
    router = StickyRouter(salt="logix-abort")
    router.set_percent(50)

    c1 = _find_session_in_range(router, 0, 50, prefix="z-canary")
    c2 = _find_session_in_range(router, 0, 50, prefix="a-canary")
    s1 = _find_session_in_range(router, 50, 100, prefix="m-stable")

    assert router.assign(c1) == "canary"
    assert router.assign(c2) == "canary"
    assert router.assign(s1) == "stable"

    draining = router.abort()
    assert router.aborted is True
    assert router.canary_percent == 0
    assert draining == sorted([c1, c2])

    # Session đang mở vẫn giữ cohort cũ trong lúc drain
    assert router.assign(c1) == "canary"
    assert router.assign(s1) == "stable"

    # Session mới phải đi stable dù bucket rất nhỏ
    new_sid = _find_session_in_range(router, 0, 5, prefix="after-abort")
    assert router.assign(new_sid) == "stable"


def test_end_session_releases_assignment_for_reuse():
    """Sau khi end_session(), session mới trùng id sẽ được gán lại theo trạng thái hiện tại."""
    router = StickyRouter(salt="logix-end")
    sid = _find_session_in_range(router, 10, 30, prefix="reuse")

    router.set_percent(5)
    assert router.assign(sid) == "stable"

    router.end_session(sid)
    router.set_percent(50)
    assert router.assign(sid) == "canary"
