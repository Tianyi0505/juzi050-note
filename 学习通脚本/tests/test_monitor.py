import copy
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import ExitStack, contextmanager
from pathlib import Path
from unittest.mock import MagicMock, mock_open, patch


SCRIPT_DIR = Path(__file__).resolve().parents[1]
MONITOR_PATH = SCRIPT_DIR / "monitor.py"


def make_notice(identity, title, kind="work", isread="0", reminder=False):
    item = {
        "uuid": identity,
        "title": title,
        "insertTime": "1700000000000",
        "isread": isread,
        "attachment": json.dumps(
            [
                {
                    "att_web": {
                        "url": "https://example.invalid/work/view?id={}".format(identity),
                        "examOrWork": kind,
                    }
                }
            ]
        ),
    }
    if reminder:
        item["extendParam"] = {
            "cparams": json.dumps({"funConfig": {"funTag": 1}})
        }
    return item


class MonitorBehaviorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory(prefix="learning-script-verify-")
        cls.addClassCleanup(cls.temp_dir.cleanup)
        isolated_script_dir = Path(cls.temp_dir.name) / "学习通脚本"
        isolated_script_dir.mkdir()
        isolated_monitor = isolated_script_dir / "monitor.py"
        shutil.copyfile(MONITOR_PATH, isolated_monitor)

        spec = importlib.util.spec_from_file_location(
            "learning_monitor_under_test", str(isolated_monitor)
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("无法加载隔离的 monitor.py 副本")
        monitor = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = monitor
        spec.loader.exec_module(monitor)
        cls.monitor = monitor

    def test_notices_parse_new_accepts_notice_list_and_cursor_shapes(self):
        notices = [{"uuid": "notice-1"}]
        self.assertEqual(
            self.monitor.parse_new({"objs": notices, "lastValue": "cursor-1"}),
            (notices, "cursor-1"),
        )
        self.assertEqual(
            self.monitor.parse_new({"objs": "cursor-2", "notices": notices}),
            (notices, "cursor-2"),
        )

    def test_notices_get_notice_list_accepts_list_wrappers(self):
        notices = [{"uuid": "notice-1"}]
        self.assertEqual(self.monitor.get_notice_list({"notices": notices}), notices)
        self.assertEqual(
            self.monitor.get_notice_list({"notices": {"list": notices}}), notices
        )

    def test_targets_find_target_url_supports_modes_and_fallbacks(self):
        homework = make_notice("homework-mode", "英语作业")
        exam = make_notice("exam-mode", "英语考试", kind="exam")
        homework_url = "https://example.invalid/work/view?id=homework-mode"
        exam_url = "https://example.invalid/work/view?id=exam-mode"
        cases = [
            ("homework", homework, homework_url),
            ("homework", exam, None),
            ("exam", exam, exam_url),
            ("exam", homework, None),
            ("both", homework, homework_url),
            ("any_url", exam, exam_url),
        ]
        for mode, item, expected in cases:
            with self.subTest(mode=mode, identity=item["uuid"]):
                self.assertEqual(
                    self.monitor.find_target_url(item, {"match_mode": mode}),
                    expected,
                )

        homework_list = dict(homework)
        homework_list["attachment"] = json.loads(homework["attachment"])
        self.assertEqual(
            self.monitor.find_target_url(homework_list, {"match_mode": "homework"}),
            homework_url,
        )

        reminder = make_notice("reminder-mode", "作业提醒", reminder=True)
        self.assertIsNone(self.monitor.find_target_url(reminder, {}))
        self.assertEqual(
            self.monitor.find_target_url(reminder, {"exclude_reminders": False}),
            "https://example.invalid/work/view?id=reminder-mode",
        )

        fallback = {
            "attachment": json.dumps(
                [{"att_web": {"url": "https://example.invalid/work/view?id=fallback"}}]
            )
        }
        self.assertEqual(
            self.monitor.find_target_url(fallback, {"match_mode": "homework"}),
            "https://example.invalid/work/view?id=fallback",
        )
        self.assertIsNone(
            self.monitor.find_target_url({"attachment": "not-json"}, {})
        )

    def test_targets_collect_targets_filters_notice_types_and_returns_target(self):
        notices = [
            make_notice("homework-1", "英语作业"),
            make_notice("exam-1", "英语作业", kind="exam"),
            make_notice("reminder-1", "英语作业提醒", reminder=True),
            make_notice("keyword-1", "课程通知"),
            make_notice("read-1", "历史作业", isread="1"),
        ]
        config = {
            "match_mode": "homework",
            "exclude_reminders": True,
            "check_keyword": "作业",
            "only_unread": True,
        }

        self.assertEqual(
            self.monitor.collect_targets(notices, config),
            [
                {
                    "sid": "homework-1",
                    "title": "英语作业",
                    "url": "https://example.invalid/work/view?id=homework-1",
                    "time": 1700000000000.0,
                    "kind": "work",
                }
            ],
        )

    def test_keepalive_parser_extracts_form_fields_without_network(self):
        final_url = "https://example.invalid/work/dowork?workId=work-1"
        html = '''
        <form id="submitForm" action="/mooc-ans/work/addStudentWorkNewWeb?workId=work-1">
          <input id="courseId" value="course-1">
          <input id="classId" value="class-1">
          <input id="knowledgeId" value="knowledge-1">
          <input id="cpi" value="cpi-1">
          <input id="workId" value="work-1">
          <input id="answerId" value="answer-1">
          <input id="standardEnc" value="standard-1">
          <input name="answertype3" value="2">
          <textarea name="answer3">A</textarea>
          <h2 class="mark_title">示例作业</h2>
        </form>
        '''

        task, error = self.monitor._ka_parse(
            html, final_url, {"keepalive_carry_answers": True}
        )

        self.assertEqual(error, "")
        self.assertEqual(task["work_id"], "work-1")
        self.assertEqual(task["answer_id"], "answer-1")
        self.assertEqual(task["title"], "示例作业")
        self.assertEqual(task["qids"], ["3"])
        self.assertEqual(task["fields"]["answerwqbid"], "3,")
        self.assertEqual(task["fields"]["answertype3"], "2")
        self.assertEqual(task["fields"]["answer3"], "A")
        self.assertIn("saveStatus=1", task["post_url"])

    def test_keepalive_parser_rejects_non_work_page(self):
        task, error = self.monitor._ka_parse("", "https://example.invalid/home", {})
        self.assertIsNone(task)
        self.assertIn("未跳转到 doWork 页", error)

    @contextmanager
    def _runtime(self, state=None):
        """所有持久化、网络与浏览器均替换；真实模块也只是临时副本。"""
        if state is None:
            state = {"cursor": "old", "exam_tasks": {"queued": {"phase": "pending"}}}
        with ExitStack() as guards:
            mocks = {}
            for name in ("log", "log_idle", "write_pid", "restore_keepalive", "persist_jar",
                         "save_state", "save_seen", "_save_json", "update_jar_from_response",
                         "_strip_proxy", "_monitor_poll_once", "_process_exam_tasks"):
                mocks[name] = guards.enter_context(patch.object(self.monitor, name))
            mocks["load_state"] = guards.enter_context(
                patch.object(self.monitor, "load_state", return_value=state))
            mocks["load_seen"] = guards.enter_context(
                patch.object(self.monitor, "load_seen", return_value={"kept": None}))
            for name in ("_http_get", "_http_bytes", "_post_json", "_post_meta",
                         "fetch_new", "fetch_list", "do_login", "start_keepalive"):
                mocks[name] = guards.enter_context(patch.object(
                    self.monitor, name, side_effect=AssertionError("离线测试禁止业务副作用")))
            for name in ("urlopen", "build_opener"):
                mocks[name] = guards.enter_context(patch.object(
                    self.monitor.urllib.request, name,
                    side_effect=AssertionError("离线测试禁止联网")))
            guards.enter_context(patch.object(self.monitor, "_JAR", {}))
            guards.enter_context(patch.object(
                self.monitor.webbrowser, "open", side_effect=AssertionError("禁止打开浏览器")))
            yield mocks

    def test_runtime_notification_failure_still_schedules_pending_exams(self):
        cfg = {"refresh_interval": 30, "exam_auto_enter": True}
        for failure in (None, OSError("合成通知故障")):
            with self.subTest(failure=failure), self._runtime() as mocks:
                mocks["_monitor_poll_once"].side_effect = failure
                mocks["_monitor_poll_once"].return_value = False
                with patch.object(self.monitor.time, "sleep", side_effect=KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        self.monitor.run_monitor(cfg)
                mocks["_process_exam_tasks"].assert_called_once_with(
                    mocks["load_state"].return_value, cfg, dry_run=False)
                mocks["persist_jar"].assert_called_once()

    def test_runtime_dry_run_propagates_read_only_and_skips_persistence(self):
        cfg = {"refresh_interval": 30, "exam_auto_enter": True}
        with self._runtime() as mocks:
            before = copy.deepcopy(mocks["load_state"].return_value)
            with patch.object(self.monitor.time, "sleep", side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    self.monitor.run_monitor(cfg, dry_run=True)
            mocks["load_seen"].assert_called_once_with(persist_trim=False)
            for name in ("_monitor_poll_once", "_process_exam_tasks"):
                call = mocks[name].call_args
                self.assertTrue(call.kwargs["dry_run"])
                self.assertTrue(call.args[-1]["_read_only"])
            for name in ("write_pid", "restore_keepalive", "persist_jar", "save_state", "save_seen"):
                mocks[name].assert_not_called()
            self.assertEqual(mocks["load_state"].return_value, before)
        self.assertNotIn("_read_only", cfg)

    def test_runtime_new_once_does_not_consume_notice_progress(self):
        with self._runtime() as mocks:
            mocks["fetch_new"].side_effect = None
            mocks["fetch_new"].return_value = {"status": True, "objs": "new", "notices": []}
            mocks["fetch_list"].side_effect = None
            mocks["fetch_list"].return_value = {"status": True, "notices": []}
            before = copy.deepcopy(mocks["load_state"].return_value)
            self.monitor.do_new_once({"match_mode": "both"})
            mocks["save_state"].assert_not_called()
            mocks["save_seen"].assert_not_called()
            self.assertEqual(mocks["load_state"].return_value, before)

    def test_runtime_seed_preserves_queue_and_never_clears_seen_after_failed_save(self):
        for saved in (True, False):
            with self.subTest(saved=saved), self._runtime() as mocks:
                before = copy.deepcopy(mocks["load_state"].return_value)
                mocks["save_state"].return_value = saved
                self.monitor.do_seed({})
                candidate = mocks["save_state"].call_args.args[0]
                self.assertEqual(candidate["exam_tasks"], before["exam_tasks"])
                self.assertFalse(candidate["initialized"])
                self.assertIsNone(candidate["cursor"])
                self.assertEqual(mocks["load_state"].return_value, before)
                self.assertEqual(mocks["save_seen"].call_count, int(saved))

    def test_runtime_read_only_fetch_never_logs_in_or_saves_session(self):
        for jar, invalid in (({}, False), ({"fixture": "cookie"}, False),
                             ({"fixture": "cookie"}, True)):
            with self.subTest(jar=jar, invalid=invalid), self._runtime() as mocks:
                mocks["_post_meta"].side_effect = None
                payload = {"status": True, "notices": []}
                mocks["_post_meta"].return_value = payload, "{}", 200
                with patch.object(self.monitor, "_JAR", jar), patch.object(
                    self.monitor, "is_session_invalid", return_value=invalid
                ), patch.object(self.monitor, "cookie_expiring", return_value=True) as expiring:
                    result = self.monitor.safe_fetch(
                        "https://notice.chaoxing.com/pc/notice/getNewNotices", "", {"_read_only": True})
                self.assertEqual(result, payload if jar and not invalid else {})
                self.assertEqual(mocks["_post_meta"].call_count, int(bool(jar)))
                mocks["do_login"].assert_not_called()
                mocks["persist_jar"].assert_not_called()
                expiring.assert_not_called()

    def test_runtime_load_seen_can_trim_without_writing_in_preview(self):
        real_load_seen = self.monitor.load_seen
        with self._runtime() as mocks, patch.object(self.monitor, "SEEN_KEEP", 2), patch.object(
            self.monitor.os.path, "exists", return_value=True
        ), patch("builtins.open", mock_open(read_data='{"uuids": ["old", "kept", "new"]}')):
            self.assertEqual(list(real_load_seen(persist_trim=False)), ["kept", "new"])
            mocks["_save_json"].assert_not_called()
            self.assertEqual(list(real_load_seen()), ["kept", "new"])
            mocks["_save_json"].assert_called_once()

    def test_runtime_preview_signal_does_not_save_or_remove_pid(self):
        with self._runtime() as mocks, patch.object(self.monitor.os, "remove") as remove:
            with self.assertRaises(SystemExit) as result:
                self.monitor.handle_sig(2, None, persist=False)
            self.assertEqual(result.exception.code, 0)
            mocks["save_seen"].assert_not_called()
            mocks["persist_jar"].assert_not_called()
            remove.assert_not_called()

    def test_targets_explicit_exam_url_cannot_be_mislabeled_as_work(self):
        item = make_notice("mislabel", "合成通知", kind="work")
        exam_urls = (
            "https://mooc1-api.chaoxing.com/exam-ans/exam/test/examcode/examnotes?examId=1",
            "https://mooc1-api.chaoxing.com/examApi/intoexamorwork?workOrExam=exam",
        )
        item["attachment"] = json.loads(item["attachment"])
        for url in exam_urls:
            item["attachment"][0]["att_web"]["url"] = url
            with self.subTest(url=url):
                self.assertEqual(self.monitor._target_kind(item, url), "exam")
        work_url = "https://mooc1-api.chaoxing.com/examApi/intoexamorwork?workOrExam=work"
        item["attachment"][0]["att_web"]["url"] = work_url
        self.assertEqual(self.monitor._target_kind(item, work_url), "work")

    def test_notice_detail_transport_is_fixed_host_and_never_follows_redirects(self):
        with self._runtime() as mocks:
            response = MagicMock()
            response.read.return_value = b'{"status":true,"msg":{"content":"fixture"}}'
            opener = MagicMock()
            opener.open.return_value.__enter__.return_value = response
            mocks["build_opener"].side_effect = None
            mocks["build_opener"].return_value = opener
            with patch.object(self.monitor, "_JAR", {"auth": "fixture"}):
                result = self.monitor._fetch_notice_detail("synthetic-uuid", {"referer": "https://example.invalid"})
            self.assertEqual(result, {"content": "fixture"})
            request = opener.open.call_args.args[0]
            self.assertEqual(request.full_url,
                "https://notice.chaoxing.com/pc/notice/synthetic-uuid/getNoticeDetail?sendTag=0")
            self.assertEqual(request.get_header("Cookie"), "auth=fixture")
            self.assertIsInstance(mocks["build_opener"].call_args.args[0],
                                  self.monitor._NoticeDetailRedirectHandler)
            with self.assertRaises(ValueError):
                self.monitor._NoticeDetailRedirectHandler().redirect_request(
                    request, None, 302, "Found", {}, "https://example.invalid")
            opener.open.reset_mock()
            for invalid in ("", None, "../bad", "bad?url=evil", "bad/uuid"):
                self.assertEqual(self.monitor._fetch_notice_detail(invalid, {}), {})
            opener.open.assert_not_called()

    def test_entry_rejects_conflicting_initial_identity_before_any_request(self):
        urls = (
            "https://mooc1-api.chaoxing.com/exam-ans/exam/test/examcode/examnotes?examId=2&courseId=7&classId=9",
            "https://mooc1-api.chaoxing.com/examApi/intoexamorwork?workOrExam=exam&taskrefId=2&courseId=7&classId=9",
            "https://mooc1-api.chaoxing.com/exam-ans/exam/test/examcode/examnotes?examId=1&courseId=8&classId=9",
        )
        for url in urls:
            with self.subTest(url=url), self._runtime() as mocks:
                result = self.monitor._exam_entry_flow(
                    {"url": url, "exam_identity": ["1", "7", "9"]}, {}, {})
                self.assertEqual(result, {"phase": "terminal", "reason": "exam_identity_mismatch"})
                mocks["_http_get"].assert_not_called()

    def test_captcha_guard_stops_before_request_or_after_slow_recognition(self):
        for decisions in ((False,), (True, True, False)):
            with self.subTest(decisions=decisions), self._runtime():
                calls = []
                blob = self.monitor._probe_png(320, 160)

                def captcha_call(path, *args):
                    calls.append(path)
                    if path == "get/conf":
                        return {"t": 1700000000000}, ""
                    if path == "get/verification/image":
                        return {"token": "fixture", "imageVerificationVo": {"shadeImage": "image"}}, ""
                    raise AssertionError("截止后不允许提交验证码 check")

                guard = MagicMock(side_effect=decisions)
                with patch.object(self.monitor, "_captcha_call", side_effect=captcha_call), patch.object(
                    self.monitor, "_image_bytes", side_effect=lambda value, ref: blob if value else b""
                ), patch.object(self.monitor, "_save_captcha_image"):
                    result = self.monitor.captcha_solve(
                        {"captchaId": "fixture"}, "https://mooc1-api.chaoxing.com/exam-ans/exam/test/examcode/examnotes",
                        {"captcha_x": 20, "captcha_max_try": 1}, can_verify=guard)
                self.assertEqual(result, "")
                self.assertEqual(calls, [] if len(decisions) == 1 else ["get/conf", "get/verification/image"])
                self.assertEqual(guard.call_count, len(decisions))


if __name__ == "__main__":
    unittest.main()
