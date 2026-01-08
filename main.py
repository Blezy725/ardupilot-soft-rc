import time
from pynput import keyboard
from src.controller import Controller
from src.mavlink_rc import MavlinkRC

CONN = "tcp:127.0.0.1:5763"
HZ = 20.0
DT = 1.0 / HZ

def key_name(k):
    try:
        if hasattr(k, "char") and k.char:
            return k.char.lower()
    except:
        pass
    if k == keyboard.Key.up: return "up"
    if k == keyboard.Key.down: return "down"
    if k == keyboard.Key.left: return "left"
    if k == keyboard.Key.right: return "right"
    if k == keyboard.Key.space: return "space"
    if k == keyboard.Key.enter: return "enter"
    if k == keyboard.Key.backspace: return "backspace"
    if k == keyboard.Key.tab: return "tab"
    if k == keyboard.Key.shift: return "shift"
    if k == keyboard.Key.ctrl_l or k == keyboard.Key.ctrl_r: return "ctrl"
    if k == keyboard.Key.esc: return "esc"
    return None

def main():
    ctrl = Controller(stick_mode=2)
    mav = MavlinkRC(CONN)

    def on_press(k):
        n = key_name(k)
        if not n: return
        ctrl.on_key_down(n)

    def on_release(k):
        n = key_name(k)
        if not n: return
        ctrl.on_key_up(n)

    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.start()

    last = time.time()
    while True:
        if "esc" in ctrl.pressed:
            break

        now = time.time()
        if now - last >= DT:
            last = now
            ctrl.tick(DT)

            # event handling
            for ev, payload in ctrl.pop_events():
                if ev == "ARM":
                    mav.arm()
                elif ev == "DISARM":
                    mav.disarm()
                elif ev == "SET_MODE":
                    try:
                        mav.set_mode(payload)
                    except Exception as e:
                        print(e)

            # rc override
            mav.send_override(ctrl.get_pwm())

        time.sleep(0.001)

if __name__ == "__main__":
    main()
