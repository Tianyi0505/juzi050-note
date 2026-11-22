# -*- coding: utf-8 -*-
"""考试时间、队列和调度的离线契约测试；不读取真实凭据、不联网、不写日志。"""

import copy
import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import ExitStack, contextmanager
from datetime import datetime
from pathlib import Path
from unittest.mock import patch


SCRIPT_DIR = Path(__file__).resolve().parents[1]
MONITOR_PATH = SCRIPT_DIR / "monitor.py"
EXAM_URL = (
    "https://mooc1-api.chaoxing.com/exam-ans/exam/test/examcode/examnotes"
)
NOTICE_TEXT = (
    "课程名称：测试课程\r考试名称：合成考试\r"
    "开始时间：2023-11-15 06:13\r结束时间：2023-11-15 06:43\r"
    "考试时长：30分钟"
)
NOTICE_WINDOW = (1699999980.0, 1700001780.0)
SCHEDULER_NOW = 1700000000.0


class _AwareTimestampOnlyDateTime(datetime):
    """让测试在任意机器时区下都能发现对本地时区的隐式依赖。"""

    def timestamp(self):
        if self.tzinfo is None:
            raise AssertionError("无 offset 的考试时间必须显式绑定 UTC+8")
        return super().timestamp()


class ExamEntryPureFunctionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guards = ExitStack()
        cls.addClassCleanup(cls.guards.close)
        blocked = AssertionError("纯函数离线测试禁止网络")
        for target in (
            "urllib.request.urlopen",
            "socket.create_connection",
            "socket.socket",
        ):
            cls.guards.enter_context(patch(target, side_effect=blocked))

        cls.temp_dir = tempfile.TemporaryDirectory(prefix="exam-entry-test-")
        cls.addClassCleanup(cls.temp_dir.cleanup)
        isolated_dir = Path(cls.temp_dir.name) / "学习通脚本"
        isolated_dir.mkdir()
        isolated_monitor = isolated_dir / "monitor.py"
        shutil.copyfile(MONITOR_PATH, isolated_monitor)
        spec = importlib.util.spec_from_file_location(
            "monitor_exam_entry_under_test", str(isolated_monitor)
        )
        if spec is None or spec.loader is None:
            raise RuntimeError("无法加载隔离的 monitor.py 副本")
        cls.monitor = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = cls.monitor
        cls.addClassCleanup(sys.modules.pop, spec.name, None)
        spec.loader.exec_module(cls.monitor)

        # BASE_DIR 及 .env 回退目录均位于系统临时目录，不碰真实状态与凭据。
        for name in ("log", "log_idle"):
            cls.guards.enter_context(
                patch.object(
                    cls.monitor,
                    name,
                    side_effect=AssertionError("纯函数离线测试禁止日志"),
                )
            )

    def test_timestamp_accepts_epoch_seconds_and_milliseconds(self):
        for value in (
            1700000000,
            1700000000.0,
            "1700000000",
            1700000000000,
            1700000000000.0,
            "1700000000000",
        ):
            with self.subTest(value=value):
                result = self.monitor._exam_timestamp(value)
                self.assertIsInstance(result, float)
                self.assertEqual(result, 1700000000.0)

    def test_timestamp_respects_explicit_iso_offsets(self):
        for value in (
            "2023-11-14T22:13:20Z",
            "2023-11-14T22:13:20+00:00",
            "2023-11-15T06:13:20+08:00",
            "2023-11-14T17:13:20-05:00",
        ):
            with self.subTest(value=value):
                self.assertEqual(self.monitor._exam_timestamp(value), 1700000000.0)

    def test_timestamp_naive_seconds_use_fixed_utc_plus_eight(self):
        self.assertEqual(
            self.monitor._exam_timestamp("2023-11-15 06:13:20"), 1700000000.0
        )

    def test_timestamp_naive_minutes_use_fixed_utc_plus_eight(self):
        self.assertEqual(
            self.monitor._exam_timestamp("2023-11-15 06:13"), 1699999980.0
        )

    def test_timestamp_does_not_use_machine_local_timezone(self):
        with patch.object(self.monitor, "datetime", _AwareTimestampOnlyDateTime):
            self.assertEqual(
                self.monitor._exam_timestamp("2023-11-15 06:13:20"), 1700000000.0
            )

    def test_timestamp_rejects_bool_nonfinite_and_invalid_values(self):
        for value in (
            True,
            False,
            None,
            "",
            "not-a-time",
            "2023-02-30 12:00:00",
            float("nan"),
            float("inf"),
            -float("inf"),
            "NaN",
            "Infinity",
            "-Infinity",
        ):
            with self.subTest(value=value):
                self.assertIsNone(self.monitor._exam_timestamp(value))

    def test_timestamp_does_not_mutate_invalid_container_input(self):
        for value in ({"start": "2023-11-15 06:13:20"}, [1700000000]):
            original = copy.deepcopy(value)
            with self.subTest(value=value):
                self.assertIsNone(self.monitor._exam_timestamp(value))
                self.assertEqual(value, original)

    def test_notice_window_accepts_month_day_range_like_real_chaoxing_notice(self):
        """学习通真实下发：只有月-日，秒齐全，正文与 rtf_content 一致。"""
        content = (
            "试卷名称：第四章 单元测验\r考试时间：11-20 09:03:20 至 11-20 09:35:23\r"
            "答题时长：30分钟\r考试过程中如果出现页面卡死、题目空白情况，请尝试切换网络或退出重新进入考试"
        )
        detail = {
            "content": content,
            "rtf_content": "<p>{}</p>".format(content.replace("\r", "</p><p>")),
            "sendTime": "2026-11-20 09:04:01",
        }
        self.assertEqual(
            self.monitor._exam_notice_window(detail),
            (1795136600.0, 1795138523.0),  # 2026-11-20 09:03:20 ~ 09:35:23 UTC+8
        )

    def test_notice_window_month_day_range_uses_full_year_when_present(self):
        detail = {
            "content": "考试时间：2023-11-15 06:13:20 至 2023-11-15 06:43:50",
            "sendTime": "2023-11-15 06:00:00",
        }
        self.assertEqual(
            self.monitor._exam_notice_window(detail), (1700000000.0, 1700001830.0)
        )

    def test_notice_window_month_day_range_rolls_over_new_year(self):
        detail = {
            "content": "考试时间：01-03 09:00 至 01-03 10:00",
            "sendTime": "2026-12-30 10:00:00",
        }
        self.assertEqual(
            self.monitor._exam_notice_window(detail),
            (1798938000.0, 1798941600.0),  # 2027-01-03 09:00 ~ 10:00 UTC+8
        )

    def test_notice_window_month_day_range_requires_send_time(self):
        detail = {"content": "考试时间：11-20 09:03:20 至 11-20 09:35:23"}
        self.assertEqual(self.monitor._exam_notice_window(detail), (None, None))

    def test_notice_window_rejects_conflicting_range_paragraphs(self):
        detail = {
            "content": (
                "考试时间：11-20 09:03:20 至 11-20 09:35:23\r"
                "考试时间：11-20 10:03:20 至 11-20 10:35:23"
            ),
            "sendTime": "2026-11-20 09:04:01",
        }
        self.assertEqual(self.monitor._exam_notice_window(detail), (None, None))

    def test_notice_window_accepts_cr_separated_raw_notice(self):
        self.assertEqual(
            self.monitor._exam_notice_window({"content": NOTICE_TEXT}), NOTICE_WINDOW
        )

    def test_notice_window_accepts_successful_msg_response(self):
        detail = {"status": True, "msg": {"content": NOTICE_TEXT}}
        self.assertEqual(self.monitor._exam_notice_window(detail), NOTICE_WINDOW)

    def test_notice_window_rejects_failed_response_even_with_valid_body(self):
        detail = {
            "status": False,
            "msg": {"content": NOTICE_TEXT},
            "content": NOTICE_TEXT,
        }
        self.assertEqual(self.monitor._exam_notice_window(detail), (None, None))

    def test_notice_window_accepts_only_explicit_start_and_end_aliases(self):
        for start_label in ("开始时间", "开考时间"):
            for end_label in ("结束时间", "截止时间"):
                detail = {
                    "content": "{}：2023-11-15 06:13\r{}：2023-11-15 06:43".format(
                        start_label, end_label
                    )
                }
                with self.subTest(start=start_label, end=end_label):
                    self.assertEqual(
                        self.monitor._exam_notice_window(detail), NOTICE_WINDOW
                    )

    def test_notice_window_accepts_html_paragraphs_and_optional_seconds(self):
        detail = {
            "rtf_content": (
                "<p>课程名称：测试课程</p><p>考试名称：合成考试</p>"
                "<p>开始时间：2023-11-15 06:13:20</p>"
                "<p>结束时间：2023-11-15 06:43:50</p><p>考试时长：30分钟</p>"
            )
        }
        self.assertEqual(
            self.monitor._exam_notice_window(detail), (1700000000.0, 1700001830.0)
        )

    def test_notice_window_accepts_agreeing_content_and_rtf_content(self):
        detail = {
            "content": NOTICE_TEXT,
            "rtf_content": "".join(
                "<p>{}</p>".format(line) for line in NOTICE_TEXT.split("\r")
            ),
        }
        self.assertEqual(self.monitor._exam_notice_window(detail), NOTICE_WINDOW)

    def test_notice_window_unescapes_colons_and_date_entities(self):
        detail = {
            "rtf_content": (
                "<p>开始时间&#65306;2023&#45;11&#45;15&#32;06&#58;13</p>"
                "<p>截止时间&colon;2023&#45;11&#45;15&#32;06&#58;43</p>"
            )
        }
        self.assertEqual(self.monitor._exam_notice_window(detail), NOTICE_WINDOW)

    def test_notice_window_rejects_conflicting_plain_and_html_times(self):
        for html_start, html_end in (
            ("06:12", "06:43"),
            ("06:13", "06:44"),
            ("06:12", "06:44"),
        ):
            detail = {
                "content": NOTICE_TEXT,
                "rtf_content": (
                    "<p>开始时间：2023-11-15 {}</p>"
                    "<p>结束时间：2023-11-15 {}</p>"
                ).format(html_start, html_end),
            }
            with self.subTest(start=html_start, end=html_end):
                self.assertEqual(self.monitor._exam_notice_window(detail), (None, None))

    def test_notice_window_rejects_missing_start_or_end(self):
        for text in (
            "开始时间：2023-11-15 06:13\r考试时长：30分钟",
            "结束时间：2023-11-15 06:43",
            "课程名称：测试课程\r考试名称：合成考试",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    self.monitor._exam_notice_window({"content": text}), (None, None)
                )

    def test_notice_window_rejects_incomplete_dates_without_guessing_year(self):
        for start, end in (
            ("11-15 06:13", "11-15 06:43"),
            ("2023-11-15 06:13", "11-15 06:43"),
            ("11-15 06:13", "2023-11-15 06:43"),
            ("2023-11-15", "2023-11-15 06:43"),
            ("2023-11-15 06:13", "2023-11-15"),
        ):
            detail = {"content": "开始时间：{}\r结束时间：{}".format(start, end)}
            with self.subTest(start=start, end=end):
                self.assertEqual(self.monitor._exam_notice_window(detail), (None, None))

    def test_notice_window_rejects_invalid_calendar_dates_and_clock_times(self):
        for start, end in (
            ("2023-02-30 06:13", "2023-03-01 06:43"),
            ("2023-11-15 06:13", "2023-11-31 06:43"),
            ("2023-11-15 25:13", "2023-11-16 06:43"),
            ("2023-11-15 06:13", "2023-11-15 06:99"),
        ):
            detail = {"content": "开始时间：{}\r结束时间：{}".format(start, end)}
            with self.subTest(start=start, end=end):
                self.assertEqual(self.monitor._exam_notice_window(detail), (None, None))

    def test_notice_window_rejects_dates_without_supported_labels(self):
        for text in (
            "2023-11-15 06:13 至 2023-11-15 06:43",
            "发布时间：2023-11-15 06:13\r更新时间：2023-11-15 06:43",
            "考试开始：2023-11-15 06:13\r考试结束：2023-11-15 06:43",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    self.monitor._exam_notice_window({"content": text}), (None, None)
                )

    def test_notice_window_never_uses_publication_or_attachment_times_as_deadline(self):
        metadata = {
            "completeTime": 1700001780000,
            "sendTime": 1699999980000,
            "insertTime": 1699999980000,
            "attachment": json.dumps(
                [{"att_web": {"content": "2023-11-15 06:43", "examOrWork": "exam"}}]
            ),
        }
        for body in (
            "课程名称：测试课程\r考试名称：合成考试",
            "开始时间：2023-11-15 06:13\r考试时长：30分钟",
        ):
            with self.subTest(body=body):
                self.assertEqual(
                    self.monitor._exam_notice_window(dict(metadata, content=body)),
                    (None, None),
                )
        self.assertEqual(
            self.monitor._exam_notice_window(dict(metadata, content=NOTICE_TEXT)),
            NOTICE_WINDOW,
        )

    def test_notice_window_does_not_mutate_wrapped_notice(self):
        detail = {
            "status": True,
            "msg": {
                "content": NOTICE_TEXT,
                "attachment": [{"att_web": {"content": "发布时间"}}],
            },
        }
        original = copy.deepcopy(detail)
        self.assertEqual(self.monitor._exam_notice_window(detail), NOTICE_WINDOW)
        self.assertEqual(detail, original)

    def test_notice_window_rejects_invalid_response_shapes(self):
        for detail in (None, [], NOTICE_TEXT, {}, {"status": True, "msg": NOTICE_TEXT}):
            with self.subTest(detail=detail):
                self.assertEqual(self.monitor._exam_notice_window(detail), (None, None))

    def test_window_exactly_sixty_minutes_is_waiting(self):
        now = 1700000000.0
        self.assertEqual(
            self.monitor._exam_window_state(now - 1, now + 3600, now), "waiting"
        )

    def test_window_fractionally_below_sixty_minutes_is_eligible(self):
        now = 1700000000.0
        self.assertEqual(
            self.monitor._exam_window_state(now - 1, now + 3599.999, now),
            "eligible",
        )

    def test_window_deadline_now_or_in_the_past_is_expired(self):
        now = 1700000000.0
        for end in (now, now - 0.001, now - 60):
            with self.subTest(end=end):
                self.assertEqual(
                    self.monitor._exam_window_state(now - 3600, end, now),
                    "expired",
                )

    def test_window_not_started_even_when_deadline_is_close(self):
        now = 1700000000.0
        self.assertEqual(
            self.monitor._exam_window_state(now + 0.001, now + 1800, now),
            "not_started",
        )

    def test_window_start_equal_to_now_is_eligible(self):
        now = 1700000000.0
        self.assertEqual(
            self.monitor._exam_window_state(now, now + 1800, now), "eligible"
        )

    def test_window_more_than_sixty_minutes_is_waiting(self):
        now = 1700000000.0
        self.assertEqual(
            self.monitor._exam_window_state(now - 1, now + 3600.001, now),
            "waiting",
        )

    def test_window_custom_minutes_keep_the_strict_boundary(self):
        now = 1700000000.0
        for remaining, expected in ((900, "waiting"), (899.999, "eligible")):
            with self.subTest(remaining=remaining):
                self.assertEqual(
                    self.monitor._exam_window_state(
                        now - 1, now + remaining, now, window_minutes=15
                    ),
                    expected,
                )

    def test_window_configuration_over_sixty_minutes_cannot_widen_entry_window(self):
        now = SCHEDULER_NOW
        for minutes in (60.001, 90, 120):
            with self.subTest(minutes=minutes):
                for remaining in (3600, 5400):
                    self.assertEqual(
                        self.monitor._exam_window_state(
                            now - 60, now + remaining, now, window_minutes=minutes
                        ),
                        "waiting",
                    )
                self.assertEqual(
                    self.monitor._exam_window_state(
                        now - 60, now + 3599.999, now, window_minutes=minutes
                    ),
                    "eligible",
                )

    def test_window_invalid_times_or_order_are_unknown(self):
        now = 1700000000.0
        cases = [
            (None, now + 60, now),
            (now - 1, None, now),
            (now - 1, now + 60, None),
            ("bad", now + 60, now),
            (now - 1, "bad", now),
            (now - 1, now + 60, "bad"),
            (True, now + 60, now),
            (now + 60, now + 60, now),
            (now + 61, now + 60, now),
            (now - 1, now - 1, now),
        ]
        for value in (float("nan"), float("inf"), -float("inf")):
            cases.extend(
                (
                    (value, now + 60, now),
                    (now - 1, value, now),
                    (now - 1, now + 60, value),
                )
            )
        for start, end, current in cases:
            with self.subTest(start=start, end=end, now=current):
                self.assertEqual(
                    self.monitor._exam_window_state(start, end, current),
                    "unknown",
                )

    def test_window_invalid_minutes_are_unknown(self):
        now = 1700000000.0
        for minutes in (0, -1, None, "bad", float("nan"), float("inf")):
            with self.subTest(minutes=minutes):
                self.assertEqual(
                    self.monitor._exam_window_state(
                        now - 1, now + 60, now, window_minutes=minutes
                    ),
                    "unknown",
                )

    def test_task_key_ignores_sid_parameter_order_and_tracking_parameters(self):
        first = EXAM_URL + "?examId=42&courseId=7&classId=9&cpi=11&source=notice"
        second = EXAM_URL + "?cpi=11&classId=9&courseId=7&examId=42&_t=123"
        self.assertEqual(
            self.monitor._exam_task_key(first, sid="notice-1"),
            self.monitor._exam_task_key(second, sid="notice-2"),
        )

    def test_task_key_distinguishes_all_four_identity_fields(self):
        params = {"examId": "42", "courseId": "7", "classId": "9", "cpi": "11"}
        original = EXAM_URL + "?" + "&".join(
            "{}={}".format(key, value) for key, value in params.items()
        )
        original_key = self.monitor._exam_task_key(original)
        for field in params:
            changed = dict(params, **{field: "999"})
            url = EXAM_URL + "?" + "&".join(
                "{}={}".format(key, value) for key, value in changed.items()
            )
            with self.subTest(field=field):
                self.assertNotEqual(self.monitor._exam_task_key(url), original_key)
        self.assertEqual(
            params, {"examId": "42", "courseId": "7", "classId": "9", "cpi": "11"}
        )

    def test_task_key_falls_back_to_sid_for_incomplete_metadata(self):
        first = EXAM_URL + "?examId=42"
        second = EXAM_URL + "?examId=42&courseId=7&classId=9&trace=changed"
        key = self.monitor._exam_task_key(first, sid="notice-1")
        self.assertTrue(key)
        self.assertEqual(key, self.monitor._exam_task_key(second, sid="notice-1"))
        self.assertNotEqual(key, self.monitor._exam_task_key(first, sid="notice-2"))

    def test_task_key_without_sid_has_stable_url_fallback(self):
        first = EXAM_URL + "?examId=42"
        second = EXAM_URL + "?examId=43"
        key = self.monitor._exam_task_key(first)
        self.assertTrue(key)
        self.assertEqual(key, self.monitor._exam_task_key(first))
        self.assertNotEqual(key, self.monitor._exam_task_key(second))

    def test_commit_saves_before_replacing_state_and_does_not_mutate_candidate(self):
        state = {
            "cursor": "old-cursor",
            "latest_time": 1700000000000.0,
            "legacy": True,
            "exam_tasks": {},
        }
        candidate = {
            "cursor": "new-cursor",
            "latest_time": 1700000001000.0,
            "exam_tasks": {"exam-1": {"phase": "pending", "next_check": 1700000001.0}},
        }
        original = copy.deepcopy(state)
        candidate_before = copy.deepcopy(candidate)

        def persist(value):
            self.assertIs(value, candidate)
            self.assertEqual(state, original)
            return True

        with patch.object(self.monitor, "save_state", side_effect=persist) as save:
            self.assertIs(self.monitor._commit_monitor_state(state, candidate), True)
        save.assert_called_once_with(candidate)
        self.assertEqual(state, candidate_before)
        self.assertEqual(candidate, candidate_before)
        self.assertNotIn("legacy", state)

    def test_commit_failed_save_preserves_both_inputs_and_nested_tasks(self):
        tasks = {"exam-1": {"phase": "pending", "next_check": 1700000000.0}}
        state = {"cursor": "old-cursor", "exam_tasks": tasks}
        candidate = copy.deepcopy(state)
        candidate["cursor"] = "new-cursor"
        candidate["exam_tasks"]["exam-1"]["phase"] = "entering"
        original = copy.deepcopy(state)
        candidate_before = copy.deepcopy(candidate)
        with patch.object(self.monitor, "save_state", return_value=False) as save:
            self.assertIs(self.monitor._commit_monitor_state(state, candidate), False)
        save.assert_called_once_with(candidate)
        self.assertEqual(state, original)
        self.assertIs(state["exam_tasks"], tasks)
        self.assertEqual(candidate, candidate_before)

    @staticmethod
    def _make_exam_target(number="1", **changes):
        number = str(number)
        target = {
            "kind": "exam",
            "sid": "synthetic-notice-" + number,
            "notice_id": "synthetic-detail-" + number,
            "title": "合成考试" + number,
            "url": EXAM_URL + "?examId={}&courseId=7&classId=9&cpi=11".format(number),
            "exam_identity": [number, "7", "9"],
        }
        target.update(changes)
        return target

    def _make_exam_state(self, count=1, phase="pending", next_check=0):
        tasks = {}
        for number in range(1, count + 1):
            task = self._make_exam_target(number)
            task.pop("kind")
            task.update(phase=phase, next_check=next_check)
            tasks["synthetic-task-" + str(number)] = task
        return {"cursor": "synthetic-cursor", "initialized": True, "exam_tasks": tasks}

    @contextmanager
    def _mock_exam_scheduler(self, window=None, outcome=None, save_result=True):
        if window is None:
            window = (SCHEDULER_NOW - 60, SCHEDULER_NOW + 1800)
        if outcome is None:
            outcome = {"phase": "checked", "reason": "synthetic_checked"}
        detail = {"status": True, "msg": {"content": NOTICE_TEXT}}
        saved = []

        def persist(candidate):
            saved.append(copy.deepcopy(candidate))
            return save_result

        with ExitStack() as guards:
            mocks = {
                "detail": detail,
                "saved": saved,
                "cfg": {
                    "exam_auto_enter": True,
                    "exam_entry_window_minutes": 60,
                    "max_open_per_cycle": 5,
                },
            }
            for name, kwargs in (
                ("_fetch_notice_detail", {"return_value": detail}),
                ("_exam_notice_window", {"return_value": window}),
                ("_exam_entry_flow", {"return_value": outcome}),
                ("save_state", {"side_effect": persist}),
                ("log", {}),
                ("log_idle", {}),
            ):
                mocks[name] = guards.enter_context(
                    patch.object(self.monitor, name, **kwargs)
                )
            guards.enter_context(
                patch.object(self.monitor.time, "time", return_value=SCHEDULER_NOW)
            )
            browser = guards.enter_context(
                patch.object(
                    self.monitor.webbrowser,
                    "open",
                    side_effect=AssertionError("调度测试禁止打开真实浏览器"),
                )
            )
            yield mocks
            browser.assert_not_called()

    def test_queue_only_accepts_exam_and_preserves_fields_without_mutating_inputs(self):
        tasks = {"existing": {"phase": "checked", "metadata": {"kept": True}}}
        exam = self._make_exam_target()
        without_kind = self._make_exam_target("3")
        without_kind.pop("kind")
        targets = [exam, self._make_exam_target("2", kind="work"), without_kind]
        original_tasks, original_targets = copy.deepcopy((tasks, targets))
        queued = self.monitor._queue_exam_targets(tasks, targets)
        self.assertIsNot(queued, tasks)
        self.assertEqual(len(queued), 2)
        self.assertEqual(queued["existing"], tasks["existing"])
        task = next(value for key, value in queued.items() if key != "existing")
        self.assertEqual(task["phase"], "pending")
        self.assertEqual(task["next_check"], 0)
        for field in ("sid", "title", "url", "notice_id", "exam_identity"):
            with self.subTest(field=field):
                self.assertEqual(task[field], exam[field])
        self.assertEqual(tasks, original_tasks)
        self.assertEqual(targets, original_targets)

    def test_queue_identity_triple_merges_different_sid_and_url_fallbacks(self):
        first = self._make_exam_target(
            "1", exam_identity=["42", "7", "9"], url=EXAM_URL + "?examId=42"
        )
        second = self._make_exam_target(
            "2",
            exam_identity=("42", "7", "9"),
            url=EXAM_URL + "?examId=42&source=second-notice",
        )
        queued = self.monitor._queue_exam_targets({}, [first, second])
        self.assertEqual(len(queued), 1)

    def test_queue_falls_back_to_normalized_url_identity_when_triple_is_missing(self):
        first = self._make_exam_target("1")
        first.pop("exam_identity")
        second = self._make_exam_target(
            "2", url=EXAM_URL + "?cpi=11&classId=9&courseId=7&examId=1&trace=changed"
        )
        second.pop("exam_identity")
        self.assertEqual(
            len(self.monitor._queue_exam_targets({}, [first, second])), 1
        )

    def test_queue_incomplete_identity_merges_same_url_across_different_sids(self):
        first_url = EXAM_URL + "?examId=42&courseId=7"
        for second_url in (first_url, EXAM_URL + "?courseId=7&examId=42"):
            first = self._make_exam_target("1", url=first_url)
            second = self._make_exam_target("2", url=second_url)
            first.pop("exam_identity")
            second.pop("exam_identity")
            targets = [first, second]
            original = copy.deepcopy(targets)
            with self.subTest(second_url=second_url):
                queued = self.monitor._queue_exam_targets({}, targets)
                self.assertEqual(len(queued), 1)
                self.assertEqual(next(iter(queued.values()))["phase"], "pending")
                self.assertEqual(targets, original)

    def test_queue_same_url_matches_legacy_notice_key_without_creating_new_task(self):
        first_url = EXAM_URL + "?examId=42&courseId=7"
        for phase in ("pending", "checked", "entering"):
            for second_url in (first_url, EXAM_URL + "?courseId=7&examId=42"):
                legacy = self._make_exam_target("1", url=first_url)
                legacy.pop("kind")
                legacy.pop("exam_identity")
                legacy.update(phase=phase, next_check=SCHEDULER_NOW + 60)
                legacy_key = "notice:" + legacy["sid"]
                tasks = {legacy_key: legacy}
                original = copy.deepcopy(tasks)
                target = self._make_exam_target("2", url=second_url)
                target.pop("exam_identity")
                with self.subTest(phase=phase, second_url=second_url):
                    queued = self.monitor._queue_exam_targets(tasks, [target])
                    self.assertEqual(set(queued), {legacy_key})
                    self.assertEqual(queued[legacy_key]["phase"], phase)
                    self.assertEqual(tasks, original)

    def test_queue_duplicate_never_downgrades_completed_or_uncertain_phases(self):
        target = self._make_exam_target()
        for phase in ("checked", "dispatched", "terminal", "entering", "uncertain"):
            tasks = self.monitor._queue_exam_targets({}, [target])
            key = next(iter(tasks))
            tasks[key].update(phase=phase, next_check=SCHEDULER_NOW + 60)
            original = copy.deepcopy(tasks)
            duplicate = self._make_exam_target(
                "2", exam_identity=tuple(target["exam_identity"])
            )
            with self.subTest(phase=phase):
                queued = self.monitor._queue_exam_targets(tasks, [duplicate])
                self.assertEqual(len(queued), 1)
                self.assertEqual(queued[key]["phase"], phase)
                self.assertEqual(tasks, original)

    def test_scheduler_dry_run_and_disabled_mode_have_no_side_effects(self):
        for mode in ("dry_run", "disabled"):
            state = self._make_exam_state()
            original = copy.deepcopy(state)
            with self.subTest(mode=mode), self._mock_exam_scheduler() as mocks:
                mocks["cfg"]["exam_auto_enter"] = mode != "disabled"
                self.monitor._process_exam_tasks(
                    state, mocks["cfg"], dry_run=mode == "dry_run"
                )
                mocks["_fetch_notice_detail"].assert_not_called()
                mocks["_exam_entry_flow"].assert_not_called()
                mocks["save_state"].assert_not_called()
                self.assertEqual(state, original)

    def test_scheduler_pending_task_before_next_check_is_not_due(self):
        state = self._make_exam_state(next_check=SCHEDULER_NOW + 0.001)
        original = copy.deepcopy(state)
        with self._mock_exam_scheduler() as mocks:
            self.monitor._process_exam_tasks(state, mocks["cfg"])
            mocks["_fetch_notice_detail"].assert_not_called()
            mocks["_exam_entry_flow"].assert_not_called()
            mocks["save_state"].assert_not_called()
        self.assertEqual(state, original)

    def test_scheduler_unknown_future_and_sixty_minute_boundary_never_enter(self):
        for window in (
            (None, None),
            (SCHEDULER_NOW + 60, SCHEDULER_NOW + 1800),
            (SCHEDULER_NOW - 60, SCHEDULER_NOW + 3600),
            (SCHEDULER_NOW - 60, SCHEDULER_NOW + 3600.001),
        ):
            state = self._make_exam_state()
            key = next(iter(state["exam_tasks"]))
            with self.subTest(window=window), self._mock_exam_scheduler(window) as mocks:
                self.monitor._process_exam_tasks(state, mocks["cfg"])
                mocks["_fetch_notice_detail"].assert_called_once()
                mocks["_exam_entry_flow"].assert_not_called()
                self.assertEqual(state["exam_tasks"][key]["phase"], "pending")

    def test_scheduler_deadline_now_or_past_becomes_terminal_without_entering(self):
        for end in (SCHEDULER_NOW, SCHEDULER_NOW - 0.001):
            state = self._make_exam_state()
            key = next(iter(state["exam_tasks"]))
            window = (SCHEDULER_NOW - 3600, end)
            with self.subTest(end=end), self._mock_exam_scheduler(window) as mocks:
                self.monitor._process_exam_tasks(state, mocks["cfg"])
                mocks["_exam_entry_flow"].assert_not_called()
                self.assertEqual(state["exam_tasks"][key]["phase"], "terminal")

    def test_scheduler_eligible_flow_requires_persisted_entering_and_keeps_real_outcome(self):
        for phase in ("checked", "dispatched"):
            for remaining in (3599.999, 0.001):
                state = self._make_exam_state()
                key = next(iter(state["exam_tasks"]))
                window = (SCHEDULER_NOW - 60, SCHEDULER_NOW + remaining)
                outcome = {"phase": phase, "reason": "synthetic_" + phase}
                with self.subTest(phase=phase, remaining=remaining):
                    with self._mock_exam_scheduler(window, outcome) as mocks:
                        def enter(task, detail, cfg):
                            self.assertEqual(task["phase"], "entering")
                            self.assertEqual(
                                state["exam_tasks"][key]["phase"], "entering"
                            )
                            self.assertTrue(mocks["saved"])
                            self.assertEqual(
                                mocks["saved"][-1]["exam_tasks"][key]["phase"],
                                "entering",
                            )
                            return outcome

                        mocks["_exam_entry_flow"].side_effect = enter
                        notice_id = state["exam_tasks"][key]["notice_id"]
                        self.monitor._process_exam_tasks(state, mocks["cfg"])
                        mocks["_fetch_notice_detail"].assert_called_once_with(
                            notice_id, mocks["cfg"]
                        )
                        mocks["_exam_entry_flow"].assert_called_once()
                        self.assertEqual(state["exam_tasks"][key]["phase"], phase)
                        self.assertEqual(
                            mocks["saved"][-1]["exam_tasks"][key]["phase"], phase
                        )

    def test_scheduler_failed_entering_save_does_not_act_or_mutate_memory(self):
        state = self._make_exam_state()
        tasks = state["exam_tasks"]
        original = copy.deepcopy(state)
        with self._mock_exam_scheduler(save_result=False) as mocks:
            self.monitor._process_exam_tasks(state, mocks["cfg"])
            mocks["save_state"].assert_called_once()
            mocks["_exam_entry_flow"].assert_not_called()
        self.assertEqual(state, original)
        self.assertIs(state["exam_tasks"], tasks)

    def test_scheduler_captcha_failure_pending_result_keeps_task_for_retry(self):
        state = self._make_exam_state()
        key = next(iter(state["exam_tasks"]))
        outcome = {"phase": "pending", "reason": "captcha_failed"}
        with self._mock_exam_scheduler(outcome=outcome) as mocks:
            self.monitor._process_exam_tasks(state, mocks["cfg"])
            mocks["_exam_entry_flow"].assert_called_once()
        task = state["exam_tasks"][key]
        self.assertEqual(task["phase"], "pending")
        self.assertEqual(task["reason"], "captcha_failed")
        self.assertGreater(task["next_check"], SCHEDULER_NOW)

    def test_scheduler_completed_and_recovered_uncertain_tasks_never_resend(self):
        for phase in ("checked", "dispatched", "terminal", "entering", "uncertain"):
            state = self._make_exam_state(phase=phase)
            key = next(iter(state["exam_tasks"]))
            with self.subTest(phase=phase), self._mock_exam_scheduler() as mocks:
                self.monitor._process_exam_tasks(state, mocks["cfg"])
                mocks["_fetch_notice_detail"].assert_not_called()
                mocks["_exam_entry_flow"].assert_not_called()
                self.assertEqual(state["exam_tasks"][key]["phase"], phase)

    def test_scheduler_cycle_limit_caps_execution_without_dropping_queued_exams(self):
        targets = [self._make_exam_target(number) for number in range(1, 7)]
        queued = self.monitor._queue_exam_targets({}, targets)
        self.assertEqual(len(queued), 6)
        state = {"initialized": True, "exam_tasks": queued}
        keys = set(queued)
        with self._mock_exam_scheduler() as mocks:
            mocks["cfg"]["max_open_per_cycle"] = 1
            self.monitor._process_exam_tasks(state, mocks["cfg"])
            mocks["_fetch_notice_detail"].assert_called_once()
            mocks["_exam_entry_flow"].assert_called_once()
        self.assertEqual(set(state["exam_tasks"]), keys)
        phases = [task["phase"] for task in state["exam_tasks"].values()]
        self.assertEqual(phases.count("checked"), 1)
        self.assertEqual(phases.count("pending"), 5)

    def test_scheduler_failed_outcome_save_keeps_entering_and_never_resends(self):
        state = self._make_exam_state()
        key = next(iter(state["exam_tasks"]))
        with self._mock_exam_scheduler() as mocks:
            def persist(candidate):
                mocks["saved"].append(copy.deepcopy(candidate))
                return len(mocks["saved"]) == 1

            mocks["save_state"].side_effect = persist
            self.monitor._process_exam_tasks(state, mocks["cfg"])
            self.assertEqual(state["exam_tasks"][key]["phase"], "entering")
            self.monitor._process_exam_tasks(state, mocks["cfg"])
            mocks["_fetch_notice_detail"].assert_called_once()
            mocks["_exam_entry_flow"].assert_called_once()
            self.assertEqual(mocks["save_state"].call_count, 2)

    def test_scheduler_raised_flow_becomes_uncertain_instead_of_blind_retry(self):
        state = self._make_exam_state()
        key = next(iter(state["exam_tasks"]))
        with self._mock_exam_scheduler() as mocks:
            mocks["_exam_entry_flow"].side_effect = TimeoutError("合成入场响应超时")
            self.monitor._process_exam_tasks(state, mocks["cfg"])
            self.assertEqual(state["exam_tasks"][key]["phase"], "uncertain")
            self.monitor._process_exam_tasks(state, mocks["cfg"])
            mocks["_fetch_notice_detail"].assert_called_once()
            mocks["_exam_entry_flow"].assert_called_once()

    def _make_notice(self, number="1", when=None, kind="exam"):
        number = str(number)
        url = self._make_exam_target(number)["url"]
        if kind == "work":
            url = "https://mooc1.chaoxing.com/work/view?workId=" + number
        return {
            "uuid": "synthetic-uuid-" + number,
            "idCode": "synthetic-idcode-" + number,
            "title": "合成通知" + number,
            "content": NOTICE_TEXT,
            "insertTime": str(SCHEDULER_NOW * 1000 if when is None else when),
            "isread": 0,
            "attachment": json.dumps(
                [
                    {"att_web": {
                        "url": url,
                        "examOrWork": kind,
                        "examOrWorkId": number,
                        "courseId": "7",
                        "clazzId": "9",
                    }}
                ]
            ),
        }

    @staticmethod
    def _make_poll_state(initialized=True):
        state = {"cursor": "synthetic-old-cursor", "exam_tasks": {}}
        if initialized:
            state.update(
                initialized=True,
                latest_time=SCHEDULER_NOW * 1000,
                baseline_time=SCHEDULER_NOW * 1000,
                baseline_sids=["synthetic-baseline"],
            )
        return state

    @contextmanager
    def _mock_monitor_poll(self, response, list_response=None, save_result=True):
        if list_response is None:
            list_response = {"status": True, "notices": []}
        saved = []

        def persist(candidate):
            saved.append(copy.deepcopy(candidate))
            return save_result

        with ExitStack() as guards:
            mocks = {
                "saved": saved,
                "cfg": {
                    "match_mode": "both",
                    "only_unread": False,
                    "exclude_reminders": True,
                    "check_keyword": "",
                    "max_open_per_cycle": 1,
                    "exam_auto_enter": True,
                },
            }
            for name, kwargs in (
                ("fetch_new", {"return_value": response}),
                ("fetch_list", {"return_value": list_response}),
                ("save_state", {"side_effect": persist}),
                ("save_seen", {}),
                ("_queue_exam_targets", {"wraps": self.monitor._queue_exam_targets}),
                ("_exam_entry_flow", {}),
                ("_process_exam_tasks", {}),
                ("start_keepalive", {}),
                ("log", {}),
                ("log_idle", {}),
            ):
                mocks[name] = guards.enter_context(
                    patch.object(self.monitor, name, **kwargs)
                )
            mocks["browser"] = guards.enter_context(
                patch.object(self.monitor.webbrowser, "open", return_value=True)
            )
            guards.enter_context(
                patch.object(self.monitor.time, "time", return_value=SCHEDULER_NOW)
            )
            yield mocks
            mocks["_exam_entry_flow"].assert_not_called()
            mocks["_process_exam_tasks"].assert_not_called()

    def test_poll_first_failed_snapshot_does_not_initialize_or_advance_cursor(self):
        for fallback in ({"status": False, "notices": []}, {}, None):
            state = self._make_poll_state(initialized=False)
            seen = {"synthetic-kept": None}
            original_state, original_seen = copy.deepcopy((state, seen))
            response = {"status": False, "objs": "synthetic-uncommitted-cursor"}
            with self.subTest(fallback=fallback):
                with self._mock_monitor_poll(response, {}) as mocks:
                    mocks["fetch_list"].return_value = fallback
                    self.assertFalse(
                        self.monitor._monitor_poll_once(state, seen, mocks["cfg"])
                    )
                    mocks["save_state"].assert_not_called()
                    mocks["save_seen"].assert_not_called()
                    mocks["browser"].assert_not_called()
            self.assertEqual(state, original_state)
            self.assertEqual(seen, original_seen)

    def test_poll_empty_first_snapshot_initializes_then_queues_all_six_new_exams(self):
        state = self._make_poll_state(initialized=False)
        seen = {}
        empty = {"status": True, "objs": "synthetic-seed-cursor", "notices": []}
        notices = [
            self._make_notice(number, SCHEDULER_NOW * 1000 + 1)
            for number in range(1, 7)
        ]
        fresh = {"status": True, "objs": notices, "cursor": "synthetic-next-cursor"}
        with self._mock_monitor_poll(empty) as mocks:
            mocks["fetch_new"].side_effect = [empty, fresh]
            self.assertTrue(self.monitor._monitor_poll_once(state, seen, mocks["cfg"]))
            self.assertTrue(state["initialized"])
            self.assertEqual(state["cursor"], "synthetic-seed-cursor")
            self.assertEqual(state["exam_tasks"], {})
            self.assertTrue(self.monitor._monitor_poll_once(state, seen, mocks["cfg"]))
            mocks["browser"].assert_not_called()
            self.assertEqual(len(mocks["saved"][-1]["exam_tasks"]), 6)
        self.assertEqual(state["cursor"], "synthetic-next-cursor")
        self.assertEqual(len(state["exam_tasks"]), 6)
        self.assertEqual(
            {task["notice_id"] for task in state["exam_tasks"].values()},
            {notice["uuid"] for notice in notices},
        )
        self.assertTrue(
            all(task["phase"] == "pending" for task in state["exam_tasks"].values())
        )
        self.assertTrue(all(notice["uuid"] in seen for notice in notices))

    def test_poll_first_valid_snapshot_only_seeds_history_even_inside_exam_window(self):
        state = self._make_poll_state(initialized=False)
        seen = {}
        notices = [self._make_notice("1", SCHEDULER_NOW * 1000 - 1)]
        response = {"status": True, "objs": notices, "cursor": "synthetic-seeded"}
        with self._mock_monitor_poll(response) as mocks:
            self.assertTrue(self.monitor._monitor_poll_once(state, seen, mocks["cfg"]))
            mocks["_queue_exam_targets"].assert_not_called()
            mocks["browser"].assert_not_called()
        self.assertEqual(state["exam_tasks"], {})
        self.assertIn(notices[0]["uuid"], seen)
        self.assertEqual(state["baseline_sids"], [notices[0]["uuid"]])

    def test_poll_failed_state_save_preserves_memory_and_seen_for_first_and_later_runs(self):
        for initialized in (False, True):
            state = self._make_poll_state(initialized)
            seen = {"synthetic-kept": None}
            original_state, original_seen = copy.deepcopy((state, seen))
            tasks = state["exam_tasks"]
            response = {
                "status": True,
                "objs": [self._make_notice("1", SCHEDULER_NOW * 1000 + 1)],
                "cursor": "synthetic-must-not-advance",
            }
            with self.subTest(initialized=initialized):
                with self._mock_monitor_poll(response, save_result=False) as mocks:
                    self.assertFalse(
                        self.monitor._monitor_poll_once(state, seen, mocks["cfg"])
                    )
                    mocks["save_seen"].assert_not_called()
                    mocks["browser"].assert_not_called()
            self.assertEqual(state, original_state)
            self.assertIs(state["exam_tasks"], tasks)
            self.assertEqual(seen, original_seen)

    def test_poll_fallback_keeps_same_millisecond_and_late_notices_after_baseline(self):
        baseline = SCHEDULER_NOW * 1000
        state = self._make_poll_state()
        state["latest_time"] = baseline + 5000
        state["baseline_sids"] = ["synthetic-uuid-1"]
        seen = {"synthetic-uuid-1": None}
        notices = [
            self._make_notice("1", baseline),
            self._make_notice("2", baseline),
            self._make_notice("3", baseline + 1000),
            self._make_notice("4", baseline - 1),
        ]
        response = {"status": True, "objs": "synthetic-fallback-cursor", "notices": []}
        fallback = {"status": True, "notices": {"list": notices}}
        with self._mock_monitor_poll(response, fallback) as mocks:
            self.assertTrue(self.monitor._monitor_poll_once(state, seen, mocks["cfg"]))
            mocks["fetch_list"].assert_called_once()
            mocks["browser"].assert_not_called()
        self.assertEqual(
            {task["notice_id"] for task in state["exam_tasks"].values()},
            {"synthetic-uuid-2", "synthetic-uuid-3"},
        )
        self.assertEqual(state["latest_time"], baseline + 5000)

    def test_poll_failed_new_cursor_is_never_adopted_after_valid_fallback(self):
        for initialized in (False, True):
            for response in (
                {"status": False, "objs": "synthetic-failed-cursor", "notices": []},
                {"status": False, "objs": [], "cursor": "synthetic-failed-cursor"},
            ):
                state = self._make_poll_state(initialized)
                old_cursor = state["cursor"]
                seen = {}
                notice = self._make_notice("1", SCHEDULER_NOW * 1000 + 1)
                fallback = {"status": True, "notices": {"list": [notice]}}
                with self.subTest(initialized=initialized, response=response):
                    with self._mock_monitor_poll(response, fallback) as mocks:
                        self.assertTrue(
                            self.monitor._monitor_poll_once(state, seen, mocks["cfg"])
                        )
                        mocks["fetch_list"].assert_called_once()
                        mocks["browser"].assert_not_called()
                        self.assertTrue(mocks["saved"])
                        self.assertTrue(
                            all(item["cursor"] == old_cursor for item in mocks["saved"])
                        )
                    self.assertEqual(state["cursor"], old_cursor)
                    self.assertTrue(state["initialized"])
                    self.assertEqual(len(state["exam_tasks"]), 1 if initialized else 0)

    def test_poll_dry_run_never_queues_saves_or_opens_browser(self):
        state = self._make_poll_state()
        seen = {}
        original_state, original_seen = copy.deepcopy((state, seen))
        response = {"status": True, "objs": [self._make_notice("1")]}
        with self._mock_monitor_poll(response) as mocks:
            self.assertTrue(
                self.monitor._monitor_poll_once(state, seen, mocks["cfg"], dry_run=True)
            )
            for name in ("_queue_exam_targets", "save_state", "save_seen", "browser"):
                mocks[name].assert_not_called()
        self.assertEqual(state, original_state)
        self.assertEqual(seen, original_seen)

    def test_poll_work_overflow_is_opened_across_rounds_despite_latest_advance(self):
        state = self._make_poll_state()
        seen = {}
        baseline = SCHEDULER_NOW * 1000
        notices = [
            self._make_notice(number, baseline + number * 1000, kind="work")
            for number in range(1, 4)
        ]
        response = {"status": True, "objs": notices, "cursor": "synthetic-work-cursor"}
        with self._mock_monitor_poll(response) as mocks:
            for count in range(1, 4):
                self.assertTrue(
                    self.monitor._monitor_poll_once(state, seen, mocks["cfg"])
                )
                self.assertEqual(mocks["browser"].call_count, count)
                self.assertEqual(len(seen), count)
                self.assertEqual(state["latest_time"], baseline + 3000)
            self.assertEqual(mocks["start_keepalive"].call_count, 3)
        self.assertEqual(set(seen), {notice["uuid"] for notice in notices})
        self.assertEqual(state["exam_tasks"], {})

    @contextmanager
    def _mock_entry_flow(self, response=None, detail=None, browser_result=True):
        if response is None:
            response = {"status": True}
        if detail is None:
            detail = {"status": True, "msg": {"content": NOTICE_TEXT}}
        task = self._make_exam_target()
        task["phase"] = "entering"
        notes_url = task["url"]
        html = '<input type="hidden" name="answerId" value="901">'
        saved = []

        def fake_http_get(url, **kwargs):
            path = self.monitor.urllib.parse.urlsplit(url).path
            self.assertIn("allowed_paths", kwargs)
            if path == self.monitor._EXAM_NOTES_PATH:
                return html, notes_url
            if path == self.monitor.EXAM_CHECK_PATH:
                return json.dumps(response), url
            raise AssertionError("隔离入场测试禁止请求未声明路径：" + path)

        def persist(candidate):
            saved.append(copy.deepcopy(candidate))
            return True

        with ExitStack() as guards:
            mocks = {
                "task": task,
                "detail": detail,
                "html": html,
                "saved": saved,
                "cfg": {
                    "exam_entry_window_minutes": 60,
                    "captcha_max_try": 1,
                    "exam_auto_enter": True,
                    "max_open_per_cycle": 1,
                },
            }
            for name, kwargs in (
                ("_http_get", {"side_effect": fake_http_get}),
                ("captcha_solve", {"return_value": "synthetic-validation"}),
                ("_fetch_notice_detail", {"return_value": detail}),
                ("save_state", {"side_effect": persist}),
                ("log", {}),
                ("log_idle", {}),
            ):
                mocks[name] = guards.enter_context(
                    patch.object(self.monitor, name, **kwargs)
                )
            mocks["browser"] = guards.enter_context(
                patch.object(self.monitor.webbrowser, "open", return_value=browser_result)
            )
            guards.enter_context(
                patch.object(self.monitor.time, "time", return_value=SCHEDULER_NOW)
            )
            yield mocks

    def test_entry_flow_ineligible_time_sends_no_requests(self):
        for body, minutes in (
            ("课程名称：测试课程\r考试名称：合成考试", 60),
            ("开始时间：2023-11-15 06:14\r结束时间：2023-11-15 06:43", 60),
            ("开始时间：2023-11-15 06:00\r结束时间：2023-11-15 06:13:20", 60),
            ("开始时间：2023-11-15 06:00\r结束时间：2023-11-15 07:13:20", 60),
            ("开始时间：2023-11-15 06:00\r结束时间：2023-11-15 07:13:20", 90),
        ):
            detail = {"status": True, "msg": {"content": body}}
            with self.subTest(body=body, minutes=minutes):
                with self._mock_entry_flow(detail=detail) as mocks:
                    mocks["cfg"]["exam_entry_window_minutes"] = minutes
                    result = self.monitor._exam_entry_flow(
                        mocks["task"], detail, mocks["cfg"]
                    )
                    for name in ("_http_get", "captcha_solve", "_fetch_notice_detail", "browser"):
                        mocks[name].assert_not_called()
                    self.assertNotEqual(result["phase"], "dispatched")

    def test_entry_flow_refresh_after_captcha_blocks_expired_followup_request(self):
        response = {
            "status": False,
            "msg": "需要验证码",
            "captcha": {"captchaId": "synthetic-captcha"},
        }
        expired = {
            "status": True,
            "msg": {"content": (
                "开始时间：2023-11-15 06:00\r结束时间：2023-11-15 06:13:20"
            )},
        }
        with self._mock_entry_flow(response=response) as mocks:
            mocks["_fetch_notice_detail"].return_value = expired
            result = self.monitor._exam_entry_flow(
                mocks["task"], mocks["detail"], mocks["cfg"]
            )
            self.assertEqual(result["phase"], "pending")
            self.assertEqual(mocks["_http_get"].call_count, 2)
            mocks["captcha_solve"].assert_called_once()
            mocks["_fetch_notice_detail"].assert_called_once()
            mocks["browser"].assert_not_called()

    def test_entry_flow_plain_success_only_reopens_notes_and_remains_checked(self):
        with self._mock_entry_flow() as mocks:
            result = self.monitor._exam_entry_flow(
                mocks["task"], mocks["detail"], mocks["cfg"]
            )
            self.assertEqual(result["phase"], "checked")
            self.assertEqual(mocks["_http_get"].call_count, 2)
            mocks["captcha_solve"].assert_not_called()
            mocks["browser"].assert_called_once_with(mocks["task"]["url"])

    def test_entry_flow_unsafe_or_unknown_response_urls_never_open(self):
        for destination in (
            "https://example.invalid/exam",
            "javascript:alert(1)",
            "https://mooc1-api.chaoxing.com/exam-ans/exam/test/submitExam?examId=1",
            "https://mooc1-api.chaoxing.com/exam-ans/exam/test?examId=999&answerId=901",
            "https://mooc1-api.chaoxing.com/exam-ans/exam/test?examId=1&reset=1",
        ):
            with self.subTest(destination=destination):
                with self._mock_entry_flow({"status": True, "url": destination}) as mocks:
                    result = self.monitor._exam_entry_flow(
                        mocks["task"], mocks["detail"], mocks["cfg"]
                    )
                    mocks["browser"].assert_not_called()
                    self.assertNotEqual(result["phase"], "dispatched")

    def test_entry_flow_unsupported_entry_urls_send_no_requests(self):
        for url in (
            "http://mooc1-api.chaoxing.com/exam-ans/exam/test/examcode/examnotes",
            "https://example.invalid/exam-ans/exam/test/examcode/examnotes",
            "https://mooc1-api.chaoxing.com/unknown-exam-path",
            "https://mooc1-api.chaoxing.com/exam-ans/exam/test?examId=1",
            EXAM_URL + "?examId=1&retest=1",
            "https://mooc1-api.chaoxing.com/examApi/intoexamorwork?workOrExam=work",
        ):
            with self.subTest(url=url), self._mock_entry_flow() as mocks:
                task = dict(mocks["task"], url=url)
                result = self.monitor._exam_entry_flow(task, mocks["detail"], mocks["cfg"])
                for name in ("_http_get", "captcha_solve", "_fetch_notice_detail", "browser"):
                    mocks[name].assert_not_called()
                self.assertEqual(result["phase"], "terminal")

    def test_entry_flow_official_answer_callback_opens_once_and_is_dispatched(self):
        relative = (
            "/exam-ans/exam/test/reVersionTestStartNew?examId=1&courseId=7"
            "&classId=9&cpi=11&answerId=901"
        )
        response = {"status": True, "data": {"startUrl": relative}}
        with self._mock_entry_flow(response) as mocks:
            result = self.monitor._exam_entry_flow(
                mocks["task"], mocks["detail"], mocks["cfg"]
            )
            self.assertEqual(result["phase"], "dispatched")
            self.assertEqual(mocks["_http_get"].call_count, 2)
            mocks["browser"].assert_called_once_with(
                "https://mooc1-api.chaoxing.com" + relative
            )

    def test_entry_flow_browser_failure_is_persisted_and_never_repeats_entry(self):
        for failure in (False, OSError("合成浏览器失败")):
            state = self._make_exam_state()
            key = next(iter(state["exam_tasks"]))
            with self.subTest(failure=failure):
                with self._mock_entry_flow(browser_result=False) as mocks:
                    if isinstance(failure, Exception):
                        mocks["browser"].side_effect = failure
                    self.monitor._process_exam_tasks(state, mocks["cfg"])
                    self.assertEqual(
                        state["exam_tasks"][key]["phase"],
                        "uncertain" if isinstance(failure, Exception) else "checked",
                    )
                    self.monitor._process_exam_tasks(state, mocks["cfg"])
                    self.assertEqual(mocks["_http_get"].call_count, 2)
                    mocks["browser"].assert_called_once()

    def test_entry_flow_early_official_redirect_rejects_explicit_exam_mismatch(self):
        destination = (
            "https://mooc1-api.chaoxing.com/exam-ans/exam/test/reVersionTestStartNew"
            "?examId=999&courseId=7&classId=9&cpi=11&answerId=901"
        )
        with self._mock_entry_flow() as mocks:
            mocks["_http_get"].side_effect = self.monitor._ExamEntryRedirect(destination)
            result = self.monitor._exam_entry_flow(
                mocks["task"], mocks["detail"], mocks["cfg"]
            )
            mocks["_http_get"].assert_called_once()
            mocks["browser"].assert_not_called()
            self.assertNotEqual(result["phase"], "dispatched")

    def test_entry_flow_early_answer_redirect_without_verifiable_identity_never_opens(self):
        for path in (
            "/exam-ans/exam/test",
            "/exam-ans/exam/test/reVersionTestStartNew",
        ):
            for query in ("", "?id=901"):
                destination = "https://mooc1-api.chaoxing.com" + path + query
                with self.subTest(destination=destination):
                    with self._mock_entry_flow() as mocks:
                        self.assertNotIn("answerId", mocks["task"])
                        mocks["_http_get"].side_effect = self.monitor._ExamEntryRedirect(
                            destination
                        )
                        result = self.monitor._exam_entry_flow(
                            mocks["task"], mocks["detail"], mocks["cfg"]
                        )
                        mocks["_http_get"].assert_called_once()
                        mocks["browser"].assert_not_called()
                        self.assertNotEqual(result["phase"], "dispatched")

    def test_entry_flow_early_answer_redirect_with_current_exam_id_dispatches_once(self):
        for path in (
            "/exam-ans/exam/test",
            "/exam-ans/exam/test/reVersionTestStartNew",
        ):
            destination = "https://mooc1-api.chaoxing.com" + path + "?examId=1"
            with self.subTest(destination=destination):
                with self._mock_entry_flow() as mocks:
                    mocks["_http_get"].side_effect = self.monitor._ExamEntryRedirect(
                        destination
                    )
                    result = self.monitor._exam_entry_flow(
                        mocks["task"], mocks["detail"], mocks["cfg"]
                    )
                    mocks["_http_get"].assert_called_once()
                    mocks["browser"].assert_called_once_with(destination)
                    self.assertEqual(result["phase"], "dispatched")


if __name__ == "__main__":
    unittest.main()
