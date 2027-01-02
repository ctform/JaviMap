import unittest
import test_bundled_runtime as bundled


class AuthorityTests(unittest.TestCase):
    def test_manual_ticks_do_not_override_game_state(self):
        fixture = bundled.BundledRuntimeTests()
        fixture.setUp()
        lua = bundled.start(fixture.cfg)
        lua.execute("""
          local id = D.tasks[1].id
          local manual = D.tasks[#D.tasks].id
          assert(S.done[id] and S.done[id] == true)
          S.done[manual] = true
          positive = false
          for i=1,1200 do now=now+33; frame() end
          assert(not D.effective_done(id))
          assert(D.effective_done(manual))
          assert(S.done[id] == true)
          check_counts()
          positive = true
          for i=1,1200 do now=now+33; frame() end
          assert(D.effective_done(id))
          check_counts()
        """)


if __name__ == "__main__":
    unittest.main()
