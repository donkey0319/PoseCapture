"""Match humanoid bone names without guessing from substrings or bone order."""
import re

LIMBS = {
    "shoulder": ("shoulder", "clavicle", "collar"),
    "upperarm": ("upperarm", "arm"),
    "forearm": ("forearm", "lowerarm"),
    "hand": ("hand", "wrist"),
    "thigh": ("thigh", "upleg", "upperleg"),
    "shin": ("shin", "calf", "lowerleg", "leg"),
    "foot": ("foot", "ankle"),
}
TORSO = ("pelvis", "spine_0", "spine_1", "spine_2", "neck", "head")
SLOTS = TORSO + tuple(f"{part}_{side}" for part in LIMBS for side in "LR")


def normalize(name):
    name = name.rsplit(":", 1)[-1].lower()
    return re.sub("[^a-z0-9]", "", name)


def candidates(names):
    # Rigify human metarigs use a single numbered chain through the head.
    if "spine006" in names and "spine003" in names:
        chain = ("spine", "spine001", "spine002", "spine003", "spine004", "spine006")
        for slot, key in zip(TORSO, chain):
            yield slot, (key,)
    else:
        yield "pelvis", ("pelvis", "hips", "hip")
        yield "spine_0", ("spine", "spine0", "spine01", "spine001", "spine1")
        yield "spine_1", ("spine1", "spine001", "spine02", "spine002", "spine2", "chest")
        yield "spine_2", ("spine2", "spine002", "spine03", "spine003", "spine3", "upperchest", "chest")
        yield "neck", ("neck", "neck01", "neck001")
        yield "head", ("head", "head01")
    for part, aliases in LIMBS.items():
        for side in ("left", "right"):
            yield f"{part}_{side[0].upper()}", (
                key for alias in aliases for marker in (side, side[0])
                for key in (alias + marker, marker + alias)
            )


def map_bones(settings, *, preserve=True):
    target = settings.target_armature
    bones = target.data.bones if target and target.type == 'ARMATURE' else ()
    names = {}
    for bone in bones:
        key = normalize(bone.name)
        # Multiple namespaces may contain the same name. Leave collisions manual.
        names[key] = None if key in names else bone.name

    used = set()
    for slot in SLOTS:
        current = getattr(settings, slot)
        if preserve and current and current in bones:
            used.add(current)
        else:
            setattr(settings, slot, "")

    for slot, keys in candidates(names):
        if getattr(settings, slot):
            continue
        for key in keys:
            match = names.get(key)
            if match and match not in used:
                setattr(settings, slot, match)
                used.add(match)
                break
