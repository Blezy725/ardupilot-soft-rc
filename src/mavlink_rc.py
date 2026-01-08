from pymavlink import mavutil
import time

class MavlinkRC:
    def __init__(self, conn: str):
        self.master = mavutil.mavlink_connection(conn)
        self.master.wait_heartbeat()
        self.mode_map = self.master.mode_mapping() or {}

    def send_override(self, ch_pwm: dict[int, int]):
        ch = [0] * 8
        for i in range(1, 9):
            if i in ch_pwm:
                ch[i - 1] = int(ch_pwm[i])

        self.master.mav.rc_channels_override_send(
            self.master.target_system,
            self.master.target_component,
            *ch
        )

    def arm(self):
        timeout = 2
        start_time = time.time()
        self.master.arducopter_arm()
        while time.time() - start_time < timeout:
            m = self.master.wait_heartbeat()
            if self.master.motors_armed():
                return True
        return False

    def disarm(self):
        timeout = 2
        start_time = time.time()
        self.master.arducopter_disarm()
        while time.time() - start_time < timeout:
            m = self.master.wait_heartbeat()
            if not self.master.motors_armed():
                return True
        return False

    def set_mode(self, mode_name: str):
        if mode_name not in self.mode_map:
            raise ValueError(f"Mode '{mode_name}' not in mapping. Available={list(self.mode_map.keys())}")
        self.master.set_mode(self.mode_map[mode_name])
