"""Small things the demo showed: a doubled word under the pill, and Paint's save question on screen."""
from mirx import sketch, sketch_win


def test_a_part_named_with_its_own_article_is_not_said_twice():
    assert sketch.bare("the fire truck") == "fire truck"            # "Outlining the fire truck.", not "the the"
    assert sketch.bare("a tree") == "tree"
    assert sketch.bare("An  owl") == "owl"
    assert sketch.bare("theodore the bear") == "theodore the bear"   # only a whole leading article goes
    assert sketch.bare("head") == "head"


class _Agent:
    def __init__(self):
        self.owned, self.closed = {}, 0

    def close(self):
        self.closed += 1


def test_quick_close_falls_back_to_the_usual_close_where_it_cannot_end_a_process(monkeypatch):
    monkeypatch.setenv("MIRX_PAINT_QUICK_CLOSE", "1")
    monkeypatch.setattr(sketch_win, "_user32", None)                 # as on a system that is not Windows
    agent = _Agent()
    assert sketch_win.close_paint(agent, None) == "closed"
    assert agent.closed == 1


def test_quick_close_is_never_used_on_a_window_this_agent_did_not_open(monkeypatch):
    monkeypatch.setenv("MIRX_PAINT_QUICK_CLOSE", "1")
    ended = []
    monkeypatch.setattr(sketch_win, "_end_process", ended.append)
    monkeypatch.setattr(sketch_win, "_user32", None)
    agent = _Agent()
    agent.owned = {}                                                 # 4242 is somebody else's window
    assert sketch_win.close_paint(agent, 4242) == "closed"
    assert ended == []
