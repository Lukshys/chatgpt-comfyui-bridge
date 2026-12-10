"""Bounded requests to the owner-selected loopback ComfyUI process."""

import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from .config import BridgeError, OUTPUT_PREFIX, decode_json, endpoint


class UpstreamHTTP(BridgeError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Local ComfyUI rejected the request (HTTP {code}).")


class Offline(BridgeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


MAX_IMAGE = 28 * 1024 * 1024


class Comfy:
    def __init__(self, address):
        self.address = endpoint(address)
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def _call(self, path, *, body=None, limit=12 * 1024 * 1024, timeout=5):
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(self.address + path, data=payload,
                                         headers={"Content-Type": "application/json"} if payload else {})
        try:
            with self.opener.open(request, timeout=timeout) as response:
                result = response.read(limit + 1)
        except urllib.error.HTTPError as error:
            error.close()
            raise UpstreamHTTP(error.code) from None
        except (OSError, http.client.HTTPException):
            raise Offline("ComfyUI did not respond. Check that it is open at the address in Setup.") from None
        if len(result) > limit:
            raise BridgeError("ComfyUI returned more data than the bridge can safely handle.")
        return result

    def json(self, path, **options):
        parsed = decode_json(self._call(path, **options))
        if not isinstance(parsed, dict):
            raise BridgeError("ComfyUI returned an unexpected response. Check your ComfyUI version.")
        return parsed

    def stats(self, timeout=5):
        status = self.json("/system_stats", timeout=timeout)
        if not isinstance(status.get("system"), dict):
            raise BridgeError("The configured address did not respond as ComfyUI.")

    def nodes(self):
        return self.json("/object_info", limit=24 * 1024 * 1024)

    def queue(self):
        queues = self.json("/queue")
        if any(not isinstance(queues.get(key), list) for key in ("queue_running", "queue_pending")):
            raise BridgeError("ComfyUI did not return queue state.")
        return queues

    def submit(self, job_id, graph, outputs):
        return self.json("/prompt", body={"prompt": graph, "prompt_id": job_id,
                                          "partial_execution_targets": outputs}, timeout=15)

    def history(self, job_id):
        return self.json("/history/" + job_id).get(job_id)

    def cancel_pending(self, job_id):
        self._call("/queue", body={"delete": [job_id]}, limit=4096)

    def image(self, job_id, item):
        if not isinstance(item, dict):
            raise BridgeError("ComfyUI returned an invalid image reference.")
        filename = item.get("filename", "")
        subfolder = item.get("subfolder", "")
        if (item.get("type") != "output" or subfolder != OUTPUT_PREFIX or not isinstance(filename, str)
                or re.fullmatch(re.escape(job_id) + r"_\d{1,12}_?\.(?:png|jpg|jpeg|webp)", filename, re.I) is None):
            raise BridgeError("The image did not match this job's reserved output location.")
        query = urllib.parse.urlencode({"filename": filename, "subfolder": subfolder, "type": "output"})
        return self._call("/view?" + query, limit=MAX_IMAGE, timeout=8)


def queue_has(queue, key, job_id):
    return any(isinstance(item, list) and len(item) >= 2 and item[1] == job_id for item in queue[key])
