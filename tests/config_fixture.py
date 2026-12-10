import hashlib
import json


GRAPH = {
    "1": {"class_type": "BridgeTestColorCard", "inputs": {"text": "Blank card", "seed": 1}},
    "2": {"class_type": "SaveImage", "inputs": {"filename_prefix": "Orig", "images": ["1", 0]}},
}
RAW = json.dumps(GRAPH, indent=2).encode()


def settings(port):
    return {"version": 1, "endpoint": f"http://127.0.0.1:{port}", "fields": {
        "prompt": ["1", "text"], "seed": ["1", "seed"]}, "outputs": ["2"],
        "workflow_sha256": hashlib.sha256(RAW).hexdigest()}
