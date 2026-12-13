"""Offline correlation prototype. A native token and event-time interval must be independently verified."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Request:
    session: str
    token: int
    command: int
    address: tuple
    writer: str
    fence_us: int
    dispatch_steady_us: int
    deadline_steady_us: int
    dispatch_wall_us: int
    last_ack_us: int = 0


@dataclass(frozen=True)
class Ack:
    session: str
    native_token: int | None
    command: int
    address: tuple
    writer: str
    external: bool
    source_us: int
    receipt_us: int
    receipt_steady_us: int
    # Proven wall-time interval for native ACK generation, within this session.
    generation_wall_interval_us: tuple | None


def correlate(request, observations):
    """Return a uniquely evidenced ACK. Terminal result and fresh state are separate checks."""
    if (not request.session or not request.writer or type(request.token) is not int or request.token <= 0
            or not 0 < request.dispatch_wall_us <= request.fence_us
            or not 0 <= request.dispatch_steady_us < request.deadline_steady_us):
        return None
    candidates = []
    for ack in observations:
        if ((ack.session, ack.native_token, ack.command, ack.address, ack.writer) !=
                (request.session, request.token, request.command, request.address, request.writer)
                or ack.external or not request.dispatch_steady_us <= ack.receipt_steady_us < request.deadline_steady_us
                or not max(request.fence_us, request.last_ack_us) < ack.source_us <= ack.receipt_us
                or abs((ack.receipt_us - request.dispatch_wall_us) -
                       (ack.receipt_steady_us - request.dispatch_steady_us)) > 50_000
                or not isinstance(ack.generation_wall_interval_us, (tuple, list))
                or len(ack.generation_wall_interval_us) != 2
                or any(type(t) is not int for t in ack.generation_wall_interval_us)):
            continue
        lower_us, upper_us = ack.generation_wall_interval_us
        if request.fence_us < lower_us <= upper_us <= ack.receipt_us:
            candidates.append(ack)
    return candidates[0] if len(candidates) == 1 else None
