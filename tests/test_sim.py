from __future__ import annotations

import numpy as np

from vision_console.sim.source import SimulatedSource


def test_simulated_source_shapes_and_types() -> None:
    sim = SimulatedSource()
    pkt = sim.next()

    assert pkt.rgb.dtype == np.uint8
    assert pkt.rgb.ndim == 3 and pkt.rgb.shape[2] == 3

    assert pkt.depth_m.dtype == np.float32
    assert pkt.depth_m.ndim == 2
    assert pkt.depth_m.shape[:2] == pkt.rgb.shape[:2]

    # should contain some valid depth
    assert float(np.count_nonzero(pkt.depth_m > 0)) > 0
    assert pkt.device_serial == "SIM"
