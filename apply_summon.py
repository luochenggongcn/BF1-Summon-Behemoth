"""Make BF1 Conquest summon the map's own behemoth when the player presses T, through FrostyMcpPlugin.

usage: python apply_summon.py check     read only: is this project still stock, or already patched?
       python apply_summon.py apply     add the key trigger, cooldown and cap; remove the stock trigger

Needs Frosty Editor open with your project and `pip install mcp`. Set FROSTY_MCP_SERVER to the path
of FrostyMcpPlugin's MCP_Server/mcp_frosty.py. Nothing is saved: press Ctrl+S, then Launch.
To undo, revert the 8 assets in Frosty (Conquest and the 7 spawner prefabs).
"""
import asyncio, json, os, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = os.environ.get("FROSTY_MCP_SERVER", "mcp_frosty.py")

KEY = 0x24D8217C      # T, the weapon-light key. F1-F8 do nothing on foot, see README
COOLDOWN = 30.0       # seconds between summons, both teams together
MAX_SUMMONS = 3       # per round, both teams together

CONQUEST = "Gameplay/GameModes/Conquest/Conquest"


def stock(index):
    return "00000000-0000-0000-0000-%012x" % index


GATE1, GATE2 = stock(0x4D), stock(0x4B)   # EventGateEntityData of team 1 / team 2
ROUND = stock(0x8D)                       # channel that sends RoundStarted

IN, OUT = "0x00597302", "0x0b87df4b"
OPEN, ENABLE = "0x7c83beb1", "0x8ba423e4"
ROUND_STARTED = "0xd5f7df86"
ON_TRIGGER = "0x75c0d0dc"
TEAM_PASS = "0xd647e388"
INCREMENT, RESET = "0x67881204", "0x0db4b330"
A_LESS_B, A_MORE_B, ON_TRUE = "0x0b87bd1a", "0x0b87bdd8", "0xaa8e5552"

# stock "the losing team gets a behemoth" inputs of the two gates
REMOVE = [(stock(0x34), ON_TRUE, GATE1), (stock(0x33), ON_TRUE, GATE2),
          (stock(0x42), A_LESS_B, GATE1), (stock(0x42), A_MORE_B, GATE2)]

# type, realm, top byte of Flags as in the build tested in game (0x02 client event, 0x04 server event,
# 0x10 server property, 0x01 unknown), fields
COMPONENTS = {
    "trigger": ("PlayerInputTriggerEntityData", "ClientAndServer", 0x07, {
        "EntryInputActions": KEY, "ValueModifier": 1.0, "ValueModifierForMouse": 1.0, "HoldDownTime": 0.0,
        "ClampValueAfterMouseModifier": True, "EnabledFromStart": True, "SendTriggerEvents": True}),
    "team1": ("TeamFilterEntityData", "Server", 0x05, {"Team": "Team1", "InvertFilter": False}),
    "team2": ("TeamFilterEntityData", "Server", 0x05, {"Team": "Team2", "InvertFilter": False}),
    "count": ("IntEntityData", "Server", 0x05, {"DefaultValue": 0, "IncDecValue": 1}),
    "delay": ("DelayEntityData", "Server", 0x04, {
        "Delay": COOLDOWN, "TimeDeltaType": "TimeDeltaType_World", "AutoStart": False, "RunOnce": False,
        "RemoveDuplicateEvents": True}),
    "limit": ("CompareIntEntityData", "Server", 0x15, {
        "A": 0, "B": MAX_SUMMONS, "TriggerOnPropertyChange": False, "TriggerOnStart": False}),
}

EVENTS = [
    (ROUND, ROUND_STARTED, "trigger", ENABLE), (ROUND, ROUND_STARTED, "count", RESET),
    ("trigger", ON_TRIGGER, "team1", IN), ("trigger", ON_TRIGGER, "team2", IN),
    ("team1", TEAM_PASS, GATE1, IN), ("team2", TEAM_PASS, GATE2, IN),
    (GATE1, OUT, "count", INCREMENT), (GATE2, OUT, "count", INCREMENT),
    (GATE1, OUT, "delay", IN), (GATE2, OUT, "delay", IN),
    ("delay", OUT, "limit", IN),
    ("limit", A_LESS_B, GATE1, OPEN), ("limit", A_LESS_B, GATE2, OPEN),
]

# VehicleSpawnReferenceObjectData.MaxCount 1 -> -1 (trains are unlimited already)
BASE, XP1 = "Gameplay/VehicleSpawnerPrefabs/SpawnerPrefab_", "Xpack1/Gameplay/VehicleSpawnerPrefabs/SpawnerPrefab_"
SPAWNERS = [
    (BASE + "Zeppelin", "e58b7099-b5f8-439f-9be0-c01d6db7e97e"),
    (BASE + "ZeppelinNoCine", "e5499e3c-341a-4ec0-a292-83c42648be98"),
    (BASE + "Dreadnaught", "31a28ee9-2bab-4d67-a6a7-31343184be12"),
    (BASE + "Dreadnaught_ImmediateSpawn", "2838de33-3bce-48fd-8b3d-1432b0d6f94e"),
    (BASE + "Dreadnaught_NoSurroundingArea", "90b0f169-b644-40d9-bbb4-4ba85cbc2556"),
    (XP1 + "SuperHeavyTank", "933bc902-17d4-4201-9773-df954623daa0"),
    (XP1 + "SuperHeavyTank_Conquest", "b24d3936-6361-421f-9b54-3def986611c6"),
]


async def call(session, tool, **args):
    res = await session.call_tool(tool, args)
    text = "".join(getattr(c, "text", "") for c in res.content)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = {"success": False, "raw": text}
    if not data.get("success"):
        sys.exit(f"FAIL {tool} {args}\n{data}\nStopped. Do not save; reopen the project and try again.")
    return data


def event_id(connection, side):
    """Frosty shows an event as 0x... or, when it knows it, as a name: turn both into 0x..."""
    text = connection[side + "_event"]
    if text.lower().startswith("0x"):
        return text.lower()
    value = 5381
    for byte in text.encode():
        value = (value * 33 ^ byte) & 0xFFFFFFFF
    return "0x%08x" % value


async def stock_inputs(s):
    """Index of every stock connection in REMOVE that is still there."""
    found = {}
    for c in (await call(s, "list_connections", name=CONQUEST, kind="event", limit=1000))["connections"]:
        key = (c["source"]["class_guid"], event_id(c, "source"), c["target"]["class_guid"])
        if key in REMOVE and event_id(c, "target") == IN:
            found[key] = c["index"]
    return found


async def main(mode):
    params = StdioServerParameters(command=sys.executable, args=[SERVER])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            found = await stock_inputs(s)
            triggers = await call(s, "list_components", name=CONQUEST, type="PlayerInputTriggerEntityData")
            patched = bool(triggers.get("components"))
            print(f"Conquest: {len(found)}/4 stock behemoth inputs, key trigger {'present' if patched else 'absent'}")
            if mode == "check":
                return
            if patched or len(found) != 4:
                sys.exit("Conquest is not stock. Revert it in Frosty first, then run apply again.")

            for index in sorted(found.values(), reverse=True):
                await call(s, "remove_connection", name=CONQUEST, kind="event", index=index)
            print("removed the 4 stock inputs")

            ids = {}
            for name, (kind, realm, bits, props) in COMPONENTS.items():
                made = await call(s, "create_component", name=CONQUEST, type=kind, realm=realm,
                                  properties_json=json.dumps(props))
                ids[name] = made["component"]["class_guid"]
                flags = int(made["component"]["flags_hex"], 16) & 0x00FFFFFF | bits << 24   # low bits are the id
                await call(s, "set_component_property", name=CONQUEST, class_guid=ids[name], path="Flags",
                           value=str(flags))
                print(f"created {kind} {ids[name]}")
            if len(set(ids.values())) != len(ids):
                sys.exit("FAIL duplicate GUIDs. Do not save; reopen the project and try again.")

            for src, out, dst, into in EVENTS:
                await call(s, "add_event_connection", name=CONQUEST, source_guid=ids.get(src, src),
                           target_guid=ids.get(dst, dst), source_event=out, target_event=into,
                           target_type="EventConnectionTargetType_Server")
            await call(s, "add_property_connection", name=CONQUEST, source_guid=ids["count"], target_guid=ids["limit"],
                       source_field="Value", target_field="A", realm="Server", prop_type="Default")
            print(f"added {len(EVENTS)} event connections and 1 property connection")

            for asset, guid in SPAWNERS:
                target = {"name": asset, "class_guid": guid, "path": "MaxCount"}
                old = (await call(s, "get_ebx_field", **target)).get("value")
                await call(s, "set_ebx_field", value="-1", **target)
                new = (await call(s, "get_ebx_field", **target)).get("value")
                print(f"{asset.rsplit('/', 1)[-1]} MaxCount: {old} -> {new}")
            issues = (await call(s, "validate_connections", name=CONQUEST)).get("issue_count")
            print(f"connection issues: {issues}")
            print("Done. Press Ctrl+S in Frosty, then Launch.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("check", "apply"):
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1]))
