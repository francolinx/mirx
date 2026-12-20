"""Rung 0c aim: the screen -> ground homography fit (pure Python)."""

from mirx.dota.screen_map import apply_homography, fit_homography, invert, world_to_screen

H = [[2.0, 0.3, -1500.0], [0.1, -2.5, 1100.0], [0.0001, 0.0002, 1.0]]
SRC = [(500, 300), (1100, 300), (800, 200), (800, 600), (600, 500), (1000, 500), (700, 350), (900, 450)]


def test_fit_recovers_a_tilted_camera_homography():
    dst = [apply_homography(H, *s) for s in SRC]
    g = fit_homography(SRC, dst)
    for r in range(3):
        for c in range(3):
            assert abs(g[r][c] - H[r][c]) < 1e-6 * max(1.0, abs(H[r][c]))


def test_world_to_screen_inverts_the_fit():
    dst = [apply_homography(H, *s) for s in SRC]
    g = fit_homography(SRC, dst)
    hero = (1000.0, -2000.0)
    for s, d in zip(SRC, dst):
        assert world_to_screen(g, hero, (hero[0] + d[0], hero[1] + d[1])) == s
    i = invert(H)
    x, y = apply_homography(i, *apply_homography(H, 640, 410))
    assert abs(x - 640) < 1e-6 and abs(y - 410) < 1e-6
