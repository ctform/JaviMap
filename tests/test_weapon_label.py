from pathlib import Path
import unittest

from lupa import LuaRuntime


class WeaponLabelTests(unittest.TestCase):
    def test_existing_english_data_uses_new_label(self):
        main = (Path(__file__).resolve().parents[1] / "src/lua/random-event-tracker/main.lua").read_text("utf-8-sig")
        lua = LuaRuntime()
        lua.execute("assert(load(...))", main)
        lua.execute("""
          LOC={}; D={groups={},buckets={},gindex={},bindex={},bucket_groups={},tasks={},labels={},bygroup={},top_areas={},load_doubloon_coordinates=function() end}
          vh={read_file=function(name) if name==nil or name=="data.json" then return "fixture" end end,json={decode=function() return {
            b={{"collectible","Collectibles"}},g={{"unique-weapon",0,"Original",127,"Gun Collection"}},
            u={["unique-weapon"]={how_en="Open Gun Collection"}}
          } end}}
        """ + main[main.index("LOC.GROUP_EN = {"):main.index("}",main.index("LOC.GROUP_EN = {"))+1]
        + main[main.index("local function load_data()"):main.index("  for _, lb in ipairs(data.l")] + """
          end
          load_data()
          assert(D.groups[1].name_en=="Weapon Variants")
          assert(D.groups[1].name=="Original" and D.gindex["unique-weapon"]==1)
          assert(D.guides["unique-weapon"].how_en=="Open Weapon Variants")
        """)
