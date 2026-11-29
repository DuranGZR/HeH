"""Shared encoder with narrow slot, category and OOD heads; offline only."""

import inspect

import torch
from torch import nn

from heh_nlp.data_collator import LABELS


class MultiTaskModel(nn.Module):
    def __init__(self, encoder, categories):
        super().__init__()
        self.encoder = encoder
        self.input_names = set(inspect.signature(encoder.forward).parameters)
        hidden = encoder.config.hidden_size
        self.dropout = nn.Dropout(0.1)
        self.slots = nn.Linear(hidden, len(LABELS))
        self.category = nn.Linear(hidden, len(categories))
        self.ood = nn.Linear(hidden, 2)

    def forward(self, **inputs):
        hidden = self.encoder(
            **{k: v for k, v in inputs.items() if k in self.input_names}
        ).last_hidden_state
        tokens = self.dropout(hidden)
        pooled = tokens[:, 0]
        return {
            "slots": self.slots(tokens),
            "category": self.category(pooled),
            "ood": self.ood(pooled),
        }


def joint_loss(logits, labels, category, ood, weights):
    losses = {
        "slots": nn.functional.cross_entropy(
            logits["slots"].flatten(0, 1), labels.flatten(), ignore_index=-100
        ),
        "category": nn.functional.cross_entropy(
            logits["category"], category, weight=weights["category"]
        ),
        "ood": nn.functional.cross_entropy(logits["ood"], ood, weight=weights["ood"]),
    }
    return torch.stack(list(losses.values())).sum(), losses
