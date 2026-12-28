from concurrent.futures import ThreadPoolExecutor
import copy
import io
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from PIL import Image

from comfy_bridge.comfy import Comfy, Offline
from comfy_bridge.config import BridgeError, dependency_issues, endpoint, graph_from_bytes, read_settings, save_settings
from comfy_bridge.jobs import Bridge
from comfy_bridge.tunnel import profile
from tests.config_fixture import GRAPH, RAW, settings


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.settings = settings(8188)
        save_settings(self.root, RAW, self.settings)
        self.bridge = Bridge(self.root, self.settings, GRAPH)
        upstream = Mock(spec=Comfy)
        upstream.address = self.settings["endpoint"]
        upstream.queue.return_value = {"queue_running": [], "queue_pending": []}
        upstream.history.return_value = None
        upstream.submit.side_effect = lambda job, graph, outputs: {"prompt_id": job}
        self.bridge.comfy = self.upstream = upstream

    def test_endpoint_blocks_remote_or_redirected_requests(self):
        for value in ("https://127.0.0.1:8188", "http://localhost:8188", "http://192.0.2.1:8188",
                      "http://127.0.0.1:8188/admin", "http://name@127.0.0.1:8188", "http://127.0.0.1:8188?q=1"):
            with self.subTest(value=value), self.assertRaises(BridgeError):
                endpoint(value)

    def test_editor_graph_duplicate_keys_tampering_mapping_and_missing_type(self):
        with self.assertRaisesRegex(BridgeError, "Export"):
            graph_from_bytes(b'{"nodes":[]}')
        with self.assertRaises(BridgeError):
            graph_from_bytes(b'{"1":{},"1":{}}')
        invalid = copy.deepcopy(self.settings)
        invalid["fields"]["negative"] = invalid["fields"]["prompt"]
        with self.assertRaises(BridgeError):
            save_settings(self.root, RAW, invalid)
        self.assertTrue(dependency_issues(GRAPH, {"SaveImage": {}}))
        copied = self.root / f"workflow-{self.settings['workflow_sha256']}.json"
        self.assertEqual(copied.read_bytes(), RAW)
        copied.write_bytes(RAW + b" ")
        with self.assertRaisesRegex(BridgeError, "differs"):
            read_settings(self.root)

    def test_retry_confirmed_or_unknown_never_posts_twice(self):
        key = str(uuid4())
        self.upstream.submit.side_effect = Offline("fixture timed out")
        first = self.bridge.generate("colored strips", retry_key=key)
        self.assertEqual(first["status"], "unconfirmed")
        self.upstream.queue.side_effect = Offline("fixture offline")
        second = self.bridge.generate("colored strips", retry_key=key)
        self.assertEqual(first["generation_id"], second["generation_id"])
        self.upstream.submit.assert_called_once()
        with self.assertRaisesRegex(BridgeError, "different"):
            self.bridge.generate("different", retry_key=key)

    def test_queue_capacity_and_restart_state(self):
        ids = [self.bridge.generate(f"Card {i}")["generation_id"] for i in range(3)]
        self.upstream.queue.return_value["queue_pending"] = [[i, key] for i, key in enumerate(ids)]
        with self.assertRaisesRegex(BridgeError, "queue is full"):
            self.bridge.generate("fourth")
        restarted = Bridge(self.root, self.settings, GRAPH)
        restarted.comfy = self.upstream
        self.assertEqual(restarted.status(ids[1])["status"], "queued")
        self.assertEqual(len(set(ids)), 3)

    def test_group_capacity_is_reserved_before_any_submission(self):
        self.upstream.queue.return_value["queue_running"] = [[0, "external"]]
        with self.assertRaisesRegex(BridgeError, "queue is full"):
            self.bridge.generate_many(["one", "two", "three"])
        self.assertEqual(self.bridge.store.active(), [])
        self.upstream.submit.assert_not_called()
        self.upstream.queue.return_value["queue_running"] = [[0, None]]
        with self.assertRaisesRegex(BridgeError, "verifiable"):
            self.bridge.generate_many(["one"])
        self.upstream.submit.assert_not_called()

    def test_group_retries_preserve_order_and_uncertain_ids(self):
        prompts = ["first", "second", "first"]
        key = str(uuid4())

        def submit(job, graph, outputs):
            if graph["1"]["inputs"]["text"] == "second":
                raise Offline("timeout")
            return {"prompt_id": job}

        self.upstream.submit.side_effect = submit
        result = self.bridge.generate_many(prompts, key)
        self.assertEqual([j["status"] for j in result["jobs"]], ["queued", "unconfirmed", "queued"])
        ids = [j["generation_id"] for j in result["jobs"]]
        self.assertEqual(len(set(ids)), 3)
        self.assertEqual([c.args[1]["1"]["inputs"]["text"] for c in self.upstream.submit.call_args_list], prompts)
        restart = Bridge(self.root, self.settings, GRAPH)
        restart.comfy = self.upstream
        self.upstream.queue.side_effect = Offline("offline")
        again = restart.generate_many(prompts, key)
        self.assertEqual([j["generation_id"] for j in again["jobs"]], ids)
        for changed in (prompts[:2], ["second", "first", "first"]):
            with self.assertRaisesRegex(BridgeError, "different"):
                restart.generate_many(changed, key)
        self.assertEqual(self.upstream.submit.call_count, 3)

    def test_group_validation_before_reservation(self):
        for prompts in ([], ["one", "  "], ["one"] * 4, ["one", None], "one"):
            with self.subTest(prompts=prompts), self.assertRaises(BridgeError):
                self.bridge.generate_many(prompts)
        self.assertEqual(self.bridge.store.active(), [])
        self.upstream.submit.assert_not_called()

    def test_competing_clients_cannot_split_a_group(self):
        other = Bridge(self.root, self.settings, GRAPH)
        other.comfy = self.upstream

        def submit(bridge):
            try:
                return bridge.generate_many(["one", "two"])
            except BridgeError as error:
                self.assertIn("queue is full", str(error))
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(submit, [self.bridge, other]))
        self.assertEqual(sum(r is not None for r in results), 1)
        self.assertEqual(self.upstream.submit.call_count, 2)

    def test_group_uses_one_image_when_batch_is_mapped(self):
        graph = copy.deepcopy(GRAPH)
        graph["1"]["inputs"]["batch_size"] = 4
        self.settings["fields"]["batch_size"] = ["1", "batch_size"]
        self.bridge = Bridge(self.root, self.settings, graph)
        self.bridge.comfy = self.upstream
        self.bridge.generate_many(["one", "two"])
        self.bridge.generate("three", batch_size=3)
        self.assertEqual([c.args[1]["1"]["inputs"]["batch_size"] for c in self.upstream.submit.call_args_list],
                         [1, 1, 3])

    def test_local_workflow_stays_unchanged_and_outputs_are_bound(self):
        first = self.bridge.generate("line one\nline two", seed=15)
        job, graph, outputs = self.upstream.submit.call_args.args
        self.assertEqual(job, first["generation_id"])
        self.assertEqual(graph["1"]["inputs"], {"text": "line one\nline two", "seed": 15})
        self.assertEqual(graph["2"]["inputs"]["filename_prefix"], f"comfy-chat-bridge/{job}")
        self.assertEqual(outputs, ["2"])
        self.assertEqual(GRAPH["1"]["inputs"]["text"], "Blank card")
        with self.assertRaisesRegex(BridgeError, "Map the width"):
            self.bridge.generate("anything", width=720)

    def test_cancel_targets_only_queued_job(self):
        job = self.bridge.generate("to cancel")["generation_id"]
        self.upstream.queue.return_value["queue_running"] = [[0, job]]
        self.assertEqual(self.bridge.cancel(job)["status"], "running")
        self.upstream.cancel_pending.assert_not_called()
        self.upstream.queue.return_value = {"queue_running": [], "queue_pending": [[0, job]]}
        self.upstream.cancel_pending.side_effect = lambda _: self.upstream.queue.return_value["queue_pending"].clear()
        self.assertEqual(self.bridge.cancel(job)["status"], "cancelled")
        self.upstream.cancel_pending.assert_called_once_with(job)

    def test_only_reserved_original_paths_and_png_bytes(self):
        job = self.bridge.generate("red card")["generation_id"]
        item = {"type": "output", "subfolder": "comfy-chat-bridge", "filename": f"{job}_00001_.png"}
        self.upstream.history.return_value = {"status": {"completed": True}, "outputs": {"2": {"images": [item]}}}
        with io.BytesIO() as output:
            Image.new("RGB", (16, 16), "red").save(output, format="PNG")
            original = output.getvalue()
        self.upstream.image.return_value = original
        meta, raw, mime = self.bridge.result(job, 1)
        self.assertEqual((raw, mime), (original, "image/png"))
        self.assertEqual((self.root / "originals" / meta["original_file"]).read_bytes(), original)
        self.upstream.image.side_effect = Offline("already saved")
        self.assertEqual(self.bridge.result(job, 1)[1], original)
        adapter = Comfy(self.settings["endpoint"])
        with patch.object(adapter, "_call") as call:
            for malicious in (dict(item, filename="..\\foreign.png"), dict(item, subfolder=".."),
                              dict(item, type="input"), dict(item, filename=f"{uuid4()}_00001_.png")):
                with self.assertRaises(BridgeError):
                    adapter.image(job, malicious)
            call.assert_not_called()

    def test_profile_has_no_literal_runtime_key_or_public_listener(self):
        value = profile(self.root, "tunnel_" + "0" * 32)
        self.assertEqual(value["control_plane"]["api_key"], "env:CONTROL_PLANE_API_KEY")
        self.assertEqual(value["health"]["listen_addr"], "127.0.0.1:0")
        self.assertIn("bridge.py", json.dumps(value))
