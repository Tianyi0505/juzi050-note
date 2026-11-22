"""考试自动保存（CDP）单元测试：不连真实 Chrome，只验证识别、去重与停止条件。"""
import importlib.util
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT_DIR = os.path.dirname(HERE)
sys.path.insert(0, SCRIPT_DIR)

spec = importlib.util.spec_from_file_location("monitor", os.path.join(SCRIPT_DIR, "monitor.py"))
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)


def _cfg(**over):
    cfg = dict(monitor.DEFAULTS)
    cfg.update(over)
    return cfg


def _task(identity=("11269573", "267387264", "155463834")):
    return {"title": "考试通知", "exam_identity": list(identity)}


def _run_worker_once(cfg):
    """跑一轮 worker 后停住：sleep 抛 StopIteration 把循环打断。"""
    with mock.patch.object(monitor.time, "sleep", side_effect=StopIteration):
        try:
            monitor._exam_ka_worker(cfg)
        except StopIteration:
            return True
    return False


class ExamKeepaliveTest(unittest.TestCase):
    def setUp(self):
        monitor._EXAM_KA_TASKS.clear()
        monitor._EXAM_KA_THREAD = None

    def tearDown(self):
        monitor._EXAM_KA_TASKS.clear()
        monitor._EXAM_KA_THREAD = None

    def test_default_disabled(self):
        """默认关闭：不开启时任何考试都不会被登记。"""
        self.assertFalse(monitor.DEFAULTS["exam_keepalive_enabled"])
        self.assertFalse(monitor._exam_keepalive_enabled(_cfg()))

    def test_disabled_does_not_queue(self):
        monitor.start_exam_keepalive(_task(), _cfg())
        self.assertEqual(monitor._EXAM_KA_TASKS, [])

    def test_enabled_queues_once(self):
        """同一场考试重复入场只登记一次，不会堆出多个线程任务。"""
        cfg = _cfg(exam_keepalive_enabled=True)
        with mock.patch.object(monitor.threading, "Thread") as thread_cls:
            thread_cls.return_value.is_alive.return_value = True
            monitor.start_exam_keepalive(_task(), cfg)
            monitor.start_exam_keepalive(_task(), cfg)
        self.assertEqual(len(monitor._EXAM_KA_TASKS), 1)
        self.assertEqual(thread_cls.call_count, 1)

    def test_missing_identity_is_skipped(self):
        """缺少考试/课程/班级标识时不登记，避免点到别的考试。"""
        cfg = _cfg(exam_keepalive_enabled=True)
        monitor.start_exam_keepalive({"title": "考试通知", "exam_identity": []}, cfg)
        self.assertEqual(monitor._EXAM_KA_TASKS, [])

    def test_stop_words_stop_keepalive(self):
        """页面上已交卷/已结束时立即停止，不再重试。"""
        cfg = _cfg(exam_keepalive_enabled=True)
        monitor.start_exam_keepalive(_task(), cfg)
        with mock.patch.object(monitor, "_cdp_click_save", side_effect=RuntimeError("已交卷")):
            self.assertTrue(_run_worker_once(cfg))
        self.assertEqual(monitor._EXAM_KA_TASKS, [])

    def test_max_fail_drops_task(self):
        """连续失败达到上限就放弃，不无限刷日志。"""
        cfg = _cfg(exam_keepalive_enabled=True, exam_keepalive_max_fail=1)
        monitor.start_exam_keepalive(_task(), cfg)
        with mock.patch.object(monitor, "_cdp_click_save", side_effect=RuntimeError("CDP 不可用")):
            self.assertTrue(_run_worker_once(cfg))
        self.assertEqual(monitor._EXAM_KA_TASKS, [])

    def test_success_resets_fail_count(self):
        """成功一次就把失败计数清零。"""
        cfg = _cfg(exam_keepalive_enabled=True)
        monitor.start_exam_keepalive(_task(), cfg)
        entry = monitor._EXAM_KA_TASKS[0]
        entry["fails"] = 2
        with mock.patch.object(monitor, "_cdp_click_save", return_value=(True, "已点击保存")):
            _run_worker_once(cfg)
        self.assertEqual(entry["fails"], 0)

    def test_max_hours_stops(self):
        """超过保活时长自动停止，避免进程里留死任务。"""
        cfg = _cfg(exam_keepalive_enabled=True, exam_keepalive_max_hours=1)
        monitor.start_exam_keepalive(_task(), cfg)
        monitor._EXAM_KA_TASKS[0]["started"] -= 3601  # 假装已经跑了 1 小时以上
        self.assertTrue(_run_worker_once(cfg))
        self.assertEqual(monitor._EXAM_KA_TASKS, [])



    def test_click_save_rejects_unrelated_tab(self):
        """URL 里 examId 对不上时不点，直接报找不到作答页。"""
        tabs = [{"target_id": "t1", "title": "别的考试",
                 "url": "https://mooc1-api.chaoxing.com/exam-ans/exam/test/reVersionTestStartNew"
                        "?courseId=267387264&classId=155463834&examId=999"}]
        with mock.patch.object(monitor, "_cdp_tabs", return_value=tabs):
            with self.assertRaises(RuntimeError) as ctx:
                monitor._cdp_click_save("http://127.0.0.1:9222", ("11269573", "267387264", "155463834"))
        self.assertIn("没有找到这场考试的作答页标签", str(ctx.exception))

    def test_save_probe_covers_common_labels(self):
        """保存按钮的文本白名单覆盖常见写法，且排除了交卷类。"""
        js = monitor._EXAM_SAVE_PROBE_JS
        for word in ("保存", "暂存", "保存答案", "保存进度"):
            self.assertIn(word, js)
        for word in ("交卷", "提交试卷"):
            self.assertIn(word, js)


if __name__ == "__main__":
    unittest.main()
