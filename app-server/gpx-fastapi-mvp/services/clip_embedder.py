import os
from typing import List

import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

CLIP_MODEL_NAME = os.getenv(
    "CLIP_MODEL_NAME",
    "openai/clip-vit-base-patch32",
)

_clip_model = None
_clip_processor = None
_clip_device = "cuda" if torch.cuda.is_available() else "cpu"


def get_clip():
    global _clip_model
    global _clip_processor

    if _clip_model is None or _clip_processor is None:
        _clip_model = CLIPModel.from_pretrained(CLIP_MODEL_NAME).to(
            _clip_device
        )

        _clip_processor = CLIPProcessor.from_pretrained(
            CLIP_MODEL_NAME
        )

        _clip_model.eval()

    return _clip_model, _clip_processor


def embed_image(image_path: str) -> List[float]:
    model, processor = get_clip()

    image = Image.open(image_path).convert("RGB")

    inputs = processor(
        images=image,
        return_tensors="pt",
    ).to(_clip_device)

    with torch.no_grad():
        features = model.get_image_features(**inputs)
        features = features / features.norm(
            dim=-1,
            keepdim=True,
        )

    return (
        features[0]
        .cpu()
        .numpy()
        .astype(float)
        .tolist()
    )


def embed_text(query: str) -> List[float]:
    model, processor = get_clip()

    inputs = processor(
        text=[query],
        return_tensors="pt",
        padding=True,
    ).to(_clip_device)

    with torch.no_grad():
        features = model.get_text_features(**inputs)
        features = features / features.norm(
            dim=-1,
            keepdim=True,
        )

    return (
        features[0]
        .cpu()
        .numpy()
        .astype(float)
        .tolist()
    )