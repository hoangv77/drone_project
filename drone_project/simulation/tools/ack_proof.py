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


def integers(record, names):
    return all(type(getattr(record, name)) is int for name in names)


def identity(record, token):
    return (record.session, token, record.command, record.address, record.writer)


def correlate(request, observations):
    """Return one correlation, not command success or a verified mapping/token.

    A complete bounded observation window and independent token/interval evidence
    are caller obligations. Ambiguous same-identity observations fail closed even
    when one is malformed or falls outside the time fences.
    """
    if (not isinstance(request, Request)
            or not isinstance(request.session, str) or not request.session
            or not isinstance(request.writer, str) or not request.writer
            or not integers(request, ('token', 'command', 'fence_us', 'dispatch_steady_us',
                                      'deadline_steady_us', 'dispatch_wall_us', 'last_ack_us'))
            or request.token <= 0 or request.command <= 0 or request.last_ack_us < 0
            or not isinstance(request.address, tuple) or len(request.address) != 2
            or any(type(t) is not int or t <= 0 for t in request.address)
            or not 0 < request.dispatch_wall_us <= request.fence_us
            or not 0 <= request.dispatch_steady_us < request.deadline_steady_us):
        return None
    if not isinstance(observations, (list, tuple)):
        return None
    echoes = []
    for ack in observations:
        # A malformed record cannot establish uniqueness of the evidence window.
        if (not isinstance(ack, Ack)
                or not integers(ack, ('native_token', 'command', 'source_us', 'receipt_us', 'receipt_steady_us'))
                or type(ack.external) is not bool
                or not isinstance(ack.session, str) or not ack.session
                or not isinstance(ack.writer, str) or not ack.writer
                or not isinstance(ack.address, tuple) or len(ack.address) != 2
                or any(type(t) is not int or t <= 0 for t in ack.address)):
            return None
        if identity(ack, ack.native_token) == identity(request, request.token):
            echoes.append(ack)
    if len(echoes) != 1:
        return None
    ack = echoes[0]
    if (ack.external or not request.dispatch_steady_us <= ack.receipt_steady_us < request.deadline_steady_us
            or not max(request.fence_us, request.last_ack_us) < ack.source_us <= ack.receipt_us
            or abs((ack.receipt_us - request.dispatch_wall_us) -
                   (ack.receipt_steady_us - request.dispatch_steady_us)) > 50_000
            or not isinstance(ack.generation_wall_interval_us, (tuple, list))
            or len(ack.generation_wall_interval_us) != 2
            or any(type(t) is not int for t in ack.generation_wall_interval_us)):
        return None
    lower_us, upper_us = ack.generation_wall_interval_us
    return ack if request.fence_us < lower_us <= upper_us <= ack.receipt_us else None
