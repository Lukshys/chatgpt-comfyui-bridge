"""A model-free, deterministic test node for a disposable ComfyUI only."""

from hashlib import sha256
import time

import torch


class TestColorCard:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"text": ("STRING", {"default": "color card"}),
                             "seed": ("INT", {"default": 1, "min": 0, "max": 2**63 - 1})}}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "draw"
    CATEGORY = "Bridge test fixtures"

    def draw(self, text, seed):
        if text == "Hold queue for cancellation test":
            time.sleep(5)
        colors = sha256(f"{text}|{seed}".encode()).digest()
        result = torch.zeros((1, 64, 64, 3), dtype=torch.float32)
        for index in range(4):
            column = index * 16
            color = torch.tensor(list(colors[index * 3:index * 3 + 3])) / 255
            result[:, :, column:column + 16, :] = color
        return (result,)


NODE_CLASS_MAPPINGS = {"BridgeTestColorCard": TestColorCard}
