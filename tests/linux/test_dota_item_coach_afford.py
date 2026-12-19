"""Item coach: naming what a component builds into is not an affordable claim (Spark fix on main code)."""

from __future__ import annotations

from mirx.dota import item_coach as ic


def test_affordable_about_the_component_while_naming_the_parent_is_accepted():
    # mid phase, next item is blade_of_alacrity (1000); gold 1146; parent Yasha costs 2000
    f = ic.live_facts(700, 1146, ["item_power_treads", "item_magic_wand", "item_dragon_lance"])
    assert f["next_item"] == "blade_of_alacrity"
    ok, bad = ic.validate_item_tip("You can afford Blade of Alacrity; it builds into Yasha.", f)
    assert ok, bad
    # the affordable claim below the component's own cost is still rejected
    f2 = ic.live_facts(700, 500, ["item_power_treads", "item_magic_wand", "item_dragon_lance"])
    ok2, bad2 = ic.validate_item_tip("You can afford Blade of Alacrity; it builds into Yasha.", f2)
    assert not ok2 and any("affordable below cost" in b for b in bad2)
