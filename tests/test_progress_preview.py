import hashlib
import json
import sys
import unittest
from pathlib import Path

from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.build_progress_preview import preview_config


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute("""
            cfg = {enabled=true, story_confirmed=true, build_confirmed="1.0.2.1",
              entries={{id="a", key="0x12345678"}}}
            logs, calls, now = {}, {}, 100
            loading, switching, playing, control, count = false, false, true, true, 0
            os.time = function() return now end
            vh = {
              read_file=function() return "config" end,
              json={decode=function() return cfg end},
              log=function(s) logs[#logs+1]=s end,
              native_id=function() return 123 end,
              on_frame=function(fn) frame=fn end,
              native=function(name, arg)
                calls[#calls+1]=name
                if name == "DLC::GET_IS_LOADING_SCREEN_ACTIVE" then return loading end
                if name == "STREAMING::IS_PLAYER_SWITCH_IN_PROGRESS" then return switching end
                if name == "PLAYER::PLAYER_ID" then return 0 end
                if name == "PLAYER::IS_PLAYER_PLAYING" then return playing end
                if name == "PLAYER::IS_PLAYER_CONTROL_ON" then return control end
                if name == "COLLECTABLE::_COLLECTABLE_GET_NUM_FOUND" then
                  if count == "error" then error("failed") end
                  return count
                end
                error("unexpected native")
              end
            }
        """)

    def start(self):
        self.lua.execute((ROOT / "tools/progress_preview/main.lua").read_text(encoding="utf-8-sig"))

    def test_disabled_and_unconfirmed_never_call_native(self):
        for setting in ['cfg.enabled=false', 'cfg.story_confirmed=false',
                        'cfg.build_confirmed="other"']:
            with self.subTest(setting=setting):
                self.setUp()
                self.lua.execute(setting)
                self.start()
                self.assertEqual(self.lua.eval('#calls'), 0)
                self.assertIsNone(self.lua.eval('frame'))

    def test_loading_and_changes(self):
        self.start()
        self.lua.execute('loading=true; frame()')
        self.assertEqual(self.lua.eval('#calls'), 1)
        self.lua.execute('now=102; loading=false; frame()')
        self.assertIn('count=0 previous=initial', self.lua.eval('logs[#logs]'))
        self.lua.execute('now=104; count=1; frame()')
        self.assertIn('count=1 previous=0', self.lua.eval('logs[#logs]'))
        self.lua.execute('now=106; count="error"; frame()')
        self.assertIn('summary reason=error', self.lua.eval('logs[#logs]'))
        self.assertIn('COLLECTABLE::_COLLECTABLE_GET_NUM_FOUND', self.lua.eval('logs[#logs-1]'))
        previous = self.lua.eval('#calls')
        self.lua.execute('now=108; frame()')
        self.assertEqual(self.lua.eval('#calls'), previous)

    def test_readiness_heartbeat_and_timing(self):
        self.lua.execute('''
            tick=0
            vh.ticks=function() tick=tick+2; return tick end
            vh.on_unload=function(fn) unload=fn end
        ''')
        self.start()
        self.lua.execute('switching=true; frame()')
        self.assertEqual(self.lua.eval('logs[#logs]'), 'progress preview readiness=switching_or_unknown')
        self.lua.execute('now=132; switching=false; playing=false; frame()')
        self.assertIn('summary reason=heartbeat', self.lua.eval('logs[#logs]'))
        self.lua.execute('now=134; playing=true; frame(); unload()')
        self.assertIn('reason=unload', self.lua.eval('logs[#logs]'))
        self.assertIn('mean_ms=2.000', self.lua.eval('logs[#logs]'))

    def test_missing_native_disables(self):
        self.lua.execute('vh.native_id=function() return nil end')
        self.start()
        self.assertIn('native unavailable', self.lua.eval('logs[#logs]'))
        self.assertIsNone(self.lua.eval('frame'))

    def test_opt_in_snapshots_capture_first_and_latest(self):
        self.lua.execute("""
          cfg.capture_snapshots = true
          files = {}
          vh.json.encode = function(record) return record end
          vh.write_file = function(path, record) files[path] = record end
        """)
        self.start()
        self.lua.execute('frame()')
        self.assertEqual(self.lua.eval('files["snapshot_first.json"].values.a'), 0)
        self.lua.execute('now=102; count=1; frame()')
        self.assertEqual(self.lua.eval('files["snapshot_first.json"].values.a'), 0)
        self.assertEqual(self.lua.eval('files["snapshot_latest.json"].values.a'), 1)

    def test_bad_entries_disable_preview(self):
        self.lua.execute('cfg.entries[2]=cfg.entries[1]')
        self.start()
        self.assertIsNone(self.lua.eval('frame'))
        self.assertEqual(self.lua.eval('#calls'), 0)

    def test_builder_requires_matching_data_and_candidates(self):
        data = json.dumps({"g": [["style-magazine"]], "t": [
            ["a", 0, "", "", "", 1, 2, "Magazine"]]}).encode()
        report = {"schema": 1, "build": "1.0.2.1",
                  "input_sha256": {"javimap_data": hashlib.sha256(data).hexdigest()},
                  "entries": [{"marker_id": "a", "group": "style-magazine",
                               "status": "candidate_review", "key": "0x12345678"}]}
        cfg = preview_config(report, data, ["a"])
        self.assertFalse(cfg["enabled"])
        self.assertFalse(cfg["story_confirmed"])
        with self.assertRaises(ValueError):
            preview_config(report, data + b" ", ["a"])
        with self.assertRaises(ValueError):
            preview_config(report, data, ["a", "a"])
