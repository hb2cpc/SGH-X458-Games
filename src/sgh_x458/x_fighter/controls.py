"""Shared handset input and continuation for X-Fighter."""

from sgh_x458.runtime.desktop import style_start_menu

from .practice import MAIN_TICK_MS


REPEATABLE = {1, 4, 5, 6, 7}
COMBAT_KEYS = REPEATABLE | {9}
MOVEMENT = {"up": 1, "down": 7, "left": 4, "right": 5}
BATTLE_KEYS = {**MOVEMENT, "ok": 6, "missile": 6, "bomb": 9}


def phone_code(key, game):
    if isinstance(key, int):
        return key
    if key == "back":
        return 23
    if game.ui_state == 0:
        return 1 if key == "ok" else None
    if game.ui_state in (3, 4):
        return 30 if key == "ok" else MOVEMENT.get(key)
    if game.state == 2:
        return {"up": 1, "down": 7, "ok": 9}.get(key)
    if game.state == 4:
        return BATTLE_KEYS.get(key)
    return 1 if key == "ok" else None


def saved_equipment(metadata):
    if "equipment" in metadata:
        return metadata["equipment"] or ()
    return metadata["profile"][5:8] if metadata.get("pending_equipment") else ()


class BattleInput:
    def __init__(self, slot, sound, equipment):
        self.slot = slot
        self.sound = sound
        self.equipment = equipment
        self.held = {}
        self.repeat_due = {}
        self.fire_held = False

    @staticmethod
    def can_control(game):
        return game.ui_state == 1 and game.state == 4 and 0 in game.timers

    def stop_firing(self, game):
        self.fire_held = game.primary_fire_requested = False

    def release_all(self, game):
        self.held.clear()
        self.repeat_due.clear()
        self.stop_firing(game)

    def release(self, key, *, fire=False):
        self.held.pop(key, None)
        self.repeat_due.pop(key, None)
        if fire:
            self.fire_held = False

    def press(self, game, key, code, *, fire=False):
        in_battle = self.can_control(game)
        if fire:
            if in_battle:
                self.fire_held = game.primary_fire_requested = True
            return False
        if in_battle and code in COMBAT_KEYS:
            if code in REPEATABLE:
                self.held[key] = code
                self.repeat_due[key] = game.time_units + MAIN_TICK_MS * 13
            game.apply_battle_key(code)
            return False
        slot = self.slot
        if game.ui_state == 0 and code == 4:
            if slot is not None and slot.available:
                game.prepare_equipment(*saved_equipment(slot.resume(game, self.sound)))
            return False
        if code is None:
            return False
        starting = game.ui_state == 0 and code == 1
        closing = game.key(code) == 1
        if starting and game.ui_state == 1 and slot is not None:
            slot.start_new_game(game)
            game.prepare_equipment(*self.equipment)
        if code == 23:
            self.release_all(game)
        return closing

    def advance(self, game, elapsed):
        if self.fire_held:
            game.primary_fire_requested = True
        game.advance(elapsed)
        if not self.can_control(game):
            self.release_all(game)
        elif self.held:
            key = next(reversed(self.held))
            if game.time_units >= self.repeat_due[key]:
                self.repeat_due[key] = game.time_units + MAIN_TICK_MS * 13
                game.apply_battle_key(self.held[key])

    def style_menu(self, frame):
        return style_start_menu(frame, disable_continue=self.slot is None or not self.slot.available)
