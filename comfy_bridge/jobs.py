"""Persistent admission, status and exact output retrieval."""

from contextlib import closing
import copy
import hashlib
import io
import json
import secrets
import sqlite3
import time
from uuid import UUID, uuid4, uuid5

from PIL import Image, UnidentifiedImageError

from .comfy import Comfy, MAX_IMAGE, Offline, UpstreamHTTP, queue_has
from .config import BridgeError, OUTPUT_PREFIX, atomic_write, reachable_graph


ACTIVE = {"submitting", "unconfirmed", "queued", "running"}
TERMINAL = {"completed", "cancelled", "failed"}
LIMIT = 3
JOB_LIMIT = 5000
MAX_INLINE = 4 * 1024 * 1024
MAX_PIXELS = 16_777_216
MAX_IMAGES = 16
SUFFIX = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}
MIME = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


def uid(value):
    try:
        return str(UUID(value))
    except (TypeError, ValueError, AttributeError):
        raise BridgeError("Use the UUID returned for this generation.") from None


def clean_text(value, label, *, allow_empty=False):
    if (not isinstance(value, str) or len(value) > 4000 or any(ord(c) < 32 and c not in "\t\r\n" for c in value)
            or (not allow_empty and not value.strip())):
        raise BridgeError(f"Enter a {label} of no more than 4,000 characters.")
    return value


class JobStore:
    def __init__(self, root):
        self.path = root / "jobs.sqlite3"
        with self.open() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, idem TEXT UNIQUE NOT NULL, request_hash TEXT NOT NULL,
                upstream TEXT, state TEXT NOT NULL, created REAL NOT NULL,
                endpoint TEXT NOT NULL, outputs TEXT NOT NULL, images TEXT, detail TEXT
            )""")

    def open(self):
        db = sqlite3.connect(self.path, timeout=7, isolation_level=None)
        db.row_factory = sqlite3.Row
        return closing(db)

    def existing(self, requests):
        with self.open() as db:
            return self._existing(db, requests)

    @staticmethod
    def _existing(db, requests):
        rows = []
        for idem, signature in requests:
            row = db.execute("SELECT * FROM jobs WHERE idem=?", (idem,)).fetchone()
            if row is not None:
                if row["request_hash"] != signature:
                    raise BridgeError("This retry key is already bound to different generation settings.")
                rows.append(dict(row))
        if rows and len(rows) != len(requests):
            raise BridgeError("The saved request is incomplete. Check the local job database before retrying.")
        return rows

    def reserve(self, requests, address, outputs, active_external):
        with self.open() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = self._existing(db, requests)
            if existing:
                return existing, False
            if db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] + len(requests) > JOB_LIMIT:
                raise BridgeError("The local job database reached its limit. Back it up before making a fresh profile.")
            states = list(ACTIVE)
            placeholders = ",".join("?" for _ in states)
            locally_active = db.execute(
                f"SELECT id, upstream FROM jobs WHERE state IN ({placeholders})", states).fetchall()
            reservations = {row["upstream"] or row["id"] for row in locally_active}
            if len(reservations | active_external) + len(requests) > LIMIT:
                raise BridgeError("The image queue is full. Wait for enough slots before submitting this request.")
            ids = []
            for idem, signature in requests:
                new_id = str(uuid4())
                db.execute("INSERT INTO jobs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           (new_id, idem, signature, None, "submitting", time.time(), address,
                            json.dumps(outputs), None, None))
                ids.append(new_id)
            db.commit()
            return [self.get(job_id) for job_id in ids], True

    def get(self, job_id):
        with self.open() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise BridgeError("There is no generation with that ID in this local bridge.")
        return dict(row)

    def active(self):
        with self.open() as db:
            return [row[0] for row in db.execute(
                "SELECT id FROM jobs WHERE state IN ('submitting','unconfirmed','queued','running')").fetchall()]

    def update(self, row, state, detail=None, upstream=None, images=None):
        with self.open() as db:
            db.execute("""UPDATE jobs SET state=?, detail=?, upstream=COALESCE(?, upstream),
                images=COALESCE(?, images) WHERE id=? AND state=?
                AND COALESCE(upstream, '')=COALESCE(?, '')""",
                       (state, detail, upstream, json.dumps(images) if images is not None else None,
                        row["id"], row["state"], row["upstream"]))
        return self.get(row["id"])


def public(row):
    result = {"generation_id": row["id"], "status": row["state"], "retry_key": row["idem"]}
    if row["images"] is not None:
        result["image_count"] = len(json.loads(row["images"]))
    if row["detail"]:
        result["message"] = row["detail"]
    return result


class Bridge:
    def __init__(self, root, settings, graph):
        self.root = root
        self.settings = settings
        self.graph = reachable_graph(graph, settings["outputs"])
        self.comfy = Comfy(settings["endpoint"])
        self.store = JobStore(root)

    def _graph(self, job_id, prompt, negative_prompt, seed, width, height, batch_size):
        prompt = clean_text(prompt, "prompt")
        if negative_prompt is not None:
            negative_prompt = clean_text(negative_prompt, "negative prompt", allow_empty=True)
        values = {"prompt": prompt, "negative": negative_prompt, "seed": seed,
                  "width": width, "height": height, "batch_size": batch_size}
        ranges = {"seed": (0, 2**63 - 1), "width": (64, 2048), "height": (64, 2048), "batch_size": (1, 4)}
        graph = copy.deepcopy(self.graph)
        for role, value in values.items():
            if value is None:
                continue
            if role not in self.settings["fields"]:
                raise BridgeError(f"Map the {role} input in Setup before using it.")
            if role in ranges and (type(value) is not int or not ranges[role][0] <= value <= ranges[role][1]):
                raise BridgeError(f"{role} must be an integer from {ranges[role][0]} to {ranges[role][1]}.")
            if role in {"width", "height"} and value % 8:
                raise BridgeError("Width and height must be multiples of eight.")
            key, field = self.settings["fields"][role]
            graph[key]["inputs"][field] = value
        if "seed" in self.settings["fields"] and seed is None:
            key, field = self.settings["fields"]["seed"]
            graph[key]["inputs"][field] = secrets.randbits(63)
        for key in self.settings["outputs"]:
            graph[key]["inputs"]["filename_prefix"] = f"{OUTPUT_PREFIX}/{job_id}"
        return graph

    def generate(self, prompt, negative_prompt=None, seed=None, width=None, height=None,
                 batch_size=None, retry_key=None):
        key = str(uuid4()) if retry_key is None else uid(retry_key)
        values = (prompt, negative_prompt, seed, width, height, batch_size)
        signature = hashlib.sha256(json.dumps((self.settings, values), sort_keys=True).encode()).hexdigest()
        return self._generate([(key, signature)], [values])[0]

    def generate_many(self, prompts, retry_key=None):
        if not isinstance(prompts, list) or not 1 <= len(prompts) <= LIMIT:
            raise BridgeError("Supply one to three prompts in order.")
        key = str(uuid4()) if retry_key is None else uid(retry_key)
        prompts = [clean_text(prompt, "prompt") for prompt in prompts]
        batch_size = 1 if "batch_size" in self.settings["fields"] else None
        values = [(prompt, None, None, None, None, batch_size) for prompt in prompts]
        # Bind every slot to the entire ordered request, including duplicate prompts.
        requests = []
        for index in range(len(prompts)):
            idem = key if index == 0 else str(uuid5(UUID(key), f"image:{index}"))
            data = ("generate_images", self.settings, prompts, index)
            requests.append((idem, hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()))
        jobs = self._generate(requests, values)
        for job in jobs:
            job.pop("retry_key")
        return {"retry_key": key, "jobs": jobs}

    def _generate(self, requests, values):
        graphs = [self._graph("pending", *args) for args in values]
        existing = self.store.existing(requests)
        if existing:
            return [self.status(row["id"]) for row in existing]
        for recent in self.store.active():
            self._status(recent)
        queues = self.comfy.queue()
        occupied = set()
        for items in (queues["queue_running"], queues["queue_pending"]):
            for item in items:
                if not isinstance(item, list) or len(item) < 2 or not isinstance(item[1], str) or not item[1].strip():
                    raise BridgeError("ComfyUI did not return a verifiable queue.")
                occupied.add(item[1])
        rows, created = self.store.reserve(requests, self.comfy.address, self.settings["outputs"], occupied)
        if not created:
            return [self.status(row["id"]) for row in rows]
        return [self._submit(row, graph) for row, graph in zip(rows, graphs, strict=True)]

    def _submit(self, row, graph):
        job_id = row["id"]
        for output in self.settings["outputs"]:
            graph[output]["inputs"]["filename_prefix"] = f"{OUTPUT_PREFIX}/{job_id}"
        try:
            response = self.comfy.submit(job_id, graph, self.settings["outputs"])
            upstream = uid(response.get("prompt_id"))
        except UpstreamHTTP as error:
            if error.code in (400, 422):
                return public(self.store.update(row, "failed", "ComfyUI rejected this graph. Run the original in ComfyUI to see its validation details."))
            return self._unknown(row)
        except BridgeError:
            return self._unknown(row)
        return public(self.store.update(row, "queued", upstream=upstream))

    def _unknown(self, row):
        return public(self.store.update(row, "unconfirmed",
            "ComfyUI did not confirm submission. Check status with this ID. Replaying the same retry key will not submit twice."))

    def _status(self, job_id):
        row = self.store.get(uid(job_id))
        if row["state"] in TERMINAL:
            return row
        if row["endpoint"] != self.comfy.address:
            return row | {"detail": "This job belongs to the previous ComfyUI address."}
        upstream = row["upstream"] or row["id"]
        try:
            history = self.comfy.history(upstream)
            if history is not None:
                return self._complete(row, history)
            queues = self.comfy.queue()
        except BridgeError:
            return row | {"detail": "ComfyUI state is temporarily unavailable. Check again without generating a new job."}
        if queue_has(queues, "queue_running", upstream):
            return self.store.update(row, "running", upstream=upstream)
        if queue_has(queues, "queue_pending", upstream):
            return self.store.update(row, "queued", upstream=upstream)
        if row["state"] == "submitting" and time.time() - row["created"] < 20:
            return row
        return self.store.update(row, "unconfirmed",
            "The job is absent from ComfyUI queue and history. Check your local ComfyUI before starting a replacement.")

    def _complete(self, row, history):
        if not isinstance(history, dict) or not isinstance(history.get("status"), dict):
            return row | {"detail": "Invalid ComfyUI history response."}
        upstream_status = history["status"]
        if upstream_status.get("status_str") == "error":
            if any(isinstance(event, list) and event and event[0] == "execution_interrupted"
                   for event in upstream_status.get("messages", ())):
                return self.store.update(row, "cancelled")
            return self.store.update(row, "failed", "ComfyUI failed during rendering. Check its local window for details.")
        if upstream_status.get("completed") is not True:
            return row
        outputs = history.get("outputs", {})
        images = [image for key in json.loads(row["outputs"])
                  for image in outputs.get(key, {}).get("images", ()) if isinstance(image, dict)]
        if not images:
            return self.store.update(row, "failed", "No original image was returned by the selected Save Image nodes.")
        if len(images) > MAX_IMAGES:
            return self.store.update(row, "failed", "Too many images were returned. Lower the workflow batch size.")
        return self.store.update(row, "completed", images=images)

    def status(self, job_id):
        return public(self._status(job_id))

    def cancel(self, job_id):
        row = self._status(job_id)
        if row["state"] != "queued" or row["endpoint"] != self.comfy.address:
            return public(row) | {"message": "Only an exact job that is still queued can be cancelled here."}
        upstream = row["upstream"] or row["id"]
        self.comfy.cancel_pending(upstream)
        if self.comfy.history(upstream) is not None:
            return self.status(job_id)
        state = self.comfy.queue()
        if queue_has(state, "queue_running", upstream) or queue_has(state, "queue_pending", upstream):
            return self.status(job_id)
        # Recheck completion after reading the queue to cover the finish/cancel race.
        if self.comfy.history(upstream) is not None:
            return self.status(job_id)
        return public(self.store.update(row, "cancelled"))

    def result(self, job_id, image_index):
        row = self._status(job_id)
        if row["state"] != "completed":
            return public(row), None, None
        images = json.loads(row["images"])
        if type(image_index) is not int or not 1 <= image_index <= len(images):
            raise BridgeError(f"Choose an image number from 1 to {len(images)}.")
        folder = self.root / "originals"
        folder.mkdir(exist_ok=True)
        stem = f"{row['id']}-{image_index}"
        candidates = [folder / (stem + "." + extension) for extension in MIME]
        existing = next((path for path in candidates if path.is_file()), None)
        if existing:
            with existing.open("rb") as stream:
                raw = stream.read(MAX_IMAGE + 1)
        elif row["endpoint"] == self.comfy.address:
            raw = self.comfy.image(row["id"], images[image_index - 1])
        else:
            raise BridgeError("This original is on the previous ComfyUI instance.")
        if len(raw) > MAX_IMAGE:
            raise BridgeError("This original exceeds the 28 MiB download limit. Find it in ComfyUI's output folder.")
        try:
            with Image.open(io.BytesIO(raw)) as original:
                suffix = SUFFIX.get(original.format)
                dimensions = original.size
                if not suffix or dimensions[0] * dimensions[1] > MAX_PIXELS:
                    raise BridgeError("The image format or size is outside the supported limits.")
                original.verify()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise BridgeError("ComfyUI returned a damaged or unsupported image.") from None
        target = folder / (stem + "." + suffix)
        if not existing:
            atomic_write(target, raw)
        metadata = public(row) | {"image_index": image_index, "original_file": target.name,
            "original_sha256": hashlib.sha256(raw).hexdigest(), "original_bytes": len(raw),
            "width": dimensions[0], "height": dimensions[1], "original_mime": MIME[suffix]}
        if len(raw) <= MAX_INLINE:
            return metadata | {"delivery": "original"}, raw, MIME[suffix]
        try:
            with Image.open(io.BytesIO(raw)) as original:
                original.thumbnail((1200, 1200))
                with io.BytesIO() as buffer:
                    original.convert("RGB").save(buffer, "JPEG", quality=85)
                    preview = buffer.getvalue()
        except (OSError, ValueError):
            return metadata | {"delivery": "saved_locally"}, None, None
        return metadata | {"delivery": "preview", "message": "Use Open originals in Setup for the unchanged PNG, JPEG or WebP."}, preview, "image/jpeg"
