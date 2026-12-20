"""Tunnel liveness/recovery checks without touching the real gateway or state."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import httpx

spec = importlib.util.spec_from_file_location("vercel_local", Path(__file__).with_name("vercel-local.py"))
link = importlib.util.module_from_spec(spec)
spec.loader.exec_module(link)


class RecoveryTests(unittest.TestCase):
    def test_probe_requires_a_working_api_not_just_a_process(self):
        state={"tunnelUrl":"https://expired.trycloudflare.com","proxySecret":"test-only"}
        with patch.object(link.httpx,"get",return_value=Mock(status_code=200,json=lambda:{"status":"ok"})):
            self.assertTrue(link.tunnel_healthy(state))
        for result in [Mock(status_code=530),Mock(status_code=403),Mock(status_code=200,json=lambda:{"status":"error"})]:
            with patch.object(link.httpx,"get",return_value=result):
                self.assertFalse(link.tunnel_healthy(state))
        with patch.object(link.httpx,"get",side_effect=httpx.ConnectTimeout("offline")):
            self.assertFalse(link.tunnel_healthy(state))

    def test_replaces_an_expired_tunnel_even_if_its_process_is_alive(self):
        state={"pids":{"api":111,"gateway":222,"tunnel":333},"tunnelUrl":"https://expired.trycloudflare.com","proxySecret":"test-only"}
        with tempfile.TemporaryDirectory() as temp:
            directory=Path(temp)
            binary=directory/"cloudflared.exe"
            binary.touch()
            def launch(current,name,command,env):
                self.assertEqual(name,"tunnel")
                (directory/"tunnel.log").write_text("https://recovered.trycloudflare.com",encoding="utf-8")
                current["pids"][name]=444
            with patch.multiple(link,STATE_DIR=directory,CLOUDFLARED=binary), patch.object(link,"read_state",return_value=state), patch.object(link,"save"), patch.object(link,"owned_pid",return_value=True), patch.object(link,"service_healthy",return_value=True), patch.object(link,"tunnel_healthy",return_value=False), patch.object(link,"stop_one") as stop, patch.object(link,"launch",side_effect=launch), patch.object(link,"wait_url",return_value=Mock(json=lambda:{"database":"mysql"})), patch.object(link.httpx,"get",return_value=Mock(status_code=403)):
                result=link.start()
                stop.assert_called_once_with(state,"tunnel")
                self.assertEqual(result["tunnelUrl"],"https://recovered.trycloudflare.com")
                self.assertEqual(result["pids"]["api"],111)
                self.assertEqual(result["pids"]["gateway"],222)

    def test_recovery_reconnects_changed_url_using_existing_release_only(self):
        with patch.object(link,"start",return_value={"tunnelUrl":"new","deployedTunnelUrl":"old"}), patch.object(link,"deploy") as deploy:
            link.recover()
            deploy.assert_called_once_with(reuse_release=True)

    def test_recovery_does_not_redeploy_for_local_service_restart(self):
        with patch.object(link,"start",return_value={"tunnelUrl":"same","deployedTunnelUrl":"same","frontendUrl":"https://test.invalid"}), patch.object(link,"deploy") as deploy, patch.object(link,"wait_url") as wait:
            link.recover()
            deploy.assert_not_called()
            wait.assert_called_once_with("https://test.invalid/backend/api/health")

    def test_redeploy_reuses_published_release_and_does_not_restart_healthy_api(self):
        state={"tunnelUrl":"new","proxySecret":"test-only","frontendUrl":"https://test.invalid","deploymentUrl":"https://previous.invalid"}
        def cli(*args,**kwargs):
            return '{"deployment":{"url":"https://renewed.invalid"}}' if args[0]=="redeploy" else ""
        with patch.object(link,"start",return_value=state), patch.object(link,"save"), patch.object(link,"cli",side_effect=cli) as command, patch.object(link,"start_api") as api, patch.object(link,"wait_url",return_value=Mock(json=lambda:{"status":"ok","database":"mysql"})):
            link.deploy(reuse_release=True)
            publish=[call.args for call in command.call_args_list if call.args[0] in {"deploy","redeploy"}]
            self.assertEqual(publish,[("redeploy","https://test.invalid","--environment","production","--json")])
            self.assertEqual(state["deploymentUrl"],"https://renewed.invalid")
            self.assertEqual(state["deployedTunnelUrl"],"new")
            api.assert_not_called()

    def test_monitor_requires_three_failures_and_resets_after_recovery(self):
        state={"frontendUrl":"https://test.invalid","tunnelUrl":"same","deployedTunnelUrl":"same"}
        with patch.object(link,"read_state",return_value=state), patch.object(link,"save"), patch.object(link,"service_healthy",return_value=False), patch.object(link,"recover") as recover:
            self.assertEqual(link.watch_tick(0),1)
            self.assertEqual(link.watch_tick(1),2)
            recover.assert_not_called()
            self.assertEqual(link.watch_tick(2),0)
            recover.assert_called_once()
            self.assertEqual(state["monitor"]["status"],"online")

    def test_healthy_monitor_resets_failure_count_without_touching_services(self):
        state={"frontendUrl":"https://test.invalid","tunnelUrl":"same","deployedTunnelUrl":"same"}
        with patch.object(link,"read_state",return_value=state), patch.object(link,"save"), patch.object(link,"service_healthy",return_value=True), patch.object(link,"recover") as recover:
            self.assertEqual(link.watch_tick(2),0)
            recover.assert_not_called()

    def test_repair_backoff_and_single_monitor(self):
        from contextlib import contextmanager
        @contextmanager
        def unlocked(*args,**kwargs):
            yield True
        with patch.object(link,"exclusive_lock",side_effect=unlocked), patch.object(link,"read_state",return_value={}), patch.object(link,"save"), patch.object(link,"watch_tick",side_effect=RuntimeError("offline")), patch.object(link.time,"sleep",side_effect=[None,None,KeyboardInterrupt]) as sleep:
            with self.assertRaises(KeyboardInterrupt):
                link.watch()
            self.assertEqual([call.args[0] for call in sleep.call_args_list],[0,30,60])
        @contextmanager
        def busy(*args,**kwargs):
            yield False
        with patch.object(link,"exclusive_lock",side_effect=busy), patch.object(link.time,"sleep") as sleep:
            link.watch()
            sleep.assert_not_called()

    def test_logon_supervisor_repairs_on_first_tick_and_registers_itself(self):
        from contextlib import contextmanager
        @contextmanager
        def unlocked(*args, **kwargs):
            yield True
        state = {}
        with patch.object(link, "exclusive_lock", side_effect=unlocked), patch.object(link, "read_state", return_value=state), patch.object(link, "save"), patch.object(link, "watch_tick", return_value=0) as tick, patch.object(link.time, "sleep", side_effect=[None, KeyboardInterrupt]) as sleep:
            with self.assertRaises(KeyboardInterrupt):
                link.watch()
            tick.assert_called_once_with(2)
            self.assertEqual(sleep.call_args_list[0].args, (0,))
            self.assertEqual(state["pids"]["watch"], link.os.getpid())

    def test_scheduled_supervisor_respects_explicit_stop(self):
        from contextlib import contextmanager
        @contextmanager
        def unlocked(*args, **kwargs):
            yield True
        with patch.object(link, "exclusive_lock", side_effect=unlocked), patch.object(link, "read_state", return_value={"enabled": False}), patch.object(link.time, "sleep"), patch.object(link, "watch_tick") as tick:
            link.watch()
            tick.assert_not_called()

    def test_pythonw_supervisor_is_recognized(self):
        command = f'"{link.PYTHON.with_name("pythonw.exe")}" -u "{link.ROOT / "scripts/vercel-local.py"}" watch'
        with patch.object(link.subprocess, "run", return_value=Mock(stdout=command)):
            self.assertTrue(link.owned_pid(123, "watch"))

    def test_busy_deployment_lock_does_not_spin_at_startup(self):
        from contextlib import contextmanager
        @contextmanager
        def availability(name, **kwargs):
            yield name == "watch"
        with patch.object(link, "exclusive_lock", side_effect=availability), patch.object(link, "watch_tick") as tick, patch.object(link.time, "sleep", side_effect=[None, KeyboardInterrupt]) as sleep:
            with self.assertRaises(KeyboardInterrupt):
                link.watch()
            self.assertEqual([call.args[0] for call in sleep.call_args_list], [0, 5])
            tick.assert_not_called()

    def test_scheduled_recovery_supplies_node_path_without_codex_environment(self):
        with patch.object(link.shutil, "which", return_value=None), patch.object(link.Path, "exists", return_value=True), patch.dict(link.os.environ, {"PATH": "C:\\Windows\\System32"}), patch.object(link.subprocess, "run", return_value=Mock(stdout="updated", stderr="", returncode=0)) as run:
            link.cli("env", "add", "TEST_ONLY", value="test-value\n")
            env = run.call_args.kwargs["env"]
            node = link.Path(link.os.environ["USERPROFILE"]) / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin"
            self.assertEqual(env["PATH"].split(link.os.pathsep)[0], str(node))
            self.assertTrue(env["PATH"].endswith("C:\\Windows\\System32"))

    def test_atomic_state_and_mutual_exclusion_survive_stale_file(self):
        with tempfile.TemporaryDirectory() as temp:
            directory=Path(temp)
            with patch.multiple(link,STATE_DIR=directory,STATE_FILE=directory/"runtime.json"):
                link.save({"revision":1})
                link.save({"revision":2})
                self.assertEqual(link.read_state(),{"revision":2})
                self.assertFalse(list(directory.glob("*.tmp")))
                with link.exclusive_lock("operation") as first:
                    self.assertTrue(first)
                    with link.exclusive_lock("operation") as second:
                        self.assertFalse(second)
                with link.exclusive_lock("operation") as after:
                    self.assertTrue(after)

    def test_watch_start_is_idempotent(self):
        with patch.object(link,"owned_pid",return_value=True), patch.object(link,"launch") as launch:
            link.ensure_watch({"pids":{"watch":123}})
            launch.assert_not_called()
        with patch.object(link,"owned_pid",return_value=False), patch.object(link,"launch") as launch:
            link.ensure_watch({})
            self.assertEqual(launch.call_args.args[1],"watch")

    def test_stop_disables_monitor_before_stopping_services(self):
        from contextlib import contextmanager
        @contextmanager
        def unlocked(*args,**kwargs):
            yield True
        with patch.object(link.sys,"argv",["vercel-local.py","stop"]), patch.object(link,"read_state",return_value={}), patch.object(link,"stop_one") as stop, patch.object(link,"save"), patch.object(link,"ensure_watch") as ensure, patch.object(link,"exclusive_lock",side_effect=unlocked):
            link.main()
            self.assertEqual([call.args[1] for call in stop.call_args_list],["watch","watch","tunnel","gateway","api"])
            ensure.assert_not_called()


if __name__=="__main__":
    unittest.main()
