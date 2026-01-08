from dataclasses import dataclass
import math
from collections import deque

PWM_CENTER = 1500
PWM_MIN = 1000
PWM_MAX = 2000

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def exp_smooth(current, target, dt, tau):
    if tau <= 0:
        return target
    a = 1.0 - math.exp(-dt / tau)
    return current + (target - current) * a

@dataclass
class AxisState:
    x: float = 0.0
    hold_t: float = 0.0

class Controller:
    def __init__(self,
                 stick_mode=1,
                 ch_roll=1, ch_pitch=2, ch_thr=3, ch_yaw=4, ch_3pos=6,
                 tau=0.10, ramp_time=0.20,
                 range_roll=400, range_pitch=400, range_thr=400, range_yaw=400):
        self.stick_mode = stick_mode
        self.pressed = set()
        self.events = deque()

        self.ch_roll = ch_roll
        self.ch_pitch = ch_pitch
        self.ch_thr = ch_thr
        self.ch_yaw = ch_yaw
        self.ch_3pos = ch_3pos

        self.tau = tau
        self.ramp_time = ramp_time

        self.range_roll = range_roll
        self.range_pitch = range_pitch
        self.range_thr = range_thr
        self.range_yaw = range_yaw

        self.axes = {
            "roll": AxisState(),
            "pitch": AxisState(),
            "yaw": AxisState(),
            "thr": AxisState(),
        }

        self.ch3pos_levels = [1100, 1500, 1900]
        self.ch3pos_idx = 0

        self.mode_cycle = ["LOITER", "GUIDED", "ALT_HOLD"]
        self.mode_idx = 0

    # ---- key handling ----
    def on_key_down(self, name: str):
        # edge-trigger events
        if name == "enter":
            self.events.append(("ARM", None))
            return
        if name == "backspace":
            self.events.append(("DISARM", None))
            return
        if name == "space":
            self.mode_idx = (self.mode_idx + 1) % len(self.mode_cycle)
            self.events.append(("SET_MODE", self.mode_cycle[self.mode_idx]))
            return
        if name == "tab":
            self.ch3pos_idx = (self.ch3pos_idx + 1) % len(self.ch3pos_levels)
            return

        self.pressed.add(name)

    def on_key_up(self, name: str):
        self.pressed.discard(name)

    def pop_events(self):
        evs = []
        while self.events:
            evs.append(self.events.popleft())
        return evs

    # ---- axis helpers ----
    def _axis_target(self, neg_key, pos_key):
        neg = neg_key in self.pressed
        pos = pos_key in self.pressed
        if neg and not pos: return -1.0
        if pos and not neg: return +1.0
        return 0.0

    def _update_axis(self, axis: AxisState, target: float, dt: float):
        if target != 0.0:
            axis.hold_t = min(self.ramp_time, axis.hold_t + dt)
            ramp = axis.hold_t / self.ramp_time if self.ramp_time > 0 else 1.0
            t = target * ramp
        else:
            axis.hold_t = 0.0
            t = 0.0

        axis.x = exp_smooth(axis.x, t, dt, self.tau)

        if abs(axis.x) < 0.02:
            axis.x = 0.0

    def tick(self, dt: float):
        # update axes from pressed keys
        if self.stick_mode == 1:
            # モード1: 右前後にスロットル、左前後にピッチ
            t_thr   = self._axis_target("down", "up")
            t_pitch = self._axis_target("w", "s")
            t_roll  = self._axis_target("left", "right")
            t_yaw   = self._axis_target("a", "d") 
        else:
            # モード2: 左前後にスロットル、右前後にピッチ
            t_thr   = self._axis_target("s", "w")
            t_pitch = self._axis_target("up", "down") 
            t_roll  = self._axis_target("left", "right")
            t_yaw   = self._axis_target("a", "d")
        self._update_axis(self.axes["roll"],  t_roll,  dt)
        self._update_axis(self.axes["pitch"], t_pitch, dt)
        self._update_axis(self.axes["yaw"],   t_yaw,   dt)
        self._update_axis(self.axes["thr"],   t_thr,   dt)

    def get_pwm(self) -> dict[int, int]:
        gain = 1.0
        if "shift" in self.pressed:
            gain *= 1.5
        if "ctrl" in self.pressed:
            gain *= 0.5

        roll_pwm  = PWM_CENTER + int(self.axes["roll"].x  * self.range_roll  * gain)
        pitch_pwm = PWM_CENTER + int(self.axes["pitch"].x * self.range_pitch * gain)
        yaw_pwm   = PWM_CENTER + int(self.axes["yaw"].x   * self.range_yaw   * gain)
        thr_pwm   = PWM_CENTER + int(self.axes["thr"].x   * self.range_thr   * gain)

        roll_pwm  = clamp(roll_pwm,  PWM_MIN, PWM_MAX)
        pitch_pwm = clamp(pitch_pwm, PWM_MIN, PWM_MAX)
        yaw_pwm   = clamp(yaw_pwm,   PWM_MIN, PWM_MAX)
        thr_pwm   = clamp(thr_pwm,   PWM_MIN, PWM_MAX)

        return {
            self.ch_roll: roll_pwm,
            self.ch_pitch: pitch_pwm,
            self.ch_yaw: yaw_pwm,
            self.ch_thr: thr_pwm,
            self.ch_3pos: self.ch3pos_levels[self.ch3pos_idx],
        }
