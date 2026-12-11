"""A deterministic synthetic settlement book. Seeded, no network, no clock."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .model import CAUSE_FIX_DAYS, CAUSE_WEIGHTS, CAUSES, BUSINESS_DAYS, Fail, Instruction

COUNTERPARTIES = tuple(f"CP-{n:02d}" for n in range(1, 15))
GROUPS = ("liquid", "illiquid", "sme")
GROUP_WEIGHTS = (70, 20, 10)
GROUP_FAIL_BPS = {"liquid": 280, "illiquid": 500, "sme": 550}  # per 10,000 instructions


@dataclass(frozen=True)
class Book:
    seed: int
    days: int
    per_day: int
    instructions: tuple[Instruction, ...]
    fails: tuple[Fail, ...]

    @property
    def notional_cents(self) -> int:
        return sum(i.cents for i in self.instructions)

    @property
    def failed_instructions(self) -> int:
        return len(self.fails)

    @property
    def fail_cents(self) -> int:
        return sum(f.instruction.cents for f in self.fails)


def build_book(seed: int = 20261211, days: int = BUSINESS_DAYS, per_day: int = 400) -> Book:
    rng = random.Random(seed)
    instructions: list[Instruction] = []
    fails: list[Fail] = []
    next_id = 0

    for day in range(days - 2):          # intended settlement runs two days later
        count = max(0, rng.randint(per_day - 70, per_day + 70))
        for _ in range(count):
            group = rng.choices(GROUPS, weights=GROUP_WEIGHTS, k=1)[0]
            cents = int(rng.lognormvariate(math.log(18_000_000), 0.9))
            cents = min(max(cents, 50_000), 2_000_000_000)
            ins = Instruction(
                id=next_id,
                isd=day + 2,
                cents=cents,
                group=group,
                counterparty=rng.choice(COUNTERPARTIES),
            )
            instructions.append(ins)
            next_id += 1

            if rng.randrange(10_000) < GROUP_FAIL_BPS[group]:
                cause = rng.choices(CAUSES, weights=CAUSE_WEIGHTS, k=1)[0]
                lo, hi = CAUSE_FIX_DAYS[cause]
                deliverable = rng.randint(5_500, 9_500)
                if cause == "corporate_action":
                    deliverable = rng.randint(3_500, 7_500)
                fails.append(
                    Fail(
                        instruction=ins,
                        cause=cause,
                        fix_days=rng.randint(lo, hi),
                        deliverable_bps=deliverable,
                    )
                )

    fails.sort(key=lambda f: (f.instruction.isd, f.instruction.id))
    return Book(
        seed=seed,
        days=days,
        per_day=per_day,
        instructions=tuple(instructions),
        fails=tuple(fails),
    )
