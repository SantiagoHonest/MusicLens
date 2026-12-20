"""Shared protocol for model runners.

A runner reads a JSON request, prints one JSON object per line with its progress and writes
a JSON result. It runs in its own process so the operating system reclaims all memory at exit.
"""

import json
import os
import resource
import sys
import time
from pathlib import Path


def report(**fields):
    print(json.dumps(fields), flush=True)


def pick_device(requested, smoke_test):
    """Use MPS only when it reproduces a CPU result on a tiny input; otherwise stay on CPU."""
    import torch

    if requested == "cpu" or not torch.backends.mps.is_available():
        return "cpu", None if requested == "cpu" else "MPS no disponible; se usó CPU."
    try:
        difference = smoke_test(torch)
    except Exception as error:  # any failure here means MPS is not usable for this model
        return "cpu", f"La prueba de MPS falló ({type(error).__name__}); se usó CPU."
    if difference > 1e-2:
        return "cpu", f"MPS difiere de CPU ({difference:.4f}); se usó CPU."
    return "mps", None


def conv_smoke_test(torch):
    """Largest relative MPS/CPU difference over the operations these models rely on."""
    torch.manual_seed(0)
    signal = torch.randn(1, 2, 4096)
    layer = torch.nn.Conv1d(2, 8, 8, stride=4)
    attention = torch.nn.MultiheadAttention(8, 2, batch_first=True).eval()

    def forward(device):
        hidden = layer.to(device)(signal.to(device)).transpose(1, 2)
        return attention.to(device)(hidden, hidden, hidden)[0].detach().cpu()

    reference = forward("cpu")
    return float((forward("mps") - reference).abs().max() / reference.abs().max())


def main(run):
    request = json.loads(Path(sys.argv[1]).read_text())
    threads = str(request.get("threads", 4))
    os.environ.setdefault("OMP_NUM_THREADS", threads)
    # The analysis never touches the network: weights are always explicit local paths.
    os.environ["HF_HUB_OFFLINE"] = "1"
    started = time.time()
    result = run(request)
    result["seconds"] = round(time.time() - started, 2)
    result["peakRssMb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6)
    target = Path(request["resultPath"])
    temporary = target.with_suffix(".partial")
    temporary.write_text(json.dumps(result))
    temporary.replace(target)
    report(progress=1.0)
