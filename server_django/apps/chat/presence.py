from typing import Dict, Set

_online_counts: Dict[int, int] = {}
_rtc_rooms: Dict[str, Set[int]] = {}


def mark_online(user_id: int):
    _online_counts[user_id] = _online_counts.get(user_id, 0) + 1


def mark_offline(user_id: int):
    cnt = _online_counts.get(user_id, 0) - 1
    if cnt <= 0:
        _online_counts.pop(user_id, None)
        for members in _rtc_rooms.values():
            members.discard(user_id)
    else:
        _online_counts[user_id] = cnt


def is_user_online(user_id: int) -> bool:
    return _online_counts.get(user_id, 0) > 0


def join_rtc_room(room_id: str, user_id: int) -> list[int]:
    members = _rtc_rooms.setdefault(room_id, set())
    existing = [uid for uid in members if uid != user_id]
    members.add(user_id)
    return existing


def leave_rtc_room(room_id: str, user_id: int):
    members = _rtc_rooms.get(room_id)
    if members:
        members.discard(user_id)
        if not members:
            _rtc_rooms.pop(room_id, None)


def get_rtc_room_members(room_id: str) -> list[int]:
    return list(_rtc_rooms.get(room_id, ()))
