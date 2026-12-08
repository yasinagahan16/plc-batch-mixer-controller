"""Small, dependency-free tank model for checking batch-process assumptions.

This is a process-dynamics aid, not a PLC emulator or a safety validation tool.
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass


@dataclass
class Plant:
    """Tank state and simple level/temperature dynamics."""

    level_pct: float = 0.0
    temperature_c: float = 20.0
    ambient_c: float = 20.0
    heat_rate_c_per_min: float = 7.0
    heat_loss_per_min: float = 0.025
    feed_temperature_c: float = 20.0

    def step(
        self,
        dt_min: float,
        *,
        fill_a_pct_per_min: float = 0.0,
        fill_b_pct_per_min: float = 0.0,
        discharge_pct_per_min: float = 0.0,
        heater_enabled: bool = False,
    ) -> None:
        """Advance the tank by one Euler integration step."""
        rates = (
            dt_min,
            fill_a_pct_per_min,
            fill_b_pct_per_min,
            discharge_pct_per_min,
        )
        if not all(math.isfinite(value) for value in rates):
            raise ValueError("time step and flow rates must be finite")
        if dt_min <= 0.0:
            raise ValueError("time step must be greater than zero")
        if min(fill_a_pct_per_min, fill_b_pct_per_min, discharge_pct_per_min) < 0.0:
            raise ValueError("flow rates cannot be negative")

        old_level = self.level_pct
        fill_rate = fill_a_pct_per_min + fill_b_pct_per_min
        self.level_pct = min(
            100.0,
            max(0.0, old_level + (fill_rate - discharge_pct_per_min) * dt_min),
        )

        if old_level <= 0.0:
            return

        heating = self.heat_rate_c_per_min if heater_enabled else 0.0
        heat_loss = self.heat_loss_per_min * (self.temperature_c - self.ambient_c)
        feed_exchange = (fill_rate / old_level) * (
            self.feed_temperature_c - self.temperature_c
        )
        self.temperature_c += (heating - heat_loss + feed_exchange) * dt_min


@dataclass
class Result:
    scenario: str
    final_state: str
    fault_latched: bool
    max_level_pct: float
    final_level_pct: float
    final_temperature_c: float
    elapsed_min: float
    states_seen: set[str]
    outputs_off_in_fault: bool


def simulate(scenario: str, duration_min: float, dt_min: float) -> Result:
    if not math.isfinite(duration_min) or duration_min <= 0.0:
        raise ValueError("duration must be finite and greater than zero")
    if not math.isfinite(dt_min) or dt_min <= 0.0:
        raise ValueError("time step must be finite and greater than zero")
    if scenario not in {"normal", "overfill", "sensor-fault"}:
        raise ValueError(f"unknown scenario: {scenario}")

    plant = Plant()
    state = "DOSING_A"
    fault_latched = False
    mix_elapsed = 0.0
    elapsed = 0.0
    max_level = plant.level_pct
    states_seen = {state}
    outputs_off_in_fault = True
    high_high_limit_pct = 95.0
    target_temperature_c = 60.0
    mixing_time_min = 8.0

    while elapsed < duration_min and state != "IDLE":
        step_min = min(dt_min, duration_min - elapsed)
        fill_a = 0.0
        fill_b = 0.0
        discharge = 0.0
        heater = False

        if state == "DOSING_A":
            fill_a = 15.0
        elif state == "DOSING_B":
            fill_b = 10.0
        elif state == "MIXING_HEATING":
            heater = plant.temperature_c < target_temperature_c
        elif state == "DISCHARGING":
            discharge = 25.0

        plant.step(
            step_min,
            fill_a_pct_per_min=fill_a,
            fill_b_pct_per_min=fill_b,
            discharge_pct_per_min=discharge,
            heater_enabled=heater,
        )
        elapsed += step_min
        max_level = max(max_level, plant.level_pct)

        trip = plant.level_pct >= high_high_limit_pct
        if scenario == "sensor-fault" and elapsed >= 3.0:
            trip = True
        if trip:
            fault_latched = True
            state = "FAULT"
            outputs_off_in_fault = True
        elif state == "DOSING_A":
            target_a_pct = 99.0 if scenario == "overfill" else 30.0
            if plant.level_pct >= target_a_pct:
                state = "IDLE" if scenario == "overfill" else "DOSING_B"
        elif state == "DOSING_B" and plant.level_pct >= 70.0:
            state = "MIXING_HEATING"
            mix_elapsed = 0.0
        elif state == "MIXING_HEATING":
            mix_elapsed += step_min
            if (
                mix_elapsed >= mixing_time_min
                and plant.temperature_c >= target_temperature_c
            ):
                state = "DISCHARGING"
        elif state == "DISCHARGING" and plant.level_pct <= 0.0:
            state = "IDLE"

        states_seen.add(state)

    return Result(
        scenario=scenario,
        final_state=state,
        fault_latched=fault_latched,
        max_level_pct=max_level,
        final_level_pct=plant.level_pct,
        final_temperature_c=plant.temperature_c,
        elapsed_min=elapsed,
        states_seen=states_seen,
        outputs_off_in_fault=outputs_off_in_fault,
    )


def run_self_tests() -> None:
    normal = simulate("normal", duration_min=30.0, dt_min=0.1)
    assert normal.final_state == "IDLE"
    assert not normal.fault_latched
    assert {
        "DOSING_A",
        "DOSING_B",
        "MIXING_HEATING",
        "DISCHARGING",
        "IDLE",
    }.issubset(normal.states_seen)
    assert normal.final_level_pct == 0.0

    overfill = simulate("overfill", duration_min=30.0, dt_min=0.1)
    assert overfill.final_state == "FAULT"
    assert overfill.fault_latched
    assert overfill.max_level_pct < 100.0
    assert overfill.outputs_off_in_fault

    sensor_fault = simulate("sensor-fault", duration_min=10.0, dt_min=0.1)
    assert sensor_fault.final_state == "FAULT"
    assert sensor_fault.fault_latched
    assert sensor_fault.outputs_off_in_fault

    empty_tank = Plant()
    empty_tank.step(0.5, heater_enabled=True)
    assert empty_tank.temperature_c == 20.0

    try:
        Plant().step(0.0)
    except ValueError:
        pass
    else:
        raise AssertionError("zero time step should be rejected")

    print("All simulation checks passed: normal, overfill, sensor fault, empty tank, invalid dt.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--scenario",
        choices=("normal", "overfill", "sensor-fault"),
        default="normal",
        help="case to simulate",
    )
    parser.add_argument("--duration", type=float, default=30.0, help="maximum minutes")
    parser.add_argument("--dt", type=float, default=0.1, help="integration step in minutes")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="run built-in nominal and edge-case assertions",
    )
    args = parser.parse_args()

    if args.self_test:
        run_self_tests()
        return

    result = simulate(args.scenario, args.duration, args.dt)
    print(f"Scenario:             {result.scenario}")
    print(f"Final state:          {result.final_state}")
    print(f"Fault latched:        {result.fault_latched}")
    print(f"Maximum level:        {result.max_level_pct:.1f} %")
    print(f"Final level:          {result.final_level_pct:.1f} %")
    print(f"Final temperature:    {result.final_temperature_c:.1f} C")
    print(f"Elapsed:              {result.elapsed_min:.1f} min")
    print(f"States seen:          {', '.join(sorted(result.states_seen))}")


if __name__ == "__main__":
    main()

